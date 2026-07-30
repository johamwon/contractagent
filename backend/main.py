"""
合同管理 Agent —— FastAPI 入口。
本地访问：http://127.0.0.1:8800
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend import jobs
from backend.api import contracts, reminders, system
from backend.authz import is_authorized
from backend.config import BASE_DIR, settings
from backend.reminder.scheduler import shutdown_scheduler, start_scheduler
from backend.runtime import load_overrides
from backend.store.db import init_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("contractagent")

FRONTEND = BASE_DIR / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    load_overrides()
    jobs.start_worker()
    start_scheduler()
    log.info("合同管理 Agent 已启动 → http://%s:%d", settings.host, settings.port)
    yield
    shutdown_scheduler()
    jobs.stop_worker()


app = FastAPI(title="合同管理 Agent", version="0.1.0", lifespan=lifespan)


@app.middleware("http")
async def no_cache_static(request, call_next):
    """前端为本地静态文件，禁缓存以便更新后立即生效（避免浏览器用旧 JS/CSS）。"""
    resp = await call_next(request)
    if request.url.path.startswith("/static") or request.url.path == "/":
        resp.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return resp


@app.middleware("http")
async def access_guard(request, call_next):
    """访问控制:本机始终放行；非本机需 access token，否则 401（防误绑 0.0.0.0 暴露）。"""
    client = request.client.host if request.client else ""
    provided = request.headers.get("X-Access-Token") or request.query_params.get("token")
    if not is_authorized(client, settings.access_token, provided):
        return JSONResponse(
            {"detail": "未授权：非本机访问需配置并携带 access token（CA_ACCESS_TOKEN）。"},
            status_code=401)
    return await call_next(request)


app.include_router(contracts.router)
app.include_router(reminders.router)
app.include_router(system.router)


# ---- 全局语义检索（跨合同） ----
@app.get("/api/search")
def search(q: str, k: int = 8):
    from backend.index.vector import search as vsearch
    from backend.store import repo

    hits = vsearch(q, contract_id=None, k=k)
    titles: dict[str, str] = {}
    for h in hits:
        cid = h["contract_id"]
        if cid not in titles:
            c = repo.get_contract(cid)
            titles[cid] = (c or {}).get("title") or "（未命名）"
        h["contract_title"] = titles[cid]
    return hits


# ---- 前端 ----
app.mount("/static", StaticFiles(directory=FRONTEND / "static"), name="static")


@app.get("/")
def index():
    return FileResponse(FRONTEND / "templates" / "index.html")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.main:app", host=settings.host, port=settings.port, reload=False)
