"""PDF watermarking: retain page boxes/rotation and refuse protected input."""
import hashlib
import io
import math
import threading
from functools import lru_cache
from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from pypdf import PdfReader, PdfWriter, Transformation

from ..models import Layout, TextStyle
from ..utils import hex_to_rgb, resolve_font
from .engine_errors import WatermarkError

_FONT_LOCK = threading.RLock()


def _ensure_font(font_path: str) -> str:
    if not font_path:
        raise WatermarkError("no_font", "No supported Chinese font")
    name = "FmChinese-" + hashlib.sha256(font_path.encode("utf-8")).hexdigest()[:16]
    if name not in pdfmetrics.getRegisteredFontNames():
        try:
            if font_path.lower().endswith(".ttc"):
                pdfmetrics.registerFont(TTFont(name, font_path, subfontIndex=0))
            else:
                pdfmetrics.registerFont(TTFont(name, font_path))
        except Exception as exc:
            raise WatermarkError("no_font", "Cannot load configured font") from exc
    return name


def _font_to_fit(lines, font, requested, angle, cell_w, cell_h):
    """Fit projected rotated multiline bounds; refuse a mark too small to read."""
    size = float(max(5, requested))
    theta = math.radians(angle % 360)
    co, si = abs(math.cos(theta)), abs(math.sin(theta))
    while size >= 5:
        tw = max(pdfmetrics.stringWidth(line, font, size) for line in lines)
        th = size * 1.25 * len(lines)
        if tw * co + th * si <= cell_w and tw * si + th * co <= cell_h:
            return size
        size -= 1
    raise WatermarkError("mark_too_small", "Watermark does not fit this page")


def _draw_mark(c, style: TextStyle, font: str, page_w: float, page_h: float):
    lines = style.content.splitlines() or [""]
    layout = Layout(style.layout)
    if layout == Layout.CENTER:
        positions = [(page_w / 2, page_h / 2)]
        cell_w, cell_h = 0.92 * page_w, 0.92 * page_h
        angle = style.rotation
    elif layout == Layout.BOTTOM:
        positions = [(page_w / 2, page_h * 0.09)]
        cell_w, cell_h = 0.92 * page_w, 0.16 * page_h
        angle = max(-15, min(style.rotation, 15))
    else:
        positions = [(page_w * x, page_h * y) for x in (0.25, 0.75)
                     for y in (0.125, 0.375, 0.625, 0.875)]
        cell_w, cell_h = page_w * 0.47, page_h * 0.24
        angle = style.rotation
    size = _font_to_fit(lines, font, style.font_size, angle, cell_w, cell_h)
    c.setFillColorRGB(*hex_to_rgb(style.color), alpha=style.opacity)
    c.setFont(font, size)
    for x, y in positions:
        c.saveState()
        c.translate(x, y)
        c.rotate(-angle)  # Positive rotation is clockwise as in screen coordinates.
        for index, line in enumerate(lines):
            line_y = ((len(lines) - 1) / 2 - index) * size * 1.25 - size * 0.30
            c.drawCentredString(0, line_y, line)
        c.restoreState()


@lru_cache(maxsize=8)
def _make_watermark_page(w, h, opacity, rotation, font_size, color, layout, content, font_path):
    with _FONT_LOCK:
        font = _ensure_font(font_path)
        style = TextStyle(content=content, font_size=font_size, color=color,
                          opacity=opacity, rotation=rotation, layout=Layout(layout))
        buf = io.BytesIO()
        c = canvas.Canvas(buf, pagesize=(w, h))
        _draw_mark(c, style, font, w, h)
        c.save()
        return buf.getvalue()


def _visible_geometry(page):
    """Map visible CropBox coordinates to original PDF user space without resetting /Rotate."""
    box = page.cropbox
    x, y, w, h = float(box.left), float(box.bottom), float(box.width), float(box.height)
    if not all(math.isfinite(v) for v in (x, y, w, h)) or w <= 0 or h <= 0:
        raise WatermarkError("corrupt", "Invalid page box")
    rotation = int(page.rotation) % 360
    if rotation == 0:
        return w, h, Transformation().translate(x, y)
    if rotation == 90:
        return h, w, Transformation().rotate(90).translate(x + w, y)
    if rotation == 180:
        return w, h, Transformation().rotate(180).translate(x + w, y + h)
    if rotation == 270:
        return h, w, Transformation().rotate(270).translate(x, y + h)
    raise WatermarkError("unsupported", "Unsupported PDF page rotation")


def add(src: Path, dst: Path, options) -> str:
    font_path = resolve_font()
    try:
        reader = PdfReader(str(src))
        # Even an empty user password can hide restrictions. Never decrypt/rewrite.
        if reader.is_encrypted:
            raise WatermarkError("encrypted", "Encrypted PDF is not supported")
        root = reader.trailer["/Root"]
        if root.get("/Perms") or any(
                field.get("/FT") == "/Sig" for field in (reader.get_fields() or {}).values()):
            raise WatermarkError("signed_document", "Signed or signature-enabled PDF is not modified")
    except WatermarkError:
        raise
    except Exception as e:
        raise WatermarkError("corrupt", "PDF cannot be read safely") from e

    writer = PdfWriter(clone_from=reader)
    style = options.style
    for page in writer.pages:
        w, h, transform = _visible_geometry(page)
        wm_bytes = _make_watermark_page(
            w, h, style.opacity, style.rotation, style.font_size, style.color,
            Layout(style.layout).value, style.content, font_path)
        wm_page = PdfReader(io.BytesIO(wm_bytes)).pages[0]
        page.merge_transformed_page(wm_page, transform, over=True, expand=False)

    with open(dst, "wb") as stream:
        writer.write(stream)
    return font_path
