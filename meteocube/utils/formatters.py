"""时间格式化等工具函数"""

from datetime import datetime, timezone
from typing import Optional, Union

from ..core.constants import DATETIME_FORMAT, ISO_FORMAT


def format_datetime(dt: Optional[Union[datetime, str]] = None, fmt: str = ISO_FORMAT) -> str:
    """格式化日期时间"""
    if dt is None:
        dt = datetime.now(timezone.utc)
    elif isinstance(dt, str):
        dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
    return dt.strftime(fmt)


def parse_datetime(dt_str: str, fmt: str = ISO_FORMAT) -> datetime:
    """解析日期时间字符串"""
    return datetime.strptime(dt_str, fmt)


def to_iso(dt: Optional[datetime] = None) -> str:
    """转换为 ISO 格式"""
    if dt is None:
        dt = datetime.now(timezone.utc)
    return dt.strftime(ISO_FORMAT)
