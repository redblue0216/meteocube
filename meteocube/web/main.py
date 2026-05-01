"""FastAPI 主应用（v2.2）"""

import asyncio
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from ..core.config import MeteoConfig
from ..core.exceptions import MeteoCubeException
from ..core.logger import get_logger, set_request_id
from ..database.sqlite import SQLiteStore
from ..models.common import Metadata
from ..models.responses import ApiResponse
from ..utils.formatters import to_iso
from .routers import alerts, batch, export, forecast, health, logs, weather

logger = get_logger(__name__)

# v2.2.1: 内存限流计数器（IP -> {count, reset_time}）
# 注意：多 worker 模式下每个进程独立计数，生产环境建议配合 Nginx/HAProxy 限流
_rate_limit_store: dict = {}
_MAX_BODY_SIZE = 1024 * 1024  # 1MB


def _is_production() -> bool:
    return os.getenv("METEO_ENV", "development").lower() == "production"


def _get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


async def _check_rate_limit(client_ip: str, endpoint: str) -> tuple[bool, int, int]:
    """检查限流，返回 (allowed, remaining, retry_after)"""
    config = MeteoConfig().rate_limit
    if not config.enabled:
        return True, -1, 0

    if endpoint.startswith("/export"):
        window, max_req = config.export
    elif endpoint == "/alerts/global":
        window, max_req = config.alerts_global
    elif endpoint.startswith("/alerts"):
        window, max_req = config.alerts
    else:
        window, max_req = config.default

    now = time.time()
    key = f"{client_ip}:{endpoint}"
    cfg = _rate_limit_store.get(key)
    if not cfg or now > cfg["reset_time"]:
        _rate_limit_store[key] = {"count": 1, "reset_time": now + window}
        return True, max_req - 1, 0

    if cfg["count"] >= max_req:
        retry_after = int(cfg["reset_time"] - now)
        return False, 0, max(retry_after, 1)

    cfg["count"] += 1
    return True, max_req - cfg["count"], 0


def create_app() -> FastAPI:
    """应用工厂"""
    config = MeteoConfig()

    # v2.2.1: 设置更大的默认线程池，支撑 100+ 并发 to_thread() 调用
    loop = asyncio.get_event_loop()
    loop.set_default_executor(ThreadPoolExecutor(max_workers=config.concurrency.thread_pool_size))
    logger.info(f"ThreadPoolExecutor initialized: max_workers={config.concurrency.thread_pool_size}")

    app = FastAPI(
        title="MeteoCube",
        description="基于 Open-Meteo 和 MeteoAlarm 的气象数据服务 v2.2",
        version="2.2.1",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )

    # v2.2.1: CORS 支持环境变量配置
    cors_origins = os.getenv("METEO_CORS_ORIGINS", "*")
    allow_origins = [o.strip() for o in cors_origins.split(",")] if cors_origins != "*" else ["*"]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allow_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # v2.2.1: 请求体大小限制中间件（使用 Content-Length，避免消费请求体流）
    @app.middleware("http")
    async def limit_body_size(request: Request, call_next):
        if request.method in ("POST", "PUT", "PATCH"):
            content_length = request.headers.get("content-length")
            if content_length and int(content_length) > _MAX_BODY_SIZE:
                meta = Metadata(
                    request_id=set_request_id(),
                    timestamp=to_iso(),
                    source="internal",
                    latency_ms=0,
                    cached=False,
                    version="2.2.1"
                )
                return JSONResponse(
                    status_code=413,
                    content=ApiResponse.error(
                        code="PAYLOAD_TOO_LARGE",
                        message=f"请求体超过 {_MAX_BODY_SIZE // 1024 // 1024}MB 限制",
                        metadata=meta
                    ).model_dump()
                )
        return await call_next(request)

    # JSON Body 兼容中间件（自动识别 curl -d 发送的 JSON 字符串）
    @app.middleware("http")
    async def json_body_compat(request: Request, call_next):
        content_type = request.headers.get("content-type", "")
        if request.method in ("POST", "PUT", "PATCH"):
            if "application/json" not in content_type:
                body = await request.body()
                if body:
                    try:
                        json.loads(body)
                        new_headers = []
                        for k, v in request.scope["headers"]:
                            if k == b"content-type":
                                new_headers.append((k, b"application/json"))
                            else:
                                new_headers.append((k, v))
                        request.scope["headers"] = new_headers
                        async def receive():
                            return {"type": "http.request", "body": body}
                        request = Request(request.scope, receive)
                    except (json.JSONDecodeError, UnicodeDecodeError):
                        pass
        return await call_next(request)

    # v2.2.1: 限流中间件
    @app.middleware("http")
    async def rate_limit_middleware(request: Request, call_next):
        if request.url.path in ("/api/docs", "/api/redoc", "/api/openapi.json", "/health"):
            return await call_next(request)
        client_ip = _get_client_ip(request)
        allowed, remaining, retry_after = await _check_rate_limit(client_ip, request.url.path)
        if not allowed:
            from ..models.common import Metadata
            meta = Metadata(
                request_id=set_request_id(),
                timestamp=to_iso(),
                source="internal",
                latency_ms=0,
                cached=False,
                version="2.2.1"
            )
            return JSONResponse(
                status_code=429,
                content=ApiResponse.error(
                    code="RATE_LIMITED",
                    message=f"请求过于频繁，请 {retry_after} 秒后再试",
                    metadata=meta
                ).model_dump(),
                headers={"Retry-After": str(retry_after), "X-RateLimit-Remaining": "0"}
            )
        response = await call_next(request)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response

    # 请求中间件（请求ID、耗时日志、入库）
    @app.middleware("http")
    async def add_request_id(request: Request, call_next):
        rid = request.headers.get("X-Request-ID") or set_request_id()
        start = time.time()
        response = await call_next(request)
        latency = time.time() - start
        response.headers["X-Request-ID"] = rid

        # v2.2.1: 日志写入改为后台异步任务，零阻塞 event loop
        try:
            store = SQLiteStore()
            asyncio.create_task(asyncio.to_thread(
                store.log_request,
                request_id=rid,
                endpoint=f"{request.method} {request.url.path}",
                status_code=response.status_code,
                latency_ms=round(latency * 1000, 2),
                source="",
                params=dict(request.query_params),
            ))
        except Exception as e:
            logger.warning(f"Failed to log request: {e}")

        logger.info(
            f"{request.method} {request.url.path} status={response.status_code} latency={latency*1000:.2f}ms"
        )
        return response

    # 全局异常处理
    @app.exception_handler(MeteoCubeException)
    async def meteo_exception_handler(request: Request, exc: MeteoCubeException):
        from ..models.common import Metadata
        meta = Metadata(
            request_id=set_request_id(),
            timestamp=to_iso(),
            source="internal",
            latency_ms=0,
            cached=False,
            version="2.2.1"
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=ApiResponse.error(
                code=exc.code,
                message=exc.message,
                metadata=meta,
                data=exc.details
            ).model_dump()
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception):
        from ..models.common import Metadata
        meta = Metadata(
            request_id=set_request_id(),
            timestamp=to_iso(),
            source="internal",
            latency_ms=0,
            cached=False,
            version="2.2.1"
        )
        logger.exception("Unhandled exception")
        # v2.2.1: 生产环境脱敏，不暴露原始异常信息
        if _is_production():
            message = "内部服务错误"
        else:
            message = str(exc) or "内部服务错误"
        return JSONResponse(
            status_code=500,
            content=ApiResponse.error(
                code="INTERNAL_ERROR",
                message=message,
                metadata=meta
            ).model_dump()
        )

    # 根路由
    @app.get("/api")
    async def root():
        return {"message": "MeteoCube API", "version": "2.2.1"}

    # 注册业务路由
    app.include_router(weather.router)
    app.include_router(forecast.router)
    app.include_router(alerts.router)
    app.include_router(batch.router)
    app.include_router(export.router)
    app.include_router(logs.router)
    app.include_router(health.router)

    # 前端静态文件（作为 fallback）
    static_path = config.service.frontend_static_path
    if static_path and os.path.isdir(static_path):
        app.mount("/", StaticFiles(directory=static_path, html=True), name="static")
    else:
        default_static = Path(__file__).parent / "static"
        if default_static.exists():
            app.mount("/", StaticFiles(directory=str(default_static), html=True), name="static")

    return app
