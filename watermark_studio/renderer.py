"""共享水印渲染器：按 TextStyle 渲染 RGBA 透明水印图层。

所有"像素类"格式（docx 页眉图、图片、gif 等）复用，保证全产品视觉一致。
矢量类（pdf 用 reportlab、html 用 SVG）不经过本模块。
规格：docs/08-格式扩展方案.md §1。
"""

import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .models import Layout, WatermarkOptions, TextStyle
from .utils import hex_to_rgb, resolve_font

DPI = 192  # 2x 渲染分辨率
_PT2PX = DPI / 72


def _load_font(font_px: int) -> ImageFont.FreeTypeFont:
    for candidate in (resolve_font(), "C:/Windows/Fonts/arial.ttf"):
        if candidate:
            try:
                return ImageFont.truetype(candidate, font_px)
            except OSError:
                continue
    return ImageFont.load_default()


def render_layer(w_px: int, h_px: int, style: TextStyle) -> Image.Image:
    """按页面像素尺寸渲染全页透明水印图层（RGBA）。"""
    img = Image.new("RGBA", (w_px, h_px), (0, 0, 0, 0))
    color = tuple(int(v * 255) for v in hex_to_rgb(style.color)) + (round(style.opacity * 255),)

    layout = Layout(style.layout)
    if layout == Layout.CENTER:
        positions = [(w_px // 2, h_px // 2)]
    elif layout == Layout.BOTTOM:
        positions = [(w_px // 2, round(h_px * 0.94))]
    else:  # TILE：字号与间距按画布自适应，小图不重叠、大图全覆盖
        font_px = max(round(style.font_size * _PT2PX), 8)
        probe = _load_font(font_px)
        probe_img = Image.new("RGBA", (10, 10))
        text_w = ImageDraw.Draw(probe_img).textlength(style.content, font=probe)
        # 文字宽度不超过画布 45%，且字号不超过画布高 10%
        limit_w = max(round(w_px * 0.45 / max(text_w / font_px, 1)), 10)
        limit_h = max(round(h_px * 0.10), 10)
        font_px = min(font_px, limit_w, limit_h)
        font = _load_font(font_px)
        text_w = ImageDraw.Draw(probe_img).textlength(style.content, font=font)
        step_x = max(round(text_w * 1.45), round(w_px * 0.3))
        step_y = max(round(font_px * 2.6), round(h_px * 0.22))
        xs = _centers(w_px, step_x)
        ys = _centers(h_px, step_y)
        positions = [(x, y) for y in ys for x in xs]
        font_map = font
        for cx, cy in positions:
            layer = Image.new("RGBA", (w_px, h_px), (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            d.text((cx, cy), style.content, font=font_map, fill=color, anchor="mm")
            if style.rotation:
                layer = layer.rotate(style.rotation, resample=Image.BICUBIC, center=(cx, cy))
            img = Image.alpha_composite(img, layer)
        return img

    font = _load_font(max(round(style.font_size * _PT2PX), 8))
    for cx, cy in positions:
        layer = Image.new("RGBA", (w_px, h_px), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.text((cx, cy), style.content, font=font, fill=color, anchor="mm")
        if style.rotation:
            layer = layer.rotate(style.rotation, resample=Image.BICUBIC, center=(cx, cy))
        img = Image.alpha_composite(img, layer)
    return img


def _centers(total: int, step: int) -> list[int]:
    """均匀取中心点：至少 2 个，间隔 step。"""
    n = max(2, round(total / step))
    return [round((i + 0.5) * total / n) for i in range(n)]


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
