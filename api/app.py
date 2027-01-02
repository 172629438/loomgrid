# -*- coding: utf-8 -*-
"""FastAPI 应用：阶段 2 的 API 层。

分层规则：api/ 不得 import 任何 UI 框架（PySide6 等）。
它只做「把 services 与 core 的能力暴露成 HTTP」，不含业务逻辑。

启动：
    python -m uvicorn api.app:app --reload --port 8000

验收（硬闸门）：不用前端，纯 curl 跑通完整流程。

本地 API 安全边界（环境变量，均在未设置时保持原有行为）
------------------------------------------------------
LGM_ALLOWED_ORIGINS  逗号分隔，覆盖默认 CORS 白名单
                     （默认 http://127.0.0.1:8899、http://localhost:8899、null）
LGM_API_TOKEN        非空时要求所有 /api/* 请求带 X-API-Token；
                     GET /api/health 作为存活探针放行，CORS 预检 OPTIONS 放行；
                     未设置（或空串）时不校验，兼容现有本地调用与测试。
"""
from __future__ import annotations

import hmac
import logging
import os

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from api.routes_calc import router as calc_router
from api.routes_export import router as export_router
from api.routes_ingest import router as ingest_router
from api.routes_plot import router as plot_router
from api.routes_preview import router as preview_router
from api.routes_simulate import router as simulate_router
from api.ws_progress import router as ws_router
from api.schemas import Envelope

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = FastAPI(
    title="LoomGrid Fusion API",
    version="3.0.0",
    description=(
        "负荷曲线批量生成工具的后端接口。\n\n"
        "**量纲警告**：/api/calc/capacity 同时返回 `daily_demand`（kWh，电池该装多大）"
        "与 `daily_throughput_kwh_per_day`（kWh/天，一天能搬多少能量）——"
        "两者不可互换、不可比较。"
    ),
)

# CORS：前端页面跑在 http://127.0.0.1:8899（静态服务）或 file://，
# 而 API 跑在 8000 —— 跨源。允许本机任意端口，不开放给外部来源。
# 只允许开发期静态服务与桌面壳（pywebview 的 file:// origin 是 "null"）。
# 打包后如果壳改用 http://127.0.0.1:<port>，把那个来源加进这个列表。
# 部署方可用 LGM_ALLOWED_ORIGINS（逗号分隔）覆盖；未设置或为空时用默认列表。
_DEFAULT_ALLOWED_ORIGINS = [
    "http://127.0.0.1:8899",
    "http://localhost:8899",
    # v0.6.1（S-02，经 gpt-6.3-astra 评审选 B）：默认不再允许 Origin: null ——
    # 任意网页的 sandbox iframe 就是 null 来源，可借 /api/ingest/allow 读本地表格。
    # pywebview/file:// 壳若确实需要，请显式设 LGM_ALLOWED_ORIGINS 包含 null。
]


def _allowed_origins_from_env() -> list[str]:
    raw = os.environ.get("LGM_ALLOWED_ORIGINS")
    if raw is None:
        return list(_DEFAULT_ALLOWED_ORIGINS)
    origins = [o.strip() for o in raw.split(",") if o.strip()]
    return origins or list(_DEFAULT_ALLOWED_ORIGINS)


ALLOWED_ORIGINS = _allowed_origins_from_env()


class _EnvCORSMiddleware(CORSMiddleware):
    """每次请求按 LGM_ALLOWED_ORIGINS 判定来源。

    CORSMiddleware 默认在构造时固化 allow_origins；这里改成运行期读取，
    让部署覆盖与测试都能直接通过环境变量生效，未设置时行为等同默认列表。
    """

    def is_allowed_origin(self, origin: str) -> bool:
        if self.allow_all_origins:
            return True
        if self.allow_origin_regex is not None and self.allow_origin_regex.fullmatch(origin):
            return True
        origins = _allowed_origins_from_env()
        if "*" in origins:
            return True
        return origin in origins



def _same_origin(request: Request, origin: str) -> bool:
    """Origin 的 host 是否与请求 Host 相同（同源写请求放行）。"""
    try:
        from urllib.parse import urlsplit
        o = urlsplit(origin)
        host = (request.headers.get("host") or "").strip().lower()
        return bool(host) and o.netloc.strip().lower() == host
    except Exception:
        return False


@app.middleware("http")
async def _api_token_guard(request: Request, call_next):
    """可选 API Token 门禁：仅当 LGM_API_TOKEN 非空时启用。

    · 未设置（或空串）：保持原有本地调用行为，不校验任何请求。
    · 设置后：除 GET /api/health（存活探针）与 OPTIONS 预检外，
      所有 /api/* 请求都必须带 X-API-Token，否则返回 401 + 统一 Envelope。
    """
    token = (os.environ.get("LGM_API_TOKEN") or "").strip()
    path = request.url.path
    if token and path.startswith("/api/") and path.rstrip("/") != "/api/health":
        if request.method == "OPTIONS":
            return await call_next(request)
        got = request.headers.get("x-api-token", "")
        if not got:
            return JSONResponse(
                status_code=401,
                content=Envelope(ok=False, error={
                    "code": "API_TOKEN_REQUIRED",
                    "message": "缺少 X-API-Token 请求头",
                    "detail": {"path": path},
                }).model_dump(),
            )
        if not hmac.compare_digest(got.encode("utf-8"), token.encode("utf-8")):
            return JSONResponse(
                status_code=401,
                content=Envelope(ok=False, error={
                    "code": "API_TOKEN_INVALID",
                    "message": "X-API-Token 无效",
                    "detail": {"path": path},
                }).model_dump(),
            )
    # v3.2.31fix（F-SEC-02）：浏览器跨站 multipart 是「简单请求」——CORS 只拦读响应，
    # 不拦写副作用。无 token 模式下，写请求若带 Origin 且非同源/不在白名单 → 403。
    if (not token and request.method not in ("GET", "HEAD", "OPTIONS")
            and path.startswith("/api/")):
        origin = request.headers.get("origin")
        if origin and not _same_origin(request, origin) and origin not in _allowed_origins_from_env():
            return JSONResponse(
                status_code=403,
                content=Envelope(ok=False, error={
                    "code": "CROSS_ORIGIN_FORBIDDEN",
                    "message": "跨站写请求被拒绝（Origin 不在允许列表）",
                    "detail": {"origin": origin, "path": path},
                }).model_dump(),
            )
    return await call_next(request)


# 先注册 Token 守卫、后注册 CORS：Starlette 后添加的中间件在最外层，
# 这样预检 OPTIONS 由 CORS 直接放行，401 响应也能带上 CORS 头。
app.add_middleware(
    _EnvCORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-API-Token"],
)

app.include_router(ingest_router)
app.include_router(preview_router)
app.include_router(calc_router)
app.include_router(plot_router)
app.include_router(export_router)
app.include_router(simulate_router)
app.include_router(ws_router)



@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    """未预期异常也走统一包络，不把堆栈直接吐给前端。"""
    logging.getLogger(__name__).exception("unhandled error on %s", request.url.path)
    return JSONResponse(
        status_code=500,
        content=Envelope(ok=False, error={
            "code": "INTERNAL_ERROR",
            "message": f"服务端异常：{type(exc).__name__}",
            "detail": {"path": request.url.path},
        }).model_dump(),
    )


@app.exception_handler(RequestValidationError)
async def validation_failed(request: Request, exc: RequestValidationError):
    """参数校验失败（422）也包成 Envelope。

    v2.3.15fix: FastAPI 默认把校验错误直接吐成 `{"detail": [...]}`，
    而本 API 其余所有返回（成功与业务错误）都是 `{ok, data, error}`。
    前端若统一按 `body.ok` 判断，遇到 422 拿到的是 undefined——
    要么当成功处理（拿到空数据），要么报一个没说清楚哪个字段错了的错。

    错误码仍用 422（不改成 200），只把 body 结构统一，前端既能只看 ok，
    也能靠 HTTP 状态码分支。
    """
    fields = []
    for e in exc.errors():
        loc = [str(x) for x in (e.get("loc") or []) if x != "body"]
        fields.append({"field": ".".join(loc) or "?",
                       "why": str(e.get("msg") or e.get("type") or "invalid")})
    summary = "；".join(f"{f['field']}：{f['why']}" for f in fields[:5]) or "请求参数不合法"
    return JSONResponse(
        status_code=422,
        content=Envelope(ok=False, error={
            "code": "VALIDATION_ERROR",
            "message": summary,
            "detail": {"fields": fields, "path": request.url.path},
        }).model_dump(),
    )


@app.get("/api/health", response_model=Envelope, tags=["meta"])
def health():
    """存活探针：同时确认核心模块可导入（分层破了这里会红）。"""
    from core.ingest import _smart_classify_columns  # noqa: F401
    from services.capacity import DemandBasis  # noqa: F401
    from services.config import Config  # noqa: F401
    from services.provider import DataProvider  # noqa: F401
    return Envelope(ok=True, data={
        "status": "ok",
        "modules": ["core.ingest", "services.config", "services.provider", "services.capacity"],
        "demand_basis": [b.value for b in DemandBasis],
        "endpoints": [
            "POST /api/ingest/allow", "POST /api/ingest/inspect", "POST /api/ingest/mapping",
            "GET /api/preview", "POST /api/calc/spaces", "POST /api/calc/capacity",
            "POST /api/plot/fit",
            "POST /api/export/run", "GET /api/export/status", "GET /api/export/report",
            "GET /api/simulate/templates", "POST /api/simulate/load",
            "POST /api/simulate/apply",
            "WS /ws/progress",
        ],
    }).model_dump()


# ── 根路径 ──────────────────────────────────────────────────
# 这里曾经 307 跳到 /views/v1-workbench.html —— 那个页面随 web/ 一起删了，
# 留着就成了死链接：调试时访问 8000/ 会 404，WebView2 导航到根也会撞墙。
# 改成一个自描述的 JSON：说清「界面在哪、后端在哪」，不给 api 加行为。
@app.get("/", include_in_schema=False)
def root():
    return {
        "app": "LoomGrid Pro backend",
        "note": "界面在 WinUI 3 应用中；这里是后端 API",
        "health": "/api/health",
        "docs": "/docs",
    }


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    """空 favicon：避免控制台一条 404。真图标以后再补。"""
    from fastapi.responses import Response
    return Response(status_code=204)


# ── 前端静态文件 ────────────────────────────────────────────
# 开发期用 python -m http.server 跑 web/，但打包成 exe 后没有那个服务 ——
# 必须由 FastAPI 自己提供。**挂载必须放在所有路由定义之后**：
# app.mount("/") 按注册顺序匹配，挂在前面会把 /api/health 这类路由盖住。
# 目录来源：环境变量 LGM_WEB_DIR（launcher 会设），否则回落到仓库里的 web/。
_WEB_DIR = os.environ.get("LGM_WEB_DIR") or os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")
if os.path.isdir(_WEB_DIR):
    app.mount("/", StaticFiles(directory=_WEB_DIR, html=True), name="web")
