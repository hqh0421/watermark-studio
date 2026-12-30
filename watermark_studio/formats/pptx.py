"""PowerPoint watermarking: center fitted rotation-aware text boxes on each slide."""
import math
import unicodedata
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Pt
from lxml import etree

from ..models import Layout, WatermarkOptions
from ..utils import hex_to_rgb, resolve_font
from .engine_errors import WatermarkError

_A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
_EMU_PER_PT = 12700


def _set_run_opacity(run, opacity: float) -> None:
    srgb = run.font.color._xFill.find(f"{{{_A_NS}}}srgbClr")
    if srgb is not None:
        alpha = etree.SubElement(srgb, f"{{{_A_NS}}}alpha")
        alpha.set("val", str(int(opacity * 100000)))


def _add_box(slide, cx, cy, cell_w, cell_h, options, font_name, rotation):
    # Conservative font advance estimate; the target viewer still determines glyph rendering.
    lines = options.style.content.splitlines() or [""]
    text_units = max(sum(1.0 if unicodedata.east_asian_width(ch) in {"W", "F", "A"}
                         else .78 for ch in line) for line in lines)
    theta = math.radians(rotation % 360)
    co, si = abs(math.cos(theta)), abs(math.sin(theta))
    for size in range(max(5, min(options.style.font_size, 144)), 4, -1):
        width = max(2 * size, (text_units * 1.08 + 1) * size) * _EMU_PER_PT
        height = (1.40 * len(lines) + .35) * size * _EMU_PER_PT
        if width * co + height * si <= cell_w and width * si + height * co <= cell_h:
            break
    else:
        raise WatermarkError("mark_too_small", "Watermark does not fit this slide")
    box = slide.shapes.add_textbox(Emu(int(cx-width/2)), Emu(int(cy-height/2)),
                                  Emu(int(width)), Emu(int(height)))
    tf = box.text_frame
    tf.word_wrap = False
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Emu(0)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    for index, text in enumerate(lines):
        paragraph = tf.paragraphs[0] if index == 0 else tf.add_paragraph()
        paragraph.alignment = PP_ALIGN.CENTER
        paragraph.space_before = paragraph.space_after = Pt(0)
        run = paragraph.add_run()
        run.text = text
        run.font.size = Pt(size)
        run.font.name = font_name
        run.font.bold = False
        etree.SubElement(run._r.get_or_add_rPr(), f"{{{_A_NS}}}ea").set("typeface", font_name)
        r, g, b = hex_to_rgb(options.style.color)
        run.font.color.rgb = RGBColor(int(r * 255), int(g * 255), int(b * 255))
        _set_run_opacity(run, options.style.opacity)
    box.rotation = rotation % 360


def add(src: Path, dst: Path, options: WatermarkOptions) -> str:
    prs = Presentation(str(src))
    sw, sh = prs.slide_width, prs.slide_height
    style = options.style
    path = resolve_font()
    if not path and any(ord(c) > 127 for c in style.content):
        raise WatermarkError("no_font", "No supported Chinese font")
    low = path.lower()
    font_name = "Microsoft YaHei" if "msyh" in low else "SimSun" if "simsun" in low else "Source Han Sans SC"
    if not path:
        font_name = "Arial"
    for slide in prs.slides:
        if Layout(style.layout) == Layout.TILE:
            positions = [(sw*x, sh*y) for x in (.25, .75) for y in (1/6, .5, 5/6)]
            cw, ch, rotation = sw*.47, sh*.31, style.rotation
        elif Layout(style.layout) == Layout.BOTTOM:
            positions = [(sw*.5, sh*.9)]
            cw, ch, rotation = sw*.92, sh*.18, max(-15, min(style.rotation, 15))
        else:
            positions = [(sw*.5, sh*.5)]
            cw, ch, rotation = sw*.92, sh*.92, style.rotation
        for cx, cy in positions:
            _add_box(slide, cx, cy, cw, ch, options, font_name, rotation)
    prs.save(str(dst))
    return font_name
