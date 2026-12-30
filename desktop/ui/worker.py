"""后台线程：调用核心引擎，结果经 queue 回传 UI。

设计：docs/04-桌面版exe开发指南.md §3。引擎逐文件完成即回调，进度条实时刷新。
"""

import queue
import threading
from pathlib import Path

from watermark_studio import Layout, TextStyle, WatermarkOptions, add_watermark, add_watermark_to_dir


def build_options(style_kwargs: dict, output_dir: Path, template: str) -> WatermarkOptions:
    style = TextStyle(**style_kwargs)
    return WatermarkOptions(style=style, output_dir=output_dir, name_template=template)


def run_job(files: list[Path], options: WatermarkOptions,
            result_queue: queue.Queue, progress_cb=None, recipients_csv=None) -> None:
    """在后台线程执行。完成后投递 ("done", results)；异常投递 ("error", msg)。"""
    def _progress(done: int, total: int):
        result_queue.put(("progress", done, total))

    try:
        options.progress_callback = _progress if progress_cb else None
        if recipients_csv:
            from watermark_studio.distribution import distribute
            report = distribute(files, options, recipients_csv)
            result_queue.put(("manifest", str(report.manifest)))
            results = report.results
        else:
            results = add_watermark(files, options)
        result_queue.put(("done", results))
    except Exception as e:  # noqa: BLE001 —— UI 兜底
        result_queue.put(("error", str(e)[:200]))


def scan_directory(directory: Path, recursive: bool = True) -> list[Path]:
    from watermark_studio.formats import SUPPORTED_EXTENSIONS
    pattern = "**/*" if recursive else "*"
    return [p for p in sorted(Path(directory).glob(pattern))
            if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS]
