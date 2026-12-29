"""批量调度器。规格：docs/03-核心引擎设计.md §3、§6。

- 单文件失败不中断批次，逐文件产出 TaskResult
- 永不覆盖源文件；输出冲突自动 (1)(2)… 改名
- ThreadPoolExecutor 并行，结果顺序与输入一致
"""

import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .formats import HANDLERS, output_ext
from .models import TaskResult, WatermarkOptions
from .utils import DEFAULT_TEMPLATE, render_name, unique_path
from .formats.engine_errors import WatermarkError


def _safe_unlink(p: Path) -> None:
    """清理失败产物；文件被外部进程占用时跳过（如 soffice 转换句柄延迟释放）。"""
    try:
        p.unlink(missing_ok=True)
    except OSError:
        pass


def _target_for(src: Path, options: WatermarkOptions, index: int) -> Path:
    out_dir = options.output_dir or src.parent / "watermarked"
    out_dir.mkdir(parents=True, exist_ok=True)
    # 渲染名基于源名，但扩展名按处理器输出口径（老格式 → 新格式）
    target = out_dir / render_name(options.name_template or DEFAULT_TEMPLATE, src, index)
    real_ext = output_ext(src.suffix.lower())
    if target.suffix.lower() != real_ext:
        target = target.with_suffix(real_ext)
    return target if options.overwrite else unique_path(target)


def _process_one(src: Path, dst: Path, options: WatermarkOptions, index: int) -> TaskResult:
    start = time.perf_counter()
    result = TaskResult(input=src, output=dst)
    try:
        handler = HANDLERS.get(src.suffix.lower())
        if handler is None:
            raise WatermarkError("unsupported", f"不支持的格式：{src.suffix}")
        result.font_used = handler(src, dst, options)
        result.success = True
    except WatermarkError as e:
        result.error = e.code
        if dst.exists():  # 半途产出视为失败，清理
            _safe_unlink(dst)
    except Exception as e:  # noqa: BLE001 —— 单文件损坏不中断批次
        result.error = str(e)[:200]
        if dst.exists():
            _safe_unlink(dst)
    result.elapsed_ms = int((time.perf_counter() - start) * 1000)
    return result


def add_watermark(files, options: WatermarkOptions | None = None) -> list[TaskResult]:
    """批量入口：路径列表 → 结果列表（顺序一致）。"""
    options = options or WatermarkOptions()
    paths = [Path(f) for f in files]
    targets = [_target_for(p, options, i) for i, p in enumerate(paths)]

    total = len(paths)
    done = 0
    with ThreadPoolExecutor(max_workers=max(1, options.max_workers)) as pool:
        futures = [pool.submit(_process_one, p, t, options, i)
                   for i, (p, t) in enumerate(zip(paths, targets))]
        results = [None] * total
        for future, index in zip(futures, range(total)):
            results[index] = future.result()
            done += 1
            if options.progress_callback:
                try:
                    options.progress_callback(done, total)
                except Exception:
                    pass  # 进度回调异常不影响处理
        return results


def add_watermark_to_dir(directory, options=None, recursive: bool = True) -> list[TaskResult]:
    """目录扫描便捷入口。"""
    directory = Path(directory)
    pattern = "**/*" if recursive else "*"
    files = [p for p in sorted(directory.glob(pattern))
             if p.is_file() and p.suffix.lower() in HANDLERS]
    return add_watermark(files, options)
