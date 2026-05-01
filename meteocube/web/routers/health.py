"""健康检查路由"""

import time
from typing import Any

from fastapi import APIRouter, Request

from ...core.config import MeteoConfig
from ...core.logger import get_logger, set_request_id
from ...models.common import Metadata
from ...models.responses import ApiResponse, HealthResponse
from ...services.factory import RepositoryFactory
from ...utils.formatters import to_iso

logger = get_logger(__name__)
router = APIRouter(prefix="/health", tags=["health"])

_start_time = time.time()


@router.get("", response_model=ApiResponse[HealthResponse])
async def health_check(request: Request) -> ApiResponse[HealthResponse]:
    """健康检查：监控上游SDK可用性、服务状态"""
    start = time.time()
    repo = RepositoryFactory.get_or_create()
    services = await repo.health_check()
    all_up = all(s["status"] == "up" for s in services)
    status = "up" if all_up else "degraded" if any(s["status"] == "up" for s in services) else "down"
    uptime = time.time() - _start_time
    health_data = HealthResponse(
        status=status,
        services=services,
        uptime_seconds=round(uptime, 2),
        version="2.2.1"
    )
    meta = Metadata(
        request_id=set_request_id(),
        timestamp=to_iso(),
        source="internal",
        latency_ms=round((time.time() - start) * 1000, 2),
        cached=False,
        version="2.2.1"
    )
    return ApiResponse.success(data=health_data, metadata=meta)
