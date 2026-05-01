"""日志路由（v2.1）"""

import asyncio
import time

from fastapi import APIRouter, Request

from ...core.logger import get_logger, set_request_id
from ...database.sqlite import SQLiteStore
from ...models.common import Metadata
from ...models.requests import FrontendLogRequest
from ...models.responses import ApiResponse
from ...utils.formatters import to_iso

logger = get_logger(__name__)
router = APIRouter(prefix="/logs", tags=["logs"])


def make_metadata(request: Request, start: float) -> Metadata:
    return Metadata(
        request_id=set_request_id(),
        timestamp=to_iso(),
        source="internal",
        latency_ms=round((time.time() - start) * 1000, 2),
        cached=False,
        version="2.2.1"
    )


@router.post("/frontend", response_model=ApiResponse[dict])
async def log_frontend(
    request: Request,
    body: FrontendLogRequest
) -> ApiResponse[dict]:
    """前端操作日志上报"""
    start = time.time()
    store = SQLiteStore()
    user_agent = request.headers.get("user-agent")
    await asyncio.to_thread(
        store.log_frontend,
        action=body.action,
        params=body.params,
        duration_ms=body.duration_ms,
        status=body.status,
        message=body.message,
        user_agent=user_agent,
    )
    meta = make_metadata(request, start)
    return ApiResponse.success(
        data={"logged": True},
        metadata=meta
    )


@router.get("/backend", response_model=ApiResponse[list])
async def get_backend_logs(
    request: Request,
    limit: int = 100,
    endpoint: str = ""
) -> ApiResponse[list]:
    """查询后端请求日志"""
    start = time.time()
    store = SQLiteStore()
    if endpoint:
        logs = await asyncio.to_thread(store.get_logs_by_endpoint, endpoint, limit=limit)
    else:
        logs = await asyncio.to_thread(store.get_logs, limit=limit)
    meta = make_metadata(request, start)
    return ApiResponse.success(data=logs, metadata=meta)


@router.get("/frontend", response_model=ApiResponse[list])
async def get_frontend_logs(
    request: Request,
    limit: int = 100
) -> ApiResponse[list]:
    """查询前端操作日志"""
    start = time.time()
    store = SQLiteStore()
    logs = await asyncio.to_thread(store.get_frontend_logs, limit=limit)
    meta = make_metadata(request, start)
    return ApiResponse.success(data=logs, metadata=meta)


@router.get("/all", response_model=ApiResponse[dict])
async def get_all_logs(
    request: Request,
    limit: int = 100
) -> ApiResponse[dict]:
    """查询所有日志（前后端合并）"""
    start = time.time()
    store = SQLiteStore()
    backend = await asyncio.to_thread(store.get_logs, limit=limit)
    frontend = await asyncio.to_thread(store.get_frontend_logs, limit=limit)
    meta = make_metadata(request, start)
    return ApiResponse.success(
        data={"backend": backend, "frontend": frontend},
        metadata=meta
    )
