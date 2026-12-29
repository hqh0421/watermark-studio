"""格式注册表：扩展名 → 处理器。新增格式只需在此注册，engine 不改。"""

from typing import Callable

from . import docx, gif, html, images, legacy, pdf, pptx, xlsx

# 统一签名: add(src: Path, dst: Path, options: WatermarkOptions) -> str（返回字体/渲染器标记）
HANDLERS: dict[str, Callable] = {
    # 文档
    ".pdf": pdf.add,
    ".docx": docx.add,
    ".xlsx": xlsx.add,
    ".pptx": pptx.add,
    # 图片（jpg/jpeg/png/bmp/webp/tiff；heic 在 images 模块内按可选依赖启用）
    **{ext: images.add for ext in images.IMAGE_EXTS},
    ".gif": gif.add,
    # 网页
    ".html": html.add,
    ".htm": html.add,
    # Office 模板（包结构与正文一致，直接复用处理器；输出保持模板扩展名）
    ".dotx": docx.add,
    ".xltx": xlsx.add,
    ".potx": pptx.add,
    # 老格式（LibreOffice 转 docx/xlsx/pptx 后处理，输出为新格式）
    ".doc": legacy.add,
    ".xls": legacy.add,
    ".ppt": legacy.add,
}

SUPPORTED_EXTENSIONS = tuple(HANDLERS.keys())

# 老格式输出为新格式（docs/08 §3.3）：源扩展名 → 输出扩展名
OUTPUT_EXT_OVERRIDES = {".doc": ".docx", ".xls": ".xlsx", ".ppt": ".pptx"}


def output_ext(src_ext: str) -> str:
    """给定源扩展名，返回输出文件应使用的扩展名。"""
    return OUTPUT_EXT_OVERRIDES.get(src_ext.lower(), src_ext.lower())
