"""job 目录管理（M3）：jobs/{job_id}/{in,out}；30 分钟 TTL 清理。见 05 文档 §3。
核心引擎不感知本模块——它只拿到磁盘路径。
"""

import asyncio
import os
import shutil
import time
import uuid
from pathlib import Path

BASE_DIR = Path(os.getenv("WM_JOBS_DIR", "/data/wm-jobs"))
TTL_SECONDS = 30 * 60
SWEEP_INTERVAL = 5 * 60


def create_job() -> tuple[str, Path]:
    job_id = uuid.uuid4().hex[:12]
    job_dir = BASE_DIR / job_id
    (job_dir / "in").mkdir(parents=True, exist_ok=True)
    (job_dir / "out").mkdir(parents=True, exist_ok=True)
    return job_id, job_dir


def safe_name(name: str) -> str:
    """只保留文件名本身，拒绝路径穿越；空名给默认名。"""
    cleaned = Path(name or "").name.strip()
    if not cleaned or cleaned in {".", ".."}:
        return "upload"
    return cleaned[:200]


def cleanup_expired(now: float | None = None) -> int:
    now = time.time() if now is None else now
    removed = 0
    if not BASE_DIR.exists():
        return removed
    for job_dir in BASE_DIR.iterdir():
        if not job_dir.is_dir():
            continue
        try:
            if now - job_dir.stat().st_mtime > TTL_SECONDS:
                shutil.rmtree(job_dir, ignore_errors=True)
                removed += 1
        except OSError:
            continue
    return removed


async def ttl_loop() -> None:
    while True:
        cleanup_expired()
        await asyncio.sleep(SWEEP_INTERVAL)
