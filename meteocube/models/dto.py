"""内部传输数据结构（DTO）"""

from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class WeatherDataDTO(BaseModel):
    """标准化天气数据DTO"""
    temperature: Optional[float] = Field(None, description="温度")
    humidity: Optional[float] = Field(None, description="湿度(%)")
    wind_speed: Optional[float] = Field(None, description="风速")
    wind_direction: Optional[float] = Field(None, description="风向(度)")
    precipitation: Optional[float] = Field(None, description="降水量")
    pressure: Optional[float] = Field(None, description="气压")
    weather_code: Optional[int] = Field(None, description="天气代码")
    weather_desc: Optional[str] = Field(None, description="天气描述")
    uv_index: Optional[float] = Field(None, description="紫外线指数")
    timestamp: Optional[str] = Field(None, description="数据时间戳")


class ForecastDataDTO(BaseModel):
    """预报数据DTO"""
    daily: List[WeatherDataDTO] = Field(default_factory=list, description="日预报数据")
    hourly: Optional[List[WeatherDataDTO]] = Field(None, description="小时预报数据")


class AlertDataDTO(BaseModel):
    """标准化预警数据DTO"""
    alert_id: str = Field(..., description="预警ID")
    severity: str = Field(..., description="严重级别")
    event: str = Field(..., description="事件类型")
    headline: str = Field(..., description="标题")
    description: str = Field(..., description="详细描述")
    effective: str = Field(..., description="生效时间")
    expires: Optional[str] = Field(None, description="过期时间")
    area: Optional[str] = Field(None, description="影响区域")
    source: str = Field(..., description="发布来源")


class HealthStatusDTO(BaseModel):
    """健康状态DTO"""
    source: str = Field(..., description="数据源名称")
    status: str = Field(..., description="状态 up/down/degraded")
    response_time_ms: Optional[float] = Field(None, description="响应时间")
    last_checked: str = Field(..., description="最后检查时间")
    error: Optional[str] = Field(None, description="错误信息")
