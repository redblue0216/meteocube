"""公共基础数据结构"""

from typing import Optional, Dict, Any
from pydantic import BaseModel, Field, field_validator


class Coordinates(BaseModel):
    """经纬度坐标"""
    latitude: float = Field(..., ge=-90, le=90, description="纬度")
    longitude: float = Field(..., ge=-180, le=180, description="经度")


class BoundingBox(BaseModel):
    """经纬度范围（边界框）"""
    lat_min: float = Field(..., ge=-90, le=90, description="最小纬度")
    lat_max: float = Field(..., ge=-90, le=90, description="最大纬度")
    lon_min: float = Field(..., ge=-180, le=180, description="最小经度")
    lon_max: float = Field(..., ge=-180, le=180, description="最大经度")
    step: float = Field(0.25, gt=0, le=5, description="网格步长（度）")

    @field_validator("lat_max")
    @classmethod
    def check_lat(cls, v: float, info) -> float:
        if v < info.data.get("lat_min", -90):
            raise ValueError("lat_max 必须大于等于 lat_min")
        return v

    @field_validator("lon_max")
    @classmethod
    def check_lon(cls, v: float, info) -> float:
        if v < info.data.get("lon_min", -180):
            raise ValueError("lon_max 必须大于等于 lon_min")
        return v


class LocationInfo(BaseModel):
    """位置信息"""
    name: Optional[str] = Field(None, description="地点名称")
    country: Optional[str] = Field(None, description="国家代码")
    timezone: Optional[str] = Field(None, description="时区")
    elevation: Optional[float] = Field(None, description="海拔高度(米)")
    coordinates: Coordinates


class Metadata(BaseModel):
    """元数据"""
    request_id: str = Field(..., description="请求ID")
    timestamp: str = Field(..., description="响应时间戳")
    source: str = Field(..., description="数据来源")
    latency_ms: float = Field(..., description="响应耗时(ms)")
    cached: bool = Field(False, description="是否来自缓存")
    version: str = Field("2.2.1", description="API版本")
