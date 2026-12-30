"""Local release regression: trace copies and manifest, protected inputs and layout."""
import hashlib
import io
import json
import queue
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest
from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DictionaryObject, NameObject, RectangleObject
from reportlab.pdfgen import canvas
from docx import Document
from openpyxl import Workbook, load_workbook
from pptx import Presentation
from pptx.util import Inches

from watermark_studio import Layout, TextStyle, WatermarkOptions, add_watermark
from watermark_studio.distribution import distribute, load_recipients
from watermark_studio.formats import HANDLERS
from watermark_studio.formats.engine_errors import WatermarkError

ROOT = Path(__file__).resolve().parents[1]


def _pdf(path):
    c = canvas.Canvas(str(path), pagesize=(600, 800))
    c.drawString(20, 780, "Original content")
    c.showPage()
    c.save()
    return path


def _image(path, color="white"):
    Image.new("RGB", (1000, 800), color).save(path)
    return path


def _csv(path, values="recipient\n经销商甲\n经销商乙\n"):
    path.write_text(values, encoding="utf-8-sig")
    return path


def _opts(out, **kw):
    return WatermarkOptions(style=TextStyle(content="内部资料", opacity=.3, layout=Layout.CENTER),
                            output_dir=out, **kw)


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_equal_basenames_and_overwrite_source_are_safe(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(); b.mkdir()
    p, q = _image(a / "same.png", "white"), _image(b / "same.png", "blue")
    before = [_sha(p), _sha(q)]
    results = add_watermark([p, q], _opts(tmp_path / "out", name_template="{name}{ext}"))
    assert all(r.success for r in results)
    assert len({r.output for r in results}) == 2
    results = add_watermark([p, q], _opts(a, name_template="{name}{ext}", overwrite=True))
    assert all(r.success and r.output not in {p, q} for r in results)
    assert len({r.output for r in results}) == 2 and before == [_sha(p), _sha(q)]


def test_failed_overwrite_does_not_delete_existing_output(tmp_path, monkeypatch):
    src = _image(tmp_path / "image.png")
    out = tmp_path / "out"; out.mkdir()
    expected = out / "image.png"; expected.write_bytes(b"existing")
    def fail(src, dst, options):
        dst.write_bytes(b"incomplete")
        raise WatermarkError("corrupt", "synthetic")
    monkeypatch.setitem(HANDLERS, ".png", fail)
    r = add_watermark([src], _opts(out, name_template="{name}{ext}", overwrite=True))[0]
    assert not r.success and expected.read_bytes() == b"existing"
    assert list(out.iterdir()) == [expected]


def test_concurrent_output_conflict_preserves_other_writer(tmp_path, monkeypatch):
    src = _image(tmp_path / "image.png")
    out = tmp_path / "out"
    expected = out / "image.png"
    def race(src, dst, options):
        dst.write_bytes(b"candidate")
        expected.write_bytes(b"other process")
        return "fixture"
    monkeypatch.setitem(HANDLERS, ".png", race)
    r = add_watermark([src], _opts(out, name_template="{name}{ext}"))[0]
    assert not r.success and r.error == "output_conflict"
    assert expected.read_bytes() == b"other process"


@pytest.mark.parametrize("values", ["recipient\nA\nA\n", "recipient\n\u202eabc\n",
                                     "other\nAlice\n", "recipient\n", "recipient\nA,B\n"])
def test_csv_invalid_is_rejected(tmp_path, values):
    with pytest.raises(ValueError):
        load_recipients(_csv(tmp_path / "list.csv", values))


def test_protected_pdfs_and_office_fail_closed(tmp_path):
    base = _pdf(tmp_path / "base.pdf")
    encrypted = tmp_path / "encrypted.pdf"
    w = PdfWriter(clone_from=str(base))
    w.encrypt(user_password="", owner_password="owner")
    with encrypted.open("wb") as stream:
        w.write(stream)
    signature_enabled = tmp_path / "signature.pdf"
    w = PdfWriter(clone_from=str(base))
    w._root_object[NameObject("/Perms")] = DictionaryObject({
        NameObject("/DocMDP"): DictionaryObject()})
    with signature_enabled.open("wb") as stream:
        w.write(stream)
    sheet = tmp_path / "protected.xlsx"
    wb = Workbook(); wb.active.protection.sheet = True; wb.save(sheet)
    doc = tmp_path / "signed.docx"
    d = Document(); d.add_paragraph("Protected"); d.save(doc)
    # Synthetic OPC signature marker tests the conservative preflight, not cryptographic verification.
    with zipfile.ZipFile(doc, "a") as z:
        z.writestr("_xmlsignatures/sig1.xml", "<fixture/>")
    paths = [encrypted, signature_enabled, sheet, doc]
    before = [_sha(p) for p in paths]
    out = tmp_path / "out"
    results = add_watermark(paths, _opts(out))
    assert [r.error for r in results] == ["encrypted", "signed_document",
                                        "protected_document", "signed_document"]
    assert not any(out.iterdir())
    assert before == [_sha(p) for p in paths]


def test_pdf_mixed_crop_rotate_retains_geometry_and_center(tmp_path):
    pdfium = pytest.importorskip("pypdfium2")
    from PIL import ImageChops
    src = tmp_path / "mixed.pdf"
    w = PdfWriter()
    for rotate, width, height in [(0, 600, 800), (90, 700, 500), (180, 600, 800), (270, 700, 500)]:
        p = w.add_blank_page(width=width, height=height)
        p.mediabox = RectangleObject([20, 30, width+20, height+30])
        p.cropbox = RectangleObject([70, 90, width-10, height-10])
        p.rotate(rotate)
    with src.open("wb") as stream:
        w.write(stream)
    dst = add_watermark([src], _opts(tmp_path / "out"))[0]
    assert dst.success, dst.error
    with pdfium.PdfDocument(str(dst.output)) as rendering:
        output = PdfReader(str(dst.output)); original = PdfReader(str(src))
        for index, (a, b) in enumerate(zip(original.pages, output.pages)):
            assert list(a.mediabox) == list(b.mediabox)
            assert list(a.cropbox) == list(b.cropbox) and a.rotation == b.rotation
            assert "内部资料" in b.extract_text()
            im = rendering[index].render(scale=.6).to_pil().convert("RGB")
            diff = ImageChops.difference(im, Image.new("RGB", im.size, "white")).getbbox()
            assert diff, index
            x1, y1, x2, y2 = diff
            assert abs((x1+x2)/2 - im.width/2) <= im.width*.15
            assert abs((y1+y2)/2 - im.height/2) <= im.height*.15


def test_image_large_layer_scaling_preserves_source_pixels(tmp_path, monkeypatch):
    from watermark_studio.formats import images
    src = tmp_path / "pattern.png"
    im = Image.new("RGB", (1003, 803))
    im.putdata([((x*29)%256, (x*43)%256, (x*101)%256) for x in range(1003*803)])
    im.save(src)
    monkeypatch.setattr(images, "_MAX_EDGE", 450)
    result = add_watermark([src], _opts(tmp_path / "out"))[0]
    assert result.success, result.error
    actual = Image.open(result.output).convert("RGB")
    assert actual.size == im.size
    assert actual.crop((0,0,50,50)).tobytes() == im.crop((0,0,50,50)).tobytes()


def test_multiframe_static_image_refused(tmp_path):
    src = tmp_path / "pages.tiff"
    first = Image.new("RGB", (1000,800), "white")
    first.save(src, save_all=True, append_images=[Image.new("RGB", first.size, "blue")])
    r = add_watermark([src], _opts(tmp_path / "out"))[0]
    assert not r.success and r.error == "multi_frame"


def test_real_cli_distribution_all_common_formats(tmp_path):
    pdf = _pdf(tmp_path / "报价.pdf")
    png = _image(tmp_path / "产品.png")
    doc = tmp_path / "说明.docx"
    d = Document(); d.add_paragraph("original paragraph"); d.save(doc)
    xls = tmp_path / "清单.xlsx"
    wb = Workbook(); wb.active["A1"] = "=1+2"; wb.active["B2"] = "original"; wb.save(xls)
    ppt = tmp_path / "演示.pptx"
    prs = Presentation(); slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.shapes.add_textbox(Inches(1), Inches(1), Inches(2), Inches(1)).text = "original slide"
    prs.save(ppt)
    paths = [pdf, png, doc, xls, ppt]
    before = {p: _sha(p) for p in paths}
    recipients = _csv(tmp_path / "recipients.csv", "recipient\n经销商甲\n../../经销商乙\n")
    proc = subprocess.run([sys.executable, str(ROOT/"cli.py"), *map(str, paths),
                           "-o", str(tmp_path/"out"), "--recipients", str(recipients),
                           "--layout", "tile", "--opacity", ".3", "--json"],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert proc.returncode == 0, (proc.stdout, proc.stderr)
    result = json.loads(proc.stdout)
    assert result["success"] == result["total"] == 10
    manifest = Path(result["manifest"])
    raw = manifest.read_text(encoding="utf-8")
    data = json.loads(raw)
    assert data["status"] == "complete" and data["expected_copies"] == 10
    items = data["items"]
    assert len({i["id"] for i in items}) == len({i["output"] for i in items}) == 10
    assert {i["recipient"] for i in items} == {"经销商甲", "../../经销商乙"}
    assert str(tmp_path) not in raw  # no absolute source path
    outputs = {}
    for i in items:
        assert i["status"] == "created"
        path = manifest.parent / i["output"]
        assert path.resolve().is_relative_to(manifest.parent.resolve())
        assert i["id"] in path.name and "经销商" not in i["output"]
        assert _sha(path) == i["output_sha256"]
        assert i["source_sha256"] == before[tmp_path/i["source_name"]]
        outputs[(i["recipient"], path.suffix)] = path
        if path.suffix == ".pdf":
            text = PdfReader(str(path)).pages[0].extract_text()
            assert i["id"] in text and i["recipient"] in text and "Original content" in text
        elif path.suffix == ".docx":
            assert Document(str(path)).paragraphs[0].text == "original paragraph"
        elif path.suffix == ".xlsx":
            sh = load_workbook(path).active
            assert sh["A1"].value == "=1+2" and sh["B2"].value == "original"
            assert len(sh._images) == 1
        elif path.suffix == ".pptx":
            texts = [shape.text for shape in Presentation(str(path)).slides[0].shapes if shape.has_text_frame]
            assert any(i["id"] in x and i["recipient"] in x for x in texts)
            assert "original slide" in texts
        elif path.suffix == ".png":
            assert Image.open(path).size == Image.open(png).size
    # Recipient-specific raster layers actually differ, not just filename/metadata.
    from PIL import ImageChops
    a, b = [outputs[(r, ".png")] for r in ("经销商甲", "../../经销商乙")]
    assert ImageChops.difference(Image.open(a).convert("RGB"), Image.open(b).convert("RGB")).getbbox()
    for ext, prefix in ((".docx", "word/media/"), (".xlsx", "xl/media/")):
        def media(p):
            with zipfile.ZipFile(p) as z:
                return [z.read(n) for n in z.namelist() if n.startswith(prefix)]
        assert media(outputs[("经销商甲", ext)]) != media(outputs[("../../经销商乙", ext)])
    for p in paths:
        assert _sha(p) == before[p]


def test_desktop_worker_reports_manifest_and_partial_without_false_success(tmp_path):
    from desktop.ui.worker import run_job
    pdf = _pdf(tmp_path / "normal.pdf")
    corrupt = tmp_path / "bad.pdf"; corrupt.write_bytes(b"not a pdf")
    q = queue.Queue()
    csv = _csv(tmp_path / "list.csv")
    run_job([pdf, corrupt], _opts(tmp_path / "out"), q, progress_cb=True, recipients_csv=csv)
    messages = list(q.queue)
    assert [m[1:] for m in messages if m[0] == "progress"] == [(1,4),(2,4),(3,4),(4,4)]
    manifest = Path(next(m[1] for m in messages if m[0] == "manifest"))
    items = json.loads(manifest.read_text(encoding="utf-8"))
    assert items["status"] == "partial"
    results = next(m[1] for m in messages if m[0] == "done")
    assert [r.success for r in results] == [True, False, True, False]
    assert len(list((manifest.parent/"copies").rglob("*.pdf"))) == 2
    assert not any(i["output_sha256"] for i in items["items"] if i["status"] == "failed")


def test_trace_unsupported_does_not_make_batch(tmp_path):
    src = tmp_path / "page.html"; src.write_text("<html/>")
    with pytest.raises(ValueError):
        distribute([src], _opts(tmp_path / "out"), _csv(tmp_path / "list.csv"))
    assert not (tmp_path/"out").exists()
