"""导出任务路由（v2.1）"""

import asyncio
import os
import time
from typing import Optional

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse

from ...core.config import MeteoConfig
from ...core.exceptions import NotFoundException, ParameterException
from ...core.logger import get_logger, log_request, set_request_id
from ...database.sqlite import SQLiteStore
from ...models.common import Metadata
from ...models.requests import ExportTaskRequest
from ...models.responses import ApiResponse
from ...services.factory import RepositoryFactory
from ...utils.formatters import to_iso

logger = get_logger(__name__)
router = APIRouter(prefix="/export", tags=["export"])


def get_repo():
    return RepositoryFactory.get_or_create()


def make_metadata(request: Request, start: float, cached: bool = False) -> Metadata:
    return Metadata(
        request_id=set_request_id(),
        timestamp=to_iso(),
        source="internal",
        latency_ms=round((time.time() - start) * 1000, 2),
        cached=cached,
        version="2.2.1"
    )


@router.post("/weather", response_model=ApiResponse[dict])
async def export_weather(
    request: Request,
    body: ExportTaskRequest,
    repo=Depends(get_repo)
) -> ApiResponse[dict]:
    """创建天气数据导出任务"""
    start = time.time()
    if body.task_type != "weather":
        raise ParameterException("任务类型必须是 weather", field="task_type")

    task_id = await repo.create_export_task("weather", body.params)
    # 后台执行导出
    asyncio.create_task(repo.execute_export_task(task_id))

    meta = make_metadata(request, start)
    resp = ApiResponse.success(
        data={"task_id": task_id, "status": "pending", "message": "导出任务已创建，正在后台执行"},
        metadata=meta
    )
    log_request(logger, "POST /export/weather", time.time() - start, 200)
    return resp


@router.post("/alerts", response_model=ApiResponse[dict])
async def export_alerts(
    request: Request,
    body: ExportTaskRequest,
    repo=Depends(get_repo)
) -> ApiResponse[dict]:
    """创建预警数据导出任务"""
    start = time.time()
    if body.task_type != "alerts":
        raise ParameterException("任务类型必须是 alerts", field="task_type")

    task_id = await repo.create_export_task("alerts", body.params)
    asyncio.create_task(repo.execute_export_task(task_id))

    meta = make_metadata(request, start)
    resp = ApiResponse.success(
        data={"task_id": task_id, "status": "pending", "message": "导出任务已创建，正在后台执行"},
        metadata=meta
    )
    log_request(logger, "POST /export/alerts", time.time() - start, 200)
    return resp


@router.get("/tasks", response_model=ApiResponse[list])
async def list_tasks(
    request: Request,
    limit: int = 50
) -> ApiResponse[list]:
    """查询导出任务列表"""
    start = time.time()
    store = SQLiteStore()
    tasks = await asyncio.to_thread(store.get_export_tasks, limit=limit)
    meta = make_metadata(request, start)
    return ApiResponse.success(data=tasks, metadata=meta)


@router.get("/download/{task_id}")
async def download_task(
    request: Request,
    task_id: str
) -> FileResponse:
    """下载导出任务的 H5 文件"""
    store = SQLiteStore()
    task = await asyncio.to_thread(store.get_export_task, task_id)
    if not task:
        raise NotFoundException(f"任务不存在: {task_id}")
    if task["status"] != "completed":
        raise ParameterException(f"任务尚未完成，当前状态: {task['status']}", field="task_id")
    if not task["h5_path"] or not os.path.exists(task["h5_path"]):
        raise NotFoundException(f"文件不存在: {task['h5_path']}")

    return FileResponse(
        path=task["h5_path"],
        filename=f"{task_id}.h5",
        media_type="application/octet-stream"
    )
