"""一键打包加密版 exe（Nuitka 编译 = 机器码，逆向难度远高于 PyInstaller 字节码）。

用法：.venv/Scripts/python.exe desktop/build.py
产物：build/nuitka/WatermarkStudio.exe（复制到 dist/ 分发）

说明：
- PyInstaller 6.x 已移除 --key 加密，且其字节码可被 pyinstxtractor 还原；
- Nuitka 全量 C 编译无此问题，MinGW 由 Nuitka 自动管理（已缓存）；
- 首次编译约 20~40 分钟，增量（ccache）后数分钟。
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

CMD = [
    sys.executable, "-m", "nuitka",
    "--standalone", "--onefile",
    "--assume-yes-for-downloads",
    "--enable-plugin=tk-inter",
    "--windows-console-mode=disable",
    f"--windows-icon-from-ico={ROOT / 'desktop' / 'assets' / 'icon.ico'}",
    "--windows-product-name=Watermark Studio",
    "--windows-company-name=WatermarkStudio",
    "--windows-file-version=0.2.0",
    "--windows-product-version=0.2.0",
    "--include-package=watermark_studio",
    "--include-package=tkinterdnd2",
    "--include-package-data=customtkinter",
    "--include-package-data=reportlab",
    "--include-package-data=tkinterdnd2",  # tkdnd 原生库（拖拽）
    f"--output-dir={ROOT / 'build' / 'nuitka'}",
    "--output-filename=WatermarkStudio.exe",
    str(ROOT / "desktop" / "main.py"),
]


def main() -> int:
    proc = subprocess.run(CMD, cwd=str(ROOT))
    if proc.returncode != 0:
        return proc.returncode
    exe = ROOT / "build" / "nuitka" / "WatermarkStudio.exe"
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    (dist / "WatermarkStudio.exe").write_bytes(exe.read_bytes())  # 替换交付物
    print(f"\n打包完成，已同步到 {dist / 'WatermarkStudio.exe'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
