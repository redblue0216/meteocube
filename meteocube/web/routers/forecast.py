"""预报路由（v2.1 统一入口）"""

import time

from fastapi import APIRouter, Depends, Request

from ...core.config import MeteoConfig
from ...core.constants import OPENMETEO_MODELS, OPENMETEO_VARIABLES
from ...core.exceptions import MeteoCubeException
from ...core.logger import get_logger, log_request, set_request_id
from ...models.common import Metadata
from ...models.requests import AdvancedForecastRequest
from ...models.responses import ApiResponse
from ...services.factory import RepositoryFactory
from ...utils.formatters import to_iso

logger = get_logger(__name__)
router = APIRouter(prefix="/forecast", tags=["forecast"])


def get_repo():
    return RepositoryFactory.get_or_create()


def make_metadata(request: Request, start: float, cached: bool = False, source: str = "openmeteo") -> Metadata:
    return Metadata(
        request_id=set_request_id(),
        timestamp=to_iso(),
        source=source,
        latency_ms=round((time.time() - start) * 1000, 2),
        cached=cached,
        version="2.2.1"
    )


@router.post("", response_model=ApiResponse[dict])
async def forecast(
    request: Request,
    body: AdvancedForecastRequest,
    repo=Depends(get_repo)
) -> ApiResponse[dict]:
    """统一预报查询入口：支持单点坐标或范围 bbox，变量/模型/日期范围自选"""
    start = time.time()
    if body.coordinates:
        data = await repo.advanced_forecast(
            latitude=body.coordinates.latitude,
            longitude=body.coordinates.longitude,
            variables=body.variables,
            time_resolution=body.time_resolution,
            models=body.models,
            start_date=body.start_date,
            end_date=body.end_date,
            timezone=body.timezone,
        )
    elif body.bbox:
        data = await repo.range_forecast(
            bbox=body.bbox,
            variables=body.variables,
            time_resolution=body.time_resolution,
            models=body.models,
            start_date=body.start_date,
            end_date=body.end_date,
            timezone=body.timezone,
        )
    else:
        from ...core.exceptions import ParameterException
        raise ParameterException("必须提供 coordinates 或 bbox 之一", field="location")

    meta = make_metadata(request, start, source="openmeteo")
    resp = ApiResponse.success(data=data, metadata=meta)
    log_request(logger, "POST /forecast", time.time() - start, 200, source="openmeteo")
    return resp


@router.get("/variables")
async def list_variables() -> ApiResponse[dict]:
    """获取支持的气象变量列表"""
    start = time.time()
    data = {
        "hourly": OPENMETEO_VARIABLES["hourly"],
        "daily": OPENMETEO_VARIABLES["daily"],
        "current": OPENMETEO_VARIABLES["current"],
    }
    meta = make_metadata(None, start, source="internal")
    return ApiResponse.success(data=data, metadata=meta)


@router.get("/models")
async def list_models() -> ApiResponse[dict]:
    """获取支持的数据产品源（天气模型）列表"""
    start = time.time()
    data = {"models": OPENMETEO_MODELS}
    meta = make_metadata(None, start, source="internal")
    return ApiResponse.success(data=data, metadata=meta)
