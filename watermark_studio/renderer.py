"""共享水印渲染器：按 TextStyle 渲染 RGBA 透明水印图层。

所有"像素类"格式（docx 页眉图、图片、gif 等）复用，保证全产品视觉一致。
矢量类（pdf 用 reportlab、html 用 SVG）不经过本模块。
规格：docs/08-格式扩展方案.md §1。
"""

import io
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .models import Layout, WatermarkOptions, TextStyle
from .utils import hex_to_rgb, resolve_font

DPI = 192  # 2x 渲染分辨率
_PT2PX = DPI / 72


def _load_font(font_px: int, content: str = "") -> ImageFont.FreeTypeFont:
    from .formats.engine_errors import WatermarkError
    font_path = resolve_font()
    if not font_path and any(ord(ch) > 127 for ch in content):
        raise WatermarkError("no_font", "No supported Chinese font")
    for candidate in (font_path, "C:/Windows/Fonts/arial.ttf"):
        if candidate:
            try:
                return ImageFont.truetype(candidate, font_px)
            except OSError:
                continue
    if any(ord(ch) > 127 for ch in content):
        raise WatermarkError("no_font", "Cannot load configured Chinese font")
    return ImageFont.load_default()


def _mark_patch(content, requested_px, angle, color, max_w, max_h):
    """Render just the text patch, then rotate; don't allocate a full page for each mark."""
    from .formats.engine_errors import WatermarkError
    draw = ImageDraw.Draw(Image.new("L", (1, 1)))
    for size in range(max(8, min(requested_px, int(max_w), int(max_h))), 7, -1):
        font = _load_font(size, content)
        spacing = max(2, size // 5)
        l, t, r, b = draw.multiline_textbbox((0, 0), content, font=font, spacing=spacing,
                                               align="center")
        l, t, r, b = math.floor(l), math.floor(t), math.ceil(r), math.ceil(b)
        patch_w, patch_h = max(1, r-l+4), max(1, b-t+4)
        patch = Image.new("RGBA", (patch_w, patch_h), (0, 0, 0, 0))
        ImageDraw.Draw(patch).multiline_text((2-l, 2-t), content, font=font, fill=color,
                                               spacing=spacing, align="center")
        if angle:
            patch = patch.rotate(-angle, resample=Image.BICUBIC, expand=True)
        if patch.width <= max_w and patch.height <= max_h and patch.getbbox():
            return patch
    raise WatermarkError("mark_too_small", "Watermark does not fit this image/page")


def render_layer(w_px: int, h_px: int, style: TextStyle) -> Image.Image:
    """Allocate one RGBA layer; every complete mark stays inside its layout cell."""
    img = Image.new("RGBA", (w_px, h_px), (0, 0, 0, 0))
    color = tuple(int(v * 255) for v in hex_to_rgb(style.color)) + (round(style.opacity * 255),)
    layout = Layout(style.layout)
    if layout == Layout.CENTER:
        positions = [(w_px // 2, h_px // 2)]
        max_w, max_h, angle = w_px * .92, h_px * .92, style.rotation
    elif layout == Layout.BOTTOM:
        positions = [(w_px // 2, round(h_px * .90))]
        max_w, max_h, angle = w_px * .92, h_px * .18, max(-15, min(style.rotation, 15))
    else:
        positions = [(round(w_px*x), round(h_px*y)) for x in (.25, .75)
                     for y in (1/6, .5, 5/6)]
        max_w, max_h, angle = w_px * .47, h_px * .31, style.rotation
    patch = _mark_patch(style.content, round(style.font_size * _PT2PX),
                        angle % 360, color, max_w, max_h)
    for cx, cy in positions:
        img.alpha_composite(patch, (cx - patch.width // 2, cy - patch.height // 2))
    return img


def render_page_png(page_w_emu: int, page_h_emu: int, options: WatermarkOptions) -> bytes:
    """按页面 EMU 尺寸渲染全页水印 PNG 字节（docx 页眉用）。"""
    buf = io.BytesIO()
    render_layer(round(page_w_emu / 9525), round(page_h_emu / 9525), options.style).save(buf, format="PNG")
    return buf.getvalue()


def render_svg_datauri(style: TextStyle, w_px: int = 300, h_px: int = 140) -> str:
    """渲染单格水印 SVG 的 data URI（html 注入用，CSS repeat 平铺）。"""
    r, g, b = (round(v * 255) for v in hex_to_rgb(style.color))
    font_family = "Microsoft YaHei, 微软雅黑, PingFang SC, sans-serif"
    text = (style.content.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;"))
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w_px}" height="{h_px}">'
        f'<text x="{w_px // 2}" y="{h_px // 2}" fill="rgb({r},{g},{b})" '
        f'fill-opacity="{style.opacity}" font-family="{font_family}" '
        f'font-size="{style.font_size}" text-anchor="middle" dominant-baseline="middle" '
        f'transform="rotate({style.rotation} {w_px // 2} {h_px // 2})">{text}</text></svg>'
    )
    from urllib.parse import quote
    return "data:image/svg+xml;charset=utf-8," + quote(svg)


def temp_png_file(img: Image.Image) -> Path:
    """落盘临时 PNG（python-docx 图片部件管理需要文件路径），用后调用方负责删除。"""
    import tempfile
    f = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
    img.save(f, format="PNG")
    f.close()
    return Path(f.name)
