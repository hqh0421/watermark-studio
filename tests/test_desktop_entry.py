"""Optional native desktop integration, using disposable files and withdrawn window."""
import json
import time
from pathlib import Path

import pytest
from reportlab.pdfgen import canvas


def test_desktop_button_runs_local_trace_mode(tmp_path):
    tkinter = pytest.importorskip("tkinter")
    pytest.importorskip("customtkinter")
    pytest.importorskip("tkinterdnd2")
    from desktop.ui.app import App
    try:
        app = App()
    except tkinter.TclError as exc:
        pytest.skip(f"Native window unavailable: {exc}")
    try:
        app.withdraw()
        pdf = tmp_path / "test.pdf"
        c = canvas.Canvas(str(pdf))
        c.drawString(10, 100, "local fixture")
        c.showPage(); c.save()
        csv_path = tmp_path / "recipients.csv"
        csv_path.write_text("recipient\n测试甲\n测试乙\n", encoding="utf-8-sig")
        out = tmp_path / "out"
        app._append_files([pdf])
        app.out_var.set(str(out))
        app.recipients_var.set(str(csv_path))
        app.layout_var.set("center")
        app._run()  # actual button command, actual thread and queue polling
        deadline = time.monotonic() + 25
        while app.working and time.monotonic() < deadline:
            app.update()
            time.sleep(.025)
        assert not app.working, "desktop did not complete"
        assert "成功 2" in app.status_label.cget("text"), app.log.get("1.0", "end")
        manifest, = out.rglob("manifest.json")
        assert "本地追溯清单" in app.log.get("1.0", "end")
        assert json.loads(manifest.read_text(encoding="utf-8"))["status"] == "complete"
        assert len(list(out.rglob("*.pdf"))) == 2
    finally:
        # Do not touch the user's saved configuration.
        app.destroy()
