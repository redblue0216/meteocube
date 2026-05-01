"""坐标校验等工具函数"""

from typing import Tuple

from ..core.exceptions import ParameterException


def validate_coordinates(latitude: float, longitude: float) -> Tuple[float, float]:
    """校验经纬度是否合法"""
    if not isinstance(latitude, (int, float)) or not isinstance(longitude, (int, float)):
        raise ParameterException("经纬度必须是数值类型", field="coordinates")
    if not (-90 <= latitude <= 90):
        raise ParameterException(f"纬度必须在 [-90, 90] 范围内，当前: {latitude}", field="latitude")
    if not (-180 <= longitude <= 180):
        raise ParameterException(f"经度必须在 [-180, 180] 范围内，当前: {longitude}", field="longitude")
    return float(latitude), float(longitude)


def validate_date_range(start_date: str, end_date: str) -> None:
    """校验日期范围"""
    from datetime import datetime
    try:
        start = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d")
    except ValueError:
        raise ParameterException("日期格式必须为 YYYY-MM-DD", field="date_range")
    if start > end:
        raise ParameterException("开始日期不能晚于结束日期", field="date_range")
