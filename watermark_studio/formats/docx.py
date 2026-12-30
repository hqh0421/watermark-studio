"""Word (docx) 水印处理器：全页透明 PNG 锚定于文字下方。规格：docs/03-核心引擎设计.md §5.2。

选型说明（2026-11-20 渲染验收结论）：
  VML 艺术字（v:textpath）方案在 LibreOffice 渲染验证中不可见，兼容性差，弃用。
  改用图片水印——Word 原生"图片水印"即此原理：
  1. renderer.render_layer 按水印参数渲染一张全页透明 PNG（2x 分辨率）
  2. 以 floating 图片（behindDoc=1、页面定位 0,0）插入页眉，铺满整页、衬在正文下方
  3. Word / WPS / LibreOffice 均可靠渲染，且与 PDF 版视觉一致
"""

from pathlib import Path

from docx import Document
from docx.oxml import parse_xml

from .. import renderer
from ..utils import resolve_font

_ANCHOR_XML = """<w:r xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
 xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
 xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
 xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"
 xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><w:drawing>
  <wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="0"
             behindDoc="1" locked="0" layoutInCell="1" allowOverlap="1">
    <wp:simplePos x="0" y="0"/>
    <wp:positionH relativeFrom="page"><wp:posOffset>0</wp:posOffset></wp:positionH>
    <wp:positionV relativeFrom="page"><wp:posOffset>0</wp:posOffset></wp:positionV>
    <wp:extent cx="{cx}" cy="{cy}"/>
    <wp:effectExtent l="0" t="0" r="0" b="0"/>
    <wp:wrapNone/>
    <wp:docPr id="{docpr}" name="Watermark{docpr}"/>
    <wp:cNvGraphicFramePr/>
    <a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">
      <pic:pic>
        <pic:nvPicPr><pic:cNvPr id="{docpr}" name="watermark.png"/><pic:cNvPicPr/></pic:nvPicPr>
        <pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>
        <pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>
          <a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>
      </pic:pic>
    </a:graphicData></a:graphic>
  </wp:anchor></w:drawing></w:r>"""


def add(src: Path, dst: Path, options) -> str:
    """给 docx 添加页眉图片水印。返回所用字体路径。"""
    font_path = resolve_font()
    doc = Document(str(src))

    from .engine_errors import WatermarkError
    marked_parts = {}
    next_id = max([100] + [int(el.get("id", "0")) for el in doc.element.xpath(".//wp:docPr")]) + 1
    for si, section in enumerate(doc.sections):
        headers = [section.header]
        if section.different_first_page_header_footer:
            headers.append(section.first_page_header)
        if doc.settings.odd_and_even_pages_header_footer:
            headers.append(section.even_page_header)
        for hi, header in enumerate(headers):
            part = header.part
            page_w = int(section.page_width) if section.page_width else 7560000
            page_h = int(section.page_height) if section.page_height else 10692000
            if part.partname in marked_parts:
                if marked_parts[part.partname] != (page_w, page_h):
                    raise WatermarkError("unsupported", "Linked Word headers have different page sizes")
                continue
            marked_parts[part.partname] = (page_w, page_h)
            next_id = max([next_id] + [int(el.get("id", "0"))+1 for el in header._element.xpath(".//wp:docPr")])
            png = renderer.render_page_png(page_w, page_h, options)

            # PNG 落盘以复用 python-docx 的图片部件管理
            import tempfile
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
                f.write(png)
                tmp_path = f.name
            try:
                rid, _ = header.part.get_or_add_image(tmp_path)
            finally:
                Path(tmp_path).unlink(missing_ok=True)

            drawing = parse_xml(_ANCHOR_XML.format(
                cx=page_w, cy=page_h,
                docpr=next_id,
                rid=rid))
            para = header.paragraphs[0] if header.paragraphs else header.add_paragraph()
            para._p.append(drawing)
            next_id += 1

    doc.save(str(dst))
    return font_path or "default"
