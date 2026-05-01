"""接口响应数据结构（统一标准）"""

from typing import Generic, TypeVar, Optional, List, Dict, Any
from pydantic import BaseModel, Field

from .common import Metadata
from .dto import WeatherDataDTO, ForecastDataDTO, AlertDataDTO, HealthStatusDTO

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    """全局统一响应格式"""
    code: str = Field(..., description="状态码")
    message: str = Field(..., description="描述信息")
    data: Optional[T] = Field(None, description="业务数据")
    metadata: Metadata = Field(..., description="元数据")

    @classmethod
    def success(
        cls,
        data: T,
        metadata: Metadata,
        message: str = "success"
    ) -> "ApiResponse[T]":
        return cls(code="SUCCESS", message=message, data=data, metadata=metadata)

    @classmethod
    def error(
        cls,
        code: str,
        message: str,
        metadata: Metadata,
        data: Optional[T] = None
    ) -> "ApiResponse[T]":
        return cls(code=code, message=message, data=data, metadata=metadata)


class CurrentWeatherResponse(BaseModel):
    """当前天气响应数据"""
    location: Dict[str, Any]
    current: WeatherDataDTO
    units: Optional[Dict[str, str]] = Field(default_factory=dict)


class ForecastWeatherResponse(BaseModel):
    """预报天气响应数据"""
    location: Dict[str, Any]
    forecast: ForecastDataDTO
    units: Optional[Dict[str, str]] = Field(default_factory=dict)


class AlertsResponse(BaseModel):
    """预警响应数据"""
    country: str
    region: Optional[str]
    alerts: List[AlertDataDTO]


class BatchResponse(BaseModel):
    """批量响应数据"""
    results: List[Dict[str, Any]]
    total: int
    success_count: int
    failed_count: int


class HealthResponse(BaseModel):
    """健康检查响应数据"""
    status: str = Field(..., description="服务整体状态")
    services: List[HealthStatusDTO]
    uptime_seconds: float
    version: str
