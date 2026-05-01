"""天气路由（v2.1 简化版）"""

import time
from typing import Any

from fastapi import APIRouter, Depends, Query, Request

from ...core.config import MeteoConfig
from ...core.exceptions import MeteoCubeException
from ...core.logger import get_logger, log_request, set_request_id
from ...models.common import Metadata
from ...models.requests import BaseWeatherRequest
from ...models.responses import ApiResponse, CurrentWeatherResponse
from ...services.factory import RepositoryFactory
from ...utils.formatters import to_iso
from ...utils.validators import validate_coordinates

logger = get_logger(__name__)
router = APIRouter(prefix="/weather", tags=["weather"])


def get_repo():
    return RepositoryFactory.get_or_create()


def make_metadata(request: Request, start: float, cached: bool = False) -> Metadata:
    return Metadata(
        request_id=set_request_id(),
        timestamp=to_iso(),
        source="openmeteo",
        latency_ms=round((time.time() - start) * 1000, 2),
        cached=cached,
        version="2.2.1"
    )


@router.get("/current", response_model=ApiResponse[CurrentWeatherResponse])
async def get_current(
    request: Request,
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    timezone: str = Query("UTC"),
    repo=Depends(get_repo)
) -> ApiResponse[CurrentWeatherResponse]:
    """获取当前天气"""
    start = time.time()
    validate_coordinates(latitude, longitude)
    req = BaseWeatherRequest(coordinates={"latitude": latitude, "longitude": longitude}, timezone=timezone)
    data = await repo.get_current(req)
    cached = data.pop("_cached", False)
    meta = make_metadata(request, start, cached)
    resp = ApiResponse.success(data=CurrentWeatherResponse(**data), metadata=meta)
    log_request(logger, "GET /weather/current", time.time() - start, 200, source="openmeteo")
    return resp
