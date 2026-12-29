"""HTTP 路由（M3）。契约：docs/05-小程序版开发指南.md §2。

POST /api/watermark   multipart: files[] + options(JSON 字符串) → jobId + 分文件结果
GET  /api/file/{job_id}/{filename}   下载处理后文件（路径穿越校验 + RFC 5987 中文文件名）
"""

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from watermark_studio import add_watermark

from ..jobs import BASE_DIR, TTL_SECONDS, create_job, safe_name
from ..rate_limit import limiter
from ..schemas import WatermarkOptionsIn

router = APIRouter(prefix="/api", tags=["watermark"])
MAX_FILE_BYTES = 10 * 1024 * 1024


@router.post("/watermark")
@limiter.limit("30/minute")
async def watermark(
    request: Request,
    files: list[UploadFile] = File(...),
    options: str = Form(...),
):
    try:
        options_dict = json.loads(options)
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="options 不是合法 JSON")
    try:
        opts = WatermarkOptionsIn(**options_dict)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors())

    job_id, job_dir = create_job()
    in_dir = job_dir / "in"
    out_dir = job_dir / "out"

    items = []
    for index, upload in enumerate(files):
        name = safe_name(upload.filename)
        payload = await upload.read()
        if len(payload) > MAX_FILE_BYTES:
            items.append({"name": name, "success": False, "error": "too_large", "url": None})
            continue
        # 每个文件放独立子目录：既避免同名冲突，又让引擎按原始文件名渲染输出名
        src = in_dir / str(index) / name
        src.parent.mkdir(parents=True, exist_ok=True)
        src.write_bytes(payload)
        items.append({"name": name, "success": False, "error": None, "url": None, "_src": src})

    sources = [item["_src"] for item in items if "_src" in item]
    if sources:
        results = await run_in_threadpool(add_watermark, sources, opts.to_engine(out_dir))
        by_input = {str(result.input): result for result in results}
    else:
        by_input = {}

    for item in items:
        src = item.pop("_src", None)
        if src is None:
            continue
        result = by_input.get(str(src))
        if result and result.success and result.output:
            out_name = Path(result.output).name
            item["name"] = out_name
            item["success"] = True
            item["error"] = None
            item["url"] = f"/api/file/{job_id}/{quote(out_name)}"
        else:
            item["error"] = (result.error if result else "not_found") or "corrupt"

    expires_at = (datetime.now(timezone.utc) + timedelta(seconds=TTL_SECONDS))
    return {
        "jobId": job_id,
        "files": items,
        "expiresAt": expires_at.isoformat().replace("+00:00", "Z"),
    }


@router.get("/file/{job_id}/{filename}")
async def download_file(job_id: str, filename: str):
    if not re.fullmatch(r"[0-9a-f]{12}", job_id):
        raise HTTPException(status_code=400, detail="非法的任务编号")
    if filename in {"", ".", ".."} or "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="非法的文件名")

    path = BASE_DIR / job_id / "out" / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="文件不存在或已过期")

    headers = {"Content-Disposition": "attachment; filename*=UTF-8''" + quote(filename)}
    return FileResponse(path, media_type="application/octet-stream", headers=headers)
