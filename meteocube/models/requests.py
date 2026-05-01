"""请求参数数据结构"""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, model_validator

from .common import BoundingBox, Coordinates


class BaseWeatherRequest(BaseModel):
    """基础气象请求"""
    coordinates: Coordinates
    timezone: Optional[str] = Field("UTC", description="时区")
    units: Optional[str] = Field("metric", description="单位制 metric/imperial")


class ForecastRequest(BaseWeatherRequest):
    """预报请求（统一使用日期范围）"""
    start_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$", description="开始日期 YYYY-MM-DD")
    end_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$", description="结束日期 YYYY-MM-DD")


class HistoricalRequest(BaseModel):
    """历史数据请求（已弃用，使用 ForecastRequest 替代）"""
    coordinates: Coordinates
    start_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$", description="开始日期 YYYY-MM-DD")
    end_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$", description="结束日期 YYYY-MM-DD")
    timezone: Optional[str] = Field("UTC", description="时区")


class AlertRequest(BaseModel):
    """预警请求"""
    country: str = Field(..., min_length=2, max_length=2, description="国家代码(ISO 3166-1 alpha-2)")
    region: Optional[str] = Field(None, description="区域代码")


class BatchWeatherRequest(BaseModel):
    """批量气象请求"""
    requests: List[ForecastRequest] = Field(..., min_length=1, max_length=50, description="批量请求列表")


class BatchAlertRequest(BaseModel):
    """批量预警请求"""
    requests: List[AlertRequest] = Field(..., min_length=1, max_length=50, description="批量预警请求列表")


class AdvancedForecastRequest(BaseModel):
    """高级预报请求（支持变量/模型/多点/日期范围）"""
    coordinates: Optional[Coordinates] = Field(None, description="单点坐标（与 bbox 二选一）")
    bbox: Optional[BoundingBox] = Field(None, description="经纬度范围（与 coordinates 二选一）")
    variables: List[str] = Field(default_factory=lambda: ["temperature_2m", "relative_humidity_2m", "wind_speed_10m"], description="气象变量列表")
    time_resolution: str = Field("hourly", description="时间分辨率: hourly/daily/current")
    models: List[str] = Field(default_factory=lambda: ["gfs_seamless"], description="数据产品源（天气模型）")
    start_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$", description="起报开始日期 YYYY-MM-DD")
    end_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$", description="起报结束日期 YYYY-MM-DD")
    timezone: str = Field("UTC", description="时区")

    @model_validator(mode="after")
    def check_location(self):
        if self.coordinates is None and self.bbox is None:
            raise ValueError("必须提供 coordinates 或 bbox 之一")
        if self.coordinates is not None and self.bbox is not None:
            raise ValueError("coordinates 和 bbox 只能二选一")
        return self


class RangeForecastRequest(BaseModel):
    """范围网格预报请求（已弃用，使用 AdvancedForecastRequest 替代）"""
    bbox: BoundingBox = Field(..., description="经纬度范围")
    variables: List[str] = Field(default_factory=lambda: ["temperature_2m"], description="气象变量列表")
    time_resolution: str = Field("hourly", description="时间分辨率")
    models: List[str] = Field(default_factory=lambda: ["gfs_seamless"], description="数据产品源")
    start_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$", description="起报开始日期 YYYY-MM-DD")
    end_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$", description="起报结束日期 YYYY-MM-DD")
    timezone: str = Field("UTC", description="时区")


class AlertRangeRequest(BaseModel):
    """预警范围请求"""
    countries: List[str] = Field(..., min_length=1, max_length=20, description="国家代码列表")
    start_date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$", description="开始日期")
    end_date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$", description="结束日期")


class AlertsGlobalRequest(BaseModel):
    """全局预警查询请求（查询所有有预警的区域）"""
    start_date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$", description="开始日期")
    end_date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$", description="结束日期")


class ExportTaskRequest(BaseModel):
    """导出任务请求"""
    task_type: str = Field(..., description="任务类型: weather/alerts")
    params: Dict[str, Any] = Field(..., description="导出参数JSON")
    output_dir: Optional[str] = Field(None, description="输出目录（默认 ~/.meteocube/exports）")


class FrontendLogRequest(BaseModel):
    """前端日志上报请求"""
    action: str = Field(..., description="操作名称")
    params: Optional[Dict[str, Any]] = Field(None, description="操作参数")
    duration_ms: Optional[int] = Field(None, description="耗时(ms)")
    status: str = Field("ok", description="状态: ok/error")
    message: Optional[str] = Field(None, description="附加信息")
