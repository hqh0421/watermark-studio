"""Watermark Studio 核心引擎。

批量给 PDF / Word / Excel / PPT 添加文字水印。
规格见 docs/03-核心引擎设计.md（接口一经实现保持向后兼容）。
"""

__version__ = "0.3.0"

from .models import Layout, TaskResult, TextStyle, WatermarkOptions

__all__ = [
    "add_watermark",
    "add_watermark_to_dir",
    "WatermarkOptions",
    "TextStyle",
    "TaskResult",
    "Layout",
    "__version__",
]


def add_watermark(files, options=None) -> list:
    """批量入口。TODO: 按 docs/03-核心引擎设计.md §2 实现（M1）。"""
    from .engine import add_watermark as _impl

    return _impl(files, options)


def add_watermark_to_dir(directory, options=None, recursive=True) -> list:
    """目录扫描便捷入口。TODO: 按 docs/03-核心引擎设计.md §2 实现（M1）。"""
    from .engine import add_watermark_to_dir as _impl

    return _impl(directory, options, recursive)
