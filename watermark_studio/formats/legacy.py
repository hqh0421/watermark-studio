"""老格式水印处理器：doc/xls/ppt 走 LibreOffice 无头转新格式。规格：docs/08-格式扩展方案.md §3.3。

- soffice 转 docx/xlsx/pptx 到临时目录 → 复用现有处理器 → 输出新格式
  （产品文案注明：老格式输出为新格式）
- soffice 单实例锁：模块级串行化，避免并发转换冲突
- soffice 缺失 → converter_missing（GUI/小程序提示安装或用新格式）
"""

import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

from . import docx, pptx, xlsx
from .engine_errors import WatermarkError

_SOFFICE_CANDIDATES = (
    shutil.which("soffice"),
    r"D:\LibreOffice\program\soffice.exe",
    r"C:\Program Files\LibreOffice\program\soffice.exe",
)

# LibreOffice 无头模式单实例，跨线程串行
_LOCK = threading.Lock()

# 老扩展名 → (目标扩展名, 目标处理器, soffice 目标格式)
_LEGACY = {
    ".doc": (".docx", docx.add, "docx"),
    ".xls": (".xlsx", xlsx.add, "xlsx"),
    ".ppt": (".pptx", pptx.add, "pptx"),
}


def find_soffice() -> str:
    for c in _SOFFICE_CANDIDATES:
        if c and Path(c).exists():
            return c
    return ""


def add(src: Path, dst: Path, options) -> str:
    soffice = find_soffice()
    if not soffice:
        raise WatermarkError("converter_missing", "未找到 LibreOffice（soffice），无法处理老格式")
    target_ext, handler, out_fmt = _LEGACY[src.suffix.lower()]

    with tempfile.TemporaryDirectory(prefix="wm-legacy-") as td:
        converted = Path(td) / f"converted{target_ext}"
        with _LOCK:
            try:
                proc = subprocess.run(
                    [soffice, "--headless", "--convert-to", out_fmt,
                     "--outdir", str(converted.parent), str(src)],
                    capture_output=True, timeout=180)
            except subprocess.TimeoutExpired as e:
                raise WatermarkError("converter_missing", "LibreOffice 转换超时") from e
        produced = converted.parent / (src.stem + target_ext)
        if not proc.returncode == 0 or not produced.exists():
            raise WatermarkError("corrupt", f"LibreOffice 转换失败：{src.name}")
        return handler(produced, dst, options)
