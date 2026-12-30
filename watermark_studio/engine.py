"""Batch scheduler: isolated temporary outputs, ordered per-file outcomes."""
import os
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .formats import HANDLERS, output_ext
from .formats.engine_errors import WatermarkError
from .models import TaskResult, WatermarkOptions
from .utils import DEFAULT_TEMPLATE, render_name
from .formats.office_guard import check_office


def _key(path: Path) -> str:
    return os.path.normcase(str(path.resolve(strict=False)))


def _is_source(target: Path, sources: list[Path], source_keys: set[str]) -> bool:
    if _key(target) in source_keys:
        return True
    if target.exists():
        for src in sources:
            try:
                if target.samefile(src):
                    return True
            except OSError:
                pass
    return False


def _target_for(src: Path, options: WatermarkOptions, index: int,
                reserved: set[str], sources: list[Path], source_keys: set[str]) -> Path:
    out_dir = options.output_dir or src.parent / "watermarked"
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / render_name(options.name_template or DEFAULT_TEMPLATE, src, index)
    real_ext = output_ext(src.suffix.lower())
    if target.suffix.lower() != real_ext:
        target = target.with_suffix(real_ext)
    for n in range(10000):
        candidate = target if n == 0 else target.with_name(f"{target.stem}({n}){target.suffix}")
        key = _key(candidate)
        if key in reserved or _is_source(candidate, sources, source_keys):
            continue
        # Never follow a symlink or replace a directory, even with overwrite.
        if candidate.is_symlink() or (candidate.exists() and not candidate.is_file()):
            continue
        if candidate.exists() and not options.overwrite:
            continue
        reserved.add(key)
        return candidate
    raise RuntimeError("Cannot allocate a unique output filename")


def _publish(temp: Path, dst: Path, options: WatermarkOptions,
             sources: list[Path], source_keys: set[str]) -> None:
    if options.overwrite:
        if _is_source(dst, sources, source_keys) or dst.is_symlink():
            raise WatermarkError("output_conflict", "Output would replace a source or symlink")
        os.replace(temp, dst)
    else:
        # Windows rename is exclusive; on POSIX link is exclusive on the same filesystem.
        # Do not use replace in this branch, even when a concurrent process created dst.
        try:
            if os.name == "nt":
                os.rename(temp, dst)
            else:
                os.link(temp, dst)
        except FileExistsError as exc:
            raise WatermarkError("output_conflict", "Output appeared during processing") from exc


def _process_one(src: Path, dst: Path, options: WatermarkOptions,
                 sources: list[Path], source_keys: set[str]) -> TaskResult:
    start = time.perf_counter()
    result = TaskResult(input=src, output=dst)
    temp = None
    try:
        if not src.is_file():
            raise WatermarkError("not_found", "Input file does not exist")
        handler = HANDLERS.get(src.suffix.lower())
        if handler is None:
            raise WatermarkError("unsupported", "Unsupported input format")
        check_office(src)
        fd, name = tempfile.mkstemp(prefix=".wm-", suffix=dst.suffix, dir=dst.parent)
        temp = Path(name)
        os.close(fd)
        result.font_used = handler(src, temp, options)
        if not temp.is_file() or temp.stat().st_size == 0:
            raise WatermarkError("corrupt", "Handler returned no output")
        _publish(temp, dst, options, sources, source_keys)
        result.success = True
    except WatermarkError as e:
        result.error = e.code
    except Exception as e:
        result.error = str(e)[:200]
    finally:
        # A failed handler may delete only the temporary output it owns, never dst.
        if temp is not None:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass
    result.elapsed_ms = int((time.perf_counter() - start) * 1000)
    return result


def add_watermark(files, options: WatermarkOptions | None = None) -> list[TaskResult]:
    options = options or WatermarkOptions()
    paths = [Path(f) for f in files]
    source_keys = {_key(p) for p in paths}
    reserved: set[str] = set()
    targets = [_target_for(p, options, i, reserved, paths, source_keys) for i, p in enumerate(paths)]
    with ThreadPoolExecutor(max_workers=max(1, min(options.max_workers, 8))) as pool:
        futures = [pool.submit(_process_one, p, t, options, paths, source_keys)
                   for p, t in zip(paths, targets)]
        results = []
        for done, future in enumerate(futures, 1):
            results.append(future.result())
            if options.progress_callback:
                try:
                    options.progress_callback(done, len(paths))
                except Exception:
                    pass
        return results


def add_watermark_to_dir(directory, options=None, recursive: bool = True) -> list[TaskResult]:
    directory = Path(directory)
    pattern = "**/*" if recursive else "*"
    files = [p for p in sorted(directory.glob(pattern))
             if p.is_file() and p.suffix.lower() in HANDLERS]
    return add_watermark(files, options)
