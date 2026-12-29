"""生成测试样例文件到 tests/fixtures/（不入 git）。运行：python tests/make_fixtures.py"""

from pathlib import Path

FIX = Path(__file__).parent / "fixtures"


def make_all() -> dict[str, Path]:
    FIX.mkdir(parents=True, exist_ok=True)
    made: dict[str, Path] = {}

    # pdf（reportlab 生成两页）
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    import io
    from pypdf import PdfWriter
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    for i in range(2):
        c.drawString(100, 700, f"Sample page {i + 1}")
        c.showPage()
    c.save()
    buf.seek(0)
    w = PdfWriter()
    w.append(buf)
    made["pdf"] = FIX / "sample.pdf"
    with open(made["pdf"], "wb") as f:
        w.write(f)

    # docx
    import docx as docxlib
    d = docxlib.Document()
    d.add_paragraph("第一段示例文本")
    d.add_paragraph("第二段示例文本")
    made["docx"] = FIX / "sample.docx"
    d.save(str(made["docx"]))

    # xlsx
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "示例"
    for row in range(1, 4):
        for col in range(1, 6):
            ws.cell(row=row, column=col, value=f"cell{row}{col}")
    made["xlsx"] = FIX / "sample.xlsx"
    wb.save(str(made["xlsx"]))

    # pptx
    from pptx import Presentation
    from pptx.util import Inches
    prs = Presentation()
    for i in range(2):
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = f"第 {i + 1} 页"
    made["pptx"] = FIX / "sample.pptx"
    prs.save(str(made["pptx"]))

    # 损坏文件（测批次容错）
    made["bad_pdf"] = FIX / "bad.pdf"
    made["bad_pdf"].write_bytes(b"this is not a pdf at all")

    _make_images(made)
    _make_gif(made)
    _make_html(made)
    _make_templates(made)
    _make_legacy(made)
    return made


def _make_images(made: dict) -> None:
    """jpg/jpeg/png/bmp/webp/tiff/heic 样例（含 EXIF 方向 + CMYK 场景覆盖在测试内另行构造）。"""
    from PIL import Image, ImageDraw
    try:
        from pillow_heif import register_heif_opener
        register_heif_opener()
        heif_ok = True
    except ImportError:
        heif_ok = False
    img = Image.new("RGB", (400, 300), (235, 240, 245))
    d = ImageDraw.Draw(img)
    d.rectangle([20, 20, 380, 280], outline=(90, 90, 90), width=3)
    d.text((60, 140), "sample image", fill=(30, 30, 30))
    for key, fmt in (("jpg", "JPEG"), ("jpeg", "JPEG"), ("png", "PNG"),
                     ("bmp", "BMP"), ("webp", "WEBP"), ("tiff", "TIFF")):
        p = FIX / f"sample.{key}"
        img.save(p, format=fmt)
        made[key] = p
    if heif_ok:
        p = FIX / "sample.heic"
        img.save(p, format="HEIF")
        made["heic"] = p


def _make_gif(made: dict) -> None:
    from PIL import Image, ImageDraw
    frames = []
    for i in range(3):
        f = Image.new("RGB", (300, 200), (250, 245 - i * 10, 240))
        ImageDraw.Draw(f).text((110, 90), f"frame{i}", fill=(40, 40, 40))
        frames.append(f)
    p = FIX / "sample.gif"
    frames[0].save(p, format="GIF", save_all=True, append_images=frames[1:], duration=200, loop=0)
    made["gif"] = p


def _make_html(made: dict) -> None:
    html = ("<!DOCTYPE html><html><head><title>样例页</title>"
            "<style>body{color:#222}</style></head>"
            "<body><h1>正文标题</h1><p>段落内容</p></body></html>")
    p = FIX / "sample.html"
    p.write_text(html, encoding="utf-8")
    made["html"] = p


def _make_templates(made: dict) -> None:
    """dotx/xltx/potx：由 python-docx/openpyxl/python-pptx 直接保存模板扩展名。"""
    import docx as docxlib
    from openpyxl import Workbook
    from pptx import Presentation
    p = FIX / "sample.dotx"
    d = docxlib.Document()
    d.add_paragraph("模板示例文本")
    d.save(str(p))
    made["dotx"] = p

    p = FIX / "sample.xltx"
    wb = Workbook()
    wb.active["A1"] = "模板表格"
    wb.save(str(p))
    made["xltx"] = p

    p = FIX / "sample.potx"
    prs = Presentation()
    prs.slides.add_slide(prs.slide_layouts[0]).shapes.title.text = "模板页"
    prs.save(str(p))
    made["potx"] = p


def _make_legacy(made: dict) -> None:
    """doc/xls/ppt：由 LibreOffice 从新格式转出（无 soffice 则跳过，测试相应 skip）。"""
    import shutil
    import subprocess
    soffice = shutil.which("soffice") or r"D:\LibreOffice\program\soffice.exe"
    if not Path(soffice).exists():
        return
    pairs = (("sample.docx", "doc"), ("sample.xlsx", "xls"), ("sample.pptx", "ppt"))
    for src_name, legacy_fmt in pairs:
        src = FIX / src_name
        if not src.exists():
            continue
        subprocess.run([soffice, "--headless", "--convert-to", legacy_fmt,
                        "--outdir", str(FIX), str(src)],
                       capture_output=True, timeout=180)
        out = FIX / f"sample.{legacy_fmt}"
        if out.exists():
            made[legacy_fmt] = out


if __name__ == "__main__":
    for k, v in make_all().items():
        print(f"{k}: {v}")
