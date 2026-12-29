# PyInstaller 打包配置。运行：pyinstaller desktop/build.spec（产物在 dist/）
# 说明：docs/04-桌面版exe开发指南.md §4
import sys
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent  # spec 在 desktop/ 下，项目根是其上级

a = Analysis(
    [str(ROOT / "desktop" / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[],
    hiddenimports=[],
    hookspath=[],
    runtime_hooks=[],
    excludes=["unittest", "pydoc_data", "xmlrpc", "sqlite3", "test"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="WatermarkStudio",
    debug=False,
    strip=False,
    upx=False,
    console=False,          # 无黑窗
    icon=str(ROOT / "desktop" / "assets" / "icon.ico"),
    disable_windowed_traceback=False,
)
