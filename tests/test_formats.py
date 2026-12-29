"""四格式回归测试。断言方式：读回产物查结构（docs/06-测试与打包.md §1.2）。"""

import io
import re
import subprocess
import zipfile
from pathlib import Path

import pytest
from pypdf import PdfReader


def test_pdf_basic(fixtures, tmp_path, engine_options):
    from watermark_studio.formats import pdf
    dst = tmp_path / "out.pdf"
    font = pdf.add(fixtures["pdf"], dst, engine_options())
    assert dst.exists() and font
    r = PdfReader(str(dst))
    assert len(r.pages) == 2
    text = r.pages[0].extract_text()
    assert "水印测试" in text and "Sample page" in text  # 原文保留 + 水印叠加


def test_pdf_encrypted(fixtures, tmp_path, engine_options):
    from watermark_studio.formats import pdf
    from watermark_studio.formats.engine_errors import WatermarkError
    # 构造真实加密 PDF
    from pypdf import PdfWriter
    w = PdfWriter()
    w.append(io.BytesIO(fixtures["pdf"].read_bytes()))
    enc = tmp_path / "enc.pdf"
    w.encrypt("secret")
    with open(enc, "wb") as f:
        w.write(f)
    with pytest.raises(WatermarkError) as e:
        pdf.add(enc, tmp_path / "out.pdf", engine_options())
    assert e.value.code == "encrypted"


def test_pdf_corrupt(fixtures, tmp_path, engine_options):
    from watermark_studio.formats import pdf
    from watermark_studio.formats.engine_errors import WatermarkError
    with pytest.raises(WatermarkError) as e:
        pdf.add(fixtures["bad_pdf"], tmp_path / "out.pdf", engine_options())
    assert e.value.code == "corrupt"


def test_docx_watermark_structure(fixtures, tmp_path, engine_options):
    """docx 图片水印：anchor 须包在 <w:r> 里（渲染验收的教训，见 docs/03 §5.2）。"""
    from watermark_studio.formats import docx
    dst = tmp_path / "out.docx"
    docx.add(fixtures["docx"], dst, engine_options())
    with zipfile.ZipFile(dst) as z:
        headers = [n for n in z.namelist() if n.startswith("word/header") and n.endswith(".xml")]
        assert headers
        media = [n for n in z.namelist() if n.startswith("word/media/")]
        assert media, "水印 PNG 未入库"
        for n in headers:
            xml = z.read(n).decode("utf-8", "ignore")
            if "wp:anchor" not in xml:
                continue
            # anchor 必须在 run 内：w:r > w:drawing > wp:anchor
            assert re.search(r"<w:r[^>]*>\s*<w:drawing", xml), "w:drawing 未包在 w:r 内"
            assert "behindDoc=\"1\"" in xml and "a:blip" in xml
        # header part 的 rels 必须指向 media
        rels = [n for n in z.namelist() if "header" in n and n.endswith(".rels")]
        assert rels and any(b"image" in z.read(n) for n in rels)


def test_docx_render_visible(fixtures, tmp_path, engine_options):
    """渲染级验收：LibreOffice 转 PDF 后页面出现水印（图片像素显著增加）。"""
    import shutil
    soffice = shutil.which("soffice") or r"D:\LibreOffice\program\soffice.exe"
    if not Path(soffice).exists():
        pytest.skip("LibreOffice 不可用")
    from watermark_studio.formats import docx
    out_dir = tmp_path / "render"
    out_dir.mkdir()
    dst = out_dir / "wm.docx"
    docx.add(fixtures["docx"], dst, engine_options())
    subprocess.run([soffice, "--headless", "--convert-to", "pdf",
                    "--outdir", str(out_dir), str(dst)],
                   capture_output=True, timeout=120)
    pdf = out_dir / "wm.pdf"
    assert pdf.exists(), "LibreOffice 转换失败"
    import pypdfium2 as pdfium
    pil = pdfium.PdfDocument(str(pdf))[0].render(scale=1.0).to_pil().convert("RGB")
    nonwhite = sum(1 for px in list(pil.getdata()) if px[0] < 245 or px[1] < 245 or px[2] < 245)  # noqa: PIL 兼容旧版
    assert nonwhite > 2000, f"页面近乎空白（{nonwhite} 非白像素），水印未渲染"


def test_xlsx_watermark_layer(fixtures, tmp_path, engine_options):
    """xlsx 水印 = 每张工作表一层全页透明水印图（斜穿内容，屏幕/打印均可见）。"""
    from openpyxl import load_workbook
    from watermark_studio.formats import xlsx
    dst = tmp_path / "out.xlsx"
    xlsx.add(fixtures["xlsx"], dst, engine_options())
    wb = load_workbook(str(dst))
    assert len(wb["示例"]._images) == 1  # 水印图层已挂到工作表
    with zipfile.ZipFile(dst) as z:  # 图层确实入库
        assert any(n.startswith("xl/media/") for n in z.namelist())


def test_xlsx_render_visible(fixtures, tmp_path, engine_options):
    """渲染级验收：LibreOffice 转 PDF 后水印斜穿内容（像素显著增加）。"""
    import shutil
    soffice = shutil.which("soffice") or r"D:\LibreOffice\program\soffice.exe"
    if not Path(soffice).exists():
        pytest.skip("LibreOffice 不可用")
    from watermark_studio.formats import xlsx
    out_dir = tmp_path / "render"
    out_dir.mkdir()
    dst = out_dir / "wm.xlsx"
    xlsx.add(fixtures["xlsx"], dst, engine_options())
    subprocess.run([soffice, "--headless", "--convert-to", "pdf",
                    "--outdir", str(out_dir), str(dst)],
                   capture_output=True, timeout=120)
    pdf = out_dir / "wm.pdf"
    assert pdf.exists(), "LibreOffice 转换失败"
    import pypdfium2 as pdfium
    pil = pdfium.PdfDocument(str(pdf))[0].render(scale=1.0).to_pil().convert("RGB")
    nonwhite = sum(1 for px in list(pil.getdata()) if px[0] < 245 or px[1] < 245 or px[2] < 245)  # noqa: PIL 兼容旧版
    assert nonwhite > 2000, f"页面近乎空白（{nonwhite} 非白像素），水印未渲染"


def test_pptx_every_slide(fixtures, tmp_path, engine_options):
    from pptx import Presentation
    from watermark_studio.formats import pptx
    dst = tmp_path / "out.pptx"
    pptx.add(fixtures["pptx"], dst, engine_options())
    prs = Presentation(str(dst))
    assert len(prs.slides) == 2
    for slide in prs.slides:
        texts = [sh.text_frame.text for sh in slide.shapes if sh.has_text_frame]
        assert any("水印测试" in t for t in texts)


def test_pptx_opacity_xml(fixtures, tmp_path, engine_options):
    from watermark_studio.formats import pptx
    dst = tmp_path / "out.pptx"
    pptx.add(fixtures["pptx"], dst, engine_options())
    with zipfile.ZipFile(dst) as z:
        slide1 = z.read("ppt/slides/slide1.xml").decode("utf-8")
        assert "<a:alpha" in slide1


# ── 图片格式（jpg/jpeg/png/bmp/webp/tiff/heic）─────────────────

def _pixel_diff(a_path, b_path) -> int:
    from PIL import Image, ImageChops
    a = Image.open(str(a_path)).convert("RGB")
    b = Image.open(str(b_path)).convert("RGB")
    if a.size != b.size:
        return 10**9
    diff = ImageChops.difference(a, b)
    bbox_groups = sum(1 for px in diff.get_flattened_data() if sum(px) > 10) if hasattr(diff, "get_flattened_data") else sum(1 for px in diff.getdata() if sum(px) > 10)
    return bbox_groups


@pytest.mark.parametrize("key", ["jpg", "jpeg", "png", "bmp", "webp", "tiff"])
def test_image_formats(fixtures, tmp_path, engine_options, key):
    from watermark_studio.formats import images
    dst = tmp_path / f"out.{key}"
    images.add(fixtures[key], dst, engine_options())
    assert dst.exists() and dst.stat().st_size > 0
    # 水印实际画上去了：与原图存在像素差异
    diff = _pixel_diff(fixtures[key], dst)
    assert diff > 50, f"{key} 像素差异过小（{diff}），水印疑似未渲染"
    # 尺寸不变
    from PIL import Image
    assert Image.open(str(dst)).size == Image.open(str(fixtures[key])).size


def test_image_heic(fixtures, tmp_path, engine_options):
    pytest.importorskip("pillow_heif")
    from watermark_studio.formats import images
    dst = tmp_path / "out.heic"
    images.add(fixtures["heic"], dst, engine_options())
    assert dst.exists() and dst.stat().st_size > 0


def test_image_corrupt(fixtures, tmp_path, engine_options):
    from watermark_studio.formats import images
    from watermark_studio.formats.engine_errors import WatermarkError
    bad = tmp_path / "bad.png"
    bad.write_bytes(b"not an image")
    with pytest.raises(WatermarkError) as e:
        images.add(bad, tmp_path / "out.png", engine_options())
    assert e.value.code == "corrupt"


# ── GIF 动图 ──────────────────────────────────────────────

def test_gif_frames_kept(fixtures, tmp_path, engine_options):
    from PIL import Image, ImageSequence
    from watermark_studio.formats import gif
    dst = tmp_path / "out.gif"
    gif.add(fixtures["gif"], dst, engine_options())
    out_frames = list(ImageSequence.Iterator(Image.open(str(dst))))
    in_frames = list(ImageSequence.Iterator(Image.open(str(fixtures["gif"]))))
    assert len(out_frames) == len(in_frames) == 3  # 动画保留
    # 至少一帧与原帧存在差异（水印叠加）
    assert _pixel_diff(fixtures["gif"], dst) > 0


# ── HTML ─────────────────────────────────────────────────

def test_html_injected(fixtures, tmp_path, engine_options):
    from watermark_studio.formats import html
    dst = tmp_path / "out.html"
    html.add(fixtures["html"], dst, engine_options())
    content = dst.read_text(encoding="utf-8")
    assert "wm-x-layer" in content and "data:image/svg+xml" in content
    assert "</head>" in content.lower()
    # 注入位置在 head 内：style 出现在 </head> 之前
    i_head = content.lower().index("</head>")
    assert content.index("wm-x-layer") < i_head


def test_html_idempotent(fixtures, tmp_path, engine_options):
    from watermark_studio.formats import html
    once = tmp_path / "once.html"
    html.add(fixtures["html"], once, engine_options())
    n1 = once.read_text(encoding="utf-8").count("wm-x-layer")
    twice = tmp_path / "twice.html"
    html.add(once, twice, engine_options())  # 二次处理不重复注入
    assert twice.read_text(encoding="utf-8").count("wm-x-layer") == n1


# ── Office 模板（dotx/xltx/potx 复用正文处理器）────────────────

def test_template_docx_roundtrip(fixtures, tmp_path, engine_options):
    import docx as docxlib
    from watermark_studio.formats import docx
    dst = tmp_path / "out.dotx"
    docx.add(fixtures["dotx"], dst, engine_options())
    d = docxlib.Document(str(dst))  # 能被正常读回
    assert dst.exists()


def test_template_xlsx_roundtrip(fixtures, tmp_path, engine_options):
    from openpyxl import load_workbook
    from watermark_studio.formats import xlsx
    dst = tmp_path / "out.xltx"
    xlsx.add(fixtures["xltx"], dst, engine_options())
    wb = load_workbook(str(dst))
    assert len(wb.active._images) == 1


def test_template_pptx_roundtrip(fixtures, tmp_path, engine_options):
    from pptx import Presentation
    from watermark_studio.formats import pptx
    dst = tmp_path / "out.potx"
    pptx.add(fixtures["potx"], dst, engine_options())
    prs = Presentation(str(dst))
    assert len(prs.slides) == 1


# ── 老格式（doc/xls/ppt → 新格式，依赖 LibreOffice）──────────────

def _soffice_available() -> bool:
    import shutil
    return bool(shutil.which("soffice") or Path(r"D:\LibreOffice\program\soffice.exe").exists())


@pytest.mark.skipif(not _soffice_available(), reason="LibreOffice 不可用")
@pytest.mark.parametrize("src_key,dst_ext", [("doc", ".docx"), ("xls", ".xlsx"), ("ppt", ".pptx")])
def test_legacy_converted(fixtures, tmp_path, engine_options, src_key, dst_ext):
    if src_key not in fixtures:
        pytest.skip("fixture 未生成（转换失败）")
    from watermark_studio.formats import legacy
    dst = tmp_path / f"out{dst_ext}"
    legacy.add(fixtures[src_key], dst, engine_options())
    assert dst.exists() and dst.stat().st_size > 0
