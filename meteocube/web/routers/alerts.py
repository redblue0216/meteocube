"""预警路由（v2.1 增强版）"""

import time

from fastapi import APIRouter, Depends, Query, Request

from ...core.exceptions import MeteoCubeException
from ...core.logger import get_logger, log_request, set_request_id
from ...models.common import Metadata
from ...models.requests import AlertRangeRequest, AlertRequest, AlertsGlobalRequest
from ...models.responses import AlertsResponse, ApiResponse
from ...services.factory import RepositoryFactory
from ...utils.formatters import to_iso

logger = get_logger(__name__)
router = APIRouter(prefix="/alerts", tags=["alerts"])


def get_repo():
    return RepositoryFactory.get_or_create()


@router.get("", response_model=ApiResponse[AlertsResponse])
async def get_alerts(
    request: Request,
    country: str = Query(..., min_length=2, max_length=2),
    region: str = Query(None),
    repo=Depends(get_repo)
) -> ApiResponse[AlertsResponse]:
    """获取气象预警（v1.0 兼容）"""
    start = time.time()
    req = AlertRequest(country=country.upper(), region=region)
    data = await repo.get_alerts(req)
    cached = data.pop("_cached", False)
    meta = Metadata(
        request_id=set_request_id(),
        timestamp=to_iso(),
        source="meteoalarm",
        latency_ms=round((time.time() - start) * 1000, 2),
        cached=cached,
        version="2.2.1"
    )
    resp = ApiResponse.success(data=AlertsResponse(**data), metadata=meta)
    log_request(logger, "GET /alerts", time.time() - start, 200, source="meteoalarm")
    return resp


@router.post("/batch", response_model=ApiResponse[dict])
async def batch_alerts(
    request: Request,
    body: AlertRangeRequest,
    repo=Depends(get_repo)
) -> ApiResponse[dict]:
    """多国批量预警查询（v2.0）"""
    start = time.time()
    data = await repo.alerts_range(
        countries=body.countries,
        start_date=body.start_date,
        end_date=body.end_date,
    )
    meta = Metadata(
        request_id=set_request_id(),
        timestamp=to_iso(),
        source="meteoalarm",
        latency_ms=round((time.time() - start) * 1000, 2),
        cached=False,
        version="2.2.1"
    )
    resp = ApiResponse.success(data=data, metadata=meta)
    log_request(logger, "POST /alerts/batch", time.time() - start, 200, source="meteoalarm")
    return resp


@router.post("/history", response_model=ApiResponse[dict])
async def alerts_history(
    request: Request,
    country: str = Query(..., min_length=2, max_length=2),
    start_date: str = Query(..., pattern=r"^\d{4}-\d{2}-\d{2}$"),
    end_date: str = Query(..., pattern=r"^\d{4}-\d{2}-\d{2}$"),
    region: str = Query(None),
    repo=Depends(get_repo)
) -> ApiResponse[dict]:
    """预警历史查询（按时间范围过滤）"""
    start = time.time()
    data = await repo.alerts_history(country, start_date, end_date, region)
    meta = Metadata(
        request_id=set_request_id(),
        timestamp=to_iso(),
        source="meteoalarm",
        latency_ms=round((time.time() - start) * 1000, 2),
        cached=False,
        version="2.2.1"
    )
    resp = ApiResponse.success(data=data, metadata=meta)
    log_request(logger, "POST /alerts/history", time.time() - start, 200, source="meteoalarm")
    return resp


@router.post("/global", response_model=ApiResponse[dict])
async def alerts_global(
    request: Request,
    body: AlertsGlobalRequest,
    repo=Depends(get_repo)
) -> ApiResponse[dict]:
    """查询给定时间范围内所有有预警的区域（v2.0.8）"""
    start = time.time()
    data = await repo.alerts_global(
        start_date=body.start_date,
        end_date=body.end_date,
    )
    meta = Metadata(
        request_id=set_request_id(),
        timestamp=to_iso(),
        source="meteoalarm",
        latency_ms=round((time.time() - start) * 1000, 2),
        cached=False,
        version="2.2.1"
    )
    resp = ApiResponse.success(data=data, metadata=meta)
    log_request(logger, "POST /alerts/global", time.time() - start, 200, source="meteoalarm")
    return resp
