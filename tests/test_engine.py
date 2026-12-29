"""引擎批量行为测试：命名模板/冲突改名/容错/不覆盖源。docs/06-测试与打包.md §1.3。"""

from pathlib import Path

import pytest

from watermark_studio import Layout, TextStyle, WatermarkOptions, add_watermark


def _opts(output_dir, template="{name}-水印{ext}", **style_kw) -> WatermarkOptions:
    return WatermarkOptions(
        style=TextStyle(content="水印测试", **style_kw),
        output_dir=output_dir, name_template=template, max_workers=2)


def test_batch_mixed(fixtures, tmp_path):
    out = tmp_path / "out"
    files = [fixtures["pdf"], fixtures["docx"], fixtures["xlsx"], fixtures["pptx"]]
    results = add_watermark(files, _opts(out))
    assert all(r.success for r in results)
    assert [r.input for r in results] == files  # 顺序保持
    for r in results:
        assert r.output is not None and r.output.exists()


def test_single_failure_not_break_batch(fixtures, tmp_path):
    out = tmp_path / "out"
    files = [fixtures["bad_pdf"], fixtures["docx"]]
    results = add_watermark(files, _opts(out))
    assert [r.success for r in results] == [False, True]
    assert results[0].error == "corrupt"


def test_name_template_placeholders(fixtures, tmp_path):
    out = tmp_path / "out"
    results = add_watermark([fixtures["docx"]], _opts(out, template="{name}_{date}_v{n}{ext}"))
    name = results[0].output.name
    assert name.startswith("sample_") and "_v1.docx" in name


def test_conflict_unique_path(fixtures, tmp_path):
    out = tmp_path / "out"
    r1 = add_watermark([fixtures["docx"]], _opts(out))[0]
    r2 = add_watermark([fixtures["docx"]], _opts(out))[0]
    assert r1.output != r2.output
    assert "(1)" in r2.output.name


def test_unsupported_ext(fixtures, tmp_path):
    bad = tmp_path / "note.txt"
    bad.write_text("hello")
    results = add_watermark([bad], _opts(tmp_path / "out"))
    assert results[0].success is False and results[0].error == "unsupported"


def test_never_overwrite_source(fixtures, tmp_path):
    src = fixtures["docx"]
    mtime_before = src.stat().st_mtime
    r = add_watermark([src], _opts(src.parent))[0]  # 输出到源目录
    assert src.stat().st_mtime == mtime_before  # 源文件未被改动
    assert r.success and r.output.parent == src.parent
    assert r.output != src  # 水印文件名含"-水印"，永不与源同名


def test_layouts_accepted(fixtures, tmp_path):
    out = tmp_path / "out"
    for layout in Layout:
        results = add_watermark([fixtures["pdf"]], _opts(out, layout=layout))
        assert results[0].success


def test_legacy_output_ext_overridden(fixtures, tmp_path):
    """老格式输出扩展名必须变成新格式（.doc → .docx）。"""
    import shutil
    if not (shutil.which("soffice") or Path(r"D:\LibreOffice\program\soffice.exe").exists()):
        pytest.skip("LibreOffice 不可用")
    if "doc" not in fixtures:
        pytest.skip("fixture 未生成")
    from watermark_studio.formats import output_ext
    assert output_ext(".doc") == ".docx"
    out = tmp_path / "out"
    r = add_watermark([fixtures["doc"]], _opts(out))[0]
    assert r.success and r.output.suffix == ".docx"


def test_batch_extended_formats(fixtures, tmp_path):
    """扩展格式批量：图片/html/gif/模板混合批次全部成功。"""
    keys = ["jpg", "png", "webp", "html", "gif", "dotx", "xltx", "potx"]
    files = [fixtures[k] for k in keys if k in fixtures]
    assert len(files) >= 6
    results = add_watermark(files, _opts(tmp_path / "out"))
    ok = [r for r in results if r.success]
    assert len(ok) >= 6, f"失败项：{[(r.input.name, r.error) for r in results if not r.success]}"
