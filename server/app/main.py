"""FastAPI 入口（M3）。设计：docs/05-小程序版开发指南.md。
挂载两个端点、启动 TTL 清理后台任务、单 IP 每分钟 30 次限流。
"""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from .api.routes import router
from .jobs import ttl_loop
from .rate_limit import limiter


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(ttl_loop())
    yield
    task.cancel()


app = FastAPI(title="Watermark Studio API", version="0.1.0", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.include_router(router)


@app.get("/api/health")
async def health():
    return {"ok": True}
