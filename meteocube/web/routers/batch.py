"""批量请求路由（v2.1 并发优化版）"""

import asyncio
import time
from typing import Any

from fastapi import APIRouter, Depends, Request

from ...core.exceptions import MeteoCubeException, ParameterException
from ...core.logger import get_logger, log_request, set_request_id
from ...models.common import Metadata
from ...models.requests import BatchAlertRequest, BatchWeatherRequest
from ...models.responses import ApiResponse, BatchResponse
from ...services.factory import RepositoryFactory
from ...utils.formatters import to_iso

logger = get_logger(__name__)
router = APIRouter(prefix="/batch", tags=["batch"])


def get_repo():
    return RepositoryFactory.get_or_create()


@router.post("/weather", response_model=ApiResponse[BatchResponse])
async def batch_weather(
    request: Request,
    body: BatchWeatherRequest,
    repo=Depends(get_repo)
) -> ApiResponse[BatchResponse]:
    """批量查询天气"""
    start = time.time()
    # v2.2.1: 批量天气查询改为并发执行
    async def _fetch_one(i: int, req):
        try:
            data = await repo.get_forecast(req)
            data.pop("_cached", False)
            return {"index": i, "success": True, "data": data}
        except Exception as e:
            return {"index": i, "success": False, "error": str(e)}

    tasks = [_fetch_one(i, req) for i, req in enumerate(body.requests)]
    results = await asyncio.gather(*tasks)
    success_count = sum(1 for r in results if r["success"])
    failed_count = len(results) - success_count

    batch_result = BatchResponse(
        results=results,
        total=len(body.requests),
        success_count=success_count,
        failed_count=failed_count
    )
    meta = Metadata(
        request_id=set_request_id(),
        timestamp=to_iso(),
        source="mixed",
        latency_ms=round((time.time() - start) * 1000, 2),
        cached=False,
        version="2.2.1"
    )
    resp = ApiResponse.success(data=batch_result, metadata=meta)
    log_request(logger, "POST /batch/weather", time.time() - start, 200)
    return resp


@router.post("/alerts", response_model=ApiResponse[BatchResponse])
async def batch_alerts(
    request: Request,
    body: BatchAlertRequest,
    repo=Depends(get_repo)
) -> ApiResponse[BatchResponse]:
    """批量查询预警"""
    start = time.time()
    # v2.2.1: 批量预警查询改为并发执行
    async def _fetch_one(i: int, req):
        try:
            data = await repo.get_alerts(req)
            data.pop("_cached", False)
            return {"index": i, "success": True, "data": data}
        except Exception as e:
            return {"index": i, "success": False, "error": str(e)}

    tasks = [_fetch_one(i, req) for i, req in enumerate(body.requests)]
    results = await asyncio.gather(*tasks)
    success_count = sum(1 for r in results if r["success"])
    failed_count = len(results) - success_count

    batch_result = BatchResponse(
        results=results,
        total=len(body.requests),
        success_count=success_count,
        failed_count=failed_count
    )
    meta = Metadata(
        request_id=set_request_id(),
        timestamp=to_iso(),
        source="meteoalarm",
        latency_ms=round((time.time() - start) * 1000, 2),
        cached=False,
        version="2.2.1"
    )
    resp = ApiResponse.success(data=batch_result, metadata=meta)
    log_request(logger, "POST /batch/alerts", time.time() - start, 200)
    return resp
