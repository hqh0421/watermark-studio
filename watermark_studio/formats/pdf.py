"""PDF 水印处理器（pypdf + reportlab）。规格：docs/03-核心引擎设计.md §5.1。"""

import io
from functools import lru_cache
from pathlib import Path

from reportlab.lib.pagesizes import A4  # noqa: F401 （保留：水印页按实际页尺寸生成）
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from pypdf import PdfReader, PdfWriter

from ..models import Layout, TextStyle, WatermarkOptions
from ..utils import hex_to_rgb, resolve_font
from .engine_errors import WatermarkError

_FONT_NAME = "FmChinese"


def _ensure_font(font_path: str) -> str:
    """注册中文字体到 reportlab（幂等）。返回字体名。"""
    if _FONT_NAME in pdfmetrics.getRegisteredFontNames():
        return _FONT_NAME
    if not font_path:
        raise WatermarkError("no_font", "未找到可用的中文字体（msyh.ttc/simsun.ttc）")
    # .ttc 集合字体需指定子字体索引（微软雅黑/宋体首个即中文）
    if font_path.lower().endswith(".ttc"):
        pdfmetrics.registerFont(TTFont(_FONT_NAME, font_path, subfontIndex=0))
    else:
        pdfmetrics.registerFont(TTFont(_FONT_NAME, font_path))
    return _FONT_NAME


def _draw_mark(c: canvas.Canvas, options: WatermarkOptions, page_w: float, page_h: float) -> None:
    """按布局在水印页上绘制文字。"""
    style = options.style
    c.setFillColorRGB(*hex_to_rgb(style.color), alpha=style.opacity)
    c.setFont(_FONT_NAME, style.font_size)
    layout = Layout(style.layout)

    if layout == Layout.CENTER:
        c.saveState()
        c.translate(page_w / 2, page_h / 2)
        c.rotate(style.rotation)
        c.drawCentredString(0, 0, style.content)
        c.restoreState()
    elif layout == Layout.BOTTOM:
        c.saveState()
        c.translate(page_w / 2, page_h * 0.06)
        c.rotate(min(style.rotation, 15))
        c.drawCentredString(0, 0, style.content)
        c.restoreState()
    else:  # TILE 平铺
        step_x, step_y = page_w * 0.4, page_h * 0.25
        for y in range(1, 5):
            for x in range(1, 3):
                c.saveState()
                c.translate(x * step_x, y * step_y)
                c.rotate(style.rotation)
                c.drawCentredString(0, 0, style.content)
                c.restoreState()


@lru_cache(maxsize=8)
def _make_watermark_page(w: int, h: int, opacity: float, rotation: int,
                         font_size: int, color: str, layout: str, content: str,
                         font_path: str) -> bytes:
    """按页面尺寸生成水印页 PDF 字节。缓存避免逐页重复生成。"""
    _ensure_font(font_path)
    options = WatermarkOptions(style=TextStyle(
        content=content, font_size=font_size, color=color, opacity=opacity,
        rotation=rotation, layout=Layout(layout)))
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(w, h))
    _draw_mark(c, options, w, h)
    c.save()
    return buf.getvalue()


def add(src: Path, dst: Path, options: WatermarkOptions) -> str:
    """给 PDF 添加水印。返回所用字体路径。"""
    font_path = resolve_font()
    try:
        reader = PdfReader(str(src))
        if reader.is_encrypted:
            if not reader.decrypt(""):
                raise WatermarkError("encrypted", f"PDF 已加密且无法解密：{src.name}")
    except WatermarkError:
        raise
    except Exception as e:
        raise WatermarkError("corrupt", f"PDF 读取失败：{e}") from e

    style = options.style
    # pypdf 6+：须先 clone 到 writer，再对 writer 的页做 merge
    writer = PdfWriter(clone_from=reader)
    size_cache: dict[tuple[int, int], bytes] = {}

    for page in writer.pages:
        box = page.mediabox
        key = (round(float(box.width)), round(float(box.height)))
        wm_bytes = size_cache.get(key)
        if wm_bytes is None:
            wm_bytes = _make_watermark_page(
                key[0], key[1], style.opacity, style.rotation, style.font_size,
                style.color, Layout(style.layout).value, style.content, font_path)
            size_cache[key] = wm_bytes
        wm_page = PdfReader(io.BytesIO(wm_bytes)).pages[0]
        page.merge_page(wm_page)

    with open(dst, "wb") as f:
        writer.write(f)
    return font_path
