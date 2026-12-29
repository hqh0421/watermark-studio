"""PPT (pptx) 水印处理器：每页插入半透明文本框。规格：docs/03-核心引擎设计.md §5.4。"""

from copy import deepcopy
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Emu, Pt
from lxml import etree

from ..models import Layout, WatermarkOptions
from ..utils import hex_to_rgb

# a:alpha 值域 0~100000（千分之一百分点）
_A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"


def _set_run_opacity(run, opacity: float) -> None:
    """python-pptx 无透明度 API，直接向纯色填充 XML 追加 <a:alpha>。"""
    srgb = run.font.color._xFill.find(f"{{{_A_NS}}}srgbClr")
    if srgb is None:
        return
    alpha = etree.SubElement(srgb, f"{{{_A_NS}}}alpha")
    alpha.set("val", str(int(opacity * 100000)))


def _add_box(slide, left, top, width, height, options: WatermarkOptions, font_name: str, rotation: int):
    box = slide.shapes.add_textbox(Emu(left), Emu(top), Emu(width), Emu(height))
    tf = box.text_frame
    tf.word_wrap = False
    run = tf.paragraphs[0].add_run()
    run.text = options.style.content
    run.font.size = Pt(options.style.font_size)
    run.font.bold = True
    run.font.name = font_name
    r, g, b = hex_to_rgb(options.style.color)
    run.font.color.rgb = RGBColor(int(r * 255), int(g * 255), int(b * 255))
    _set_run_opacity(run, options.style.opacity)
    box.rotation = rotation
    return box


def add(src: Path, dst: Path, options: WatermarkOptions) -> str:
    prs = Presentation(str(src))
    slide_w, slide_h = prs.slide_width, prs.slide_height
    style = options.style
    font_name = "微软雅黑"
    rotation = style.rotation

    for slide in prs.slides:
        if Layout(style.layout) == Layout.TILE:
            box_w, box_h = int(slide_w * 0.55), int(slide_h * 0.12)
            for fy in (0.15, 0.45, 0.72):
                for fx in (0.05, 0.45):
                    _add_box(slide, int(slide_w * fx), int(slide_h * fy),
                             box_w, box_h, options, font_name, rotation)
        elif Layout(style.layout) == Layout.BOTTOM:
            _add_box(slide, int(slide_w * 0.2), int(slide_h * 0.88),
                     int(slide_w * 0.6), int(slide_h * 0.1), options, font_name,
                     min(rotation, 15))
        else:  # CENTER
            _add_box(slide, int(slide_w * 0.15), int(slide_h * 0.44),
                     int(slide_w * 0.7), int(slide_h * 0.12), options, font_name, rotation)

    prs.save(str(dst))
    return font_name
