"""单位转换、字段映射等工具函数"""

from typing import Any, Dict, Optional

from ..core.constants import FIELD_MAPPING


def map_fields(data: Dict[str, Any], mapping: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """字段名映射转换"""
    mapping = mapping or FIELD_MAPPING
    result: Dict[str, Any] = {}
    for key, value in data.items():
        new_key = mapping.get(key, key)
        result[new_key] = value
    return result


def celsius_to_fahrenheit(c: float) -> float:
    """摄氏度转华氏度"""
    return round(c * 9 / 5 + 32, 2)


def ms_to_kmh(ms: float) -> float:
    """米/秒 转 千米/小时"""
    return round(ms * 3.6, 2)


def hpa_to_mmhg(hpa: float) -> float:
    """百帕 转 毫米汞柱"""
    return round(hpa * 0.75006, 2)


def weather_code_to_desc(code: int) -> str:
    """天气代码转描述"""
    codes = {
        0: "晴",
        1: "主要晴朗", 2: "部分多云", 3: "阴天",
        45: "雾", 48: "雾凇",
        51: "毛毛雨", 53: "中度毛毛雨", 55: "强毛毛雨",
        56: "冻毛毛雨", 57: "强冻毛毛雨",
        61: "小雨", 63: "中雨", 65: "大雨",
        66: "冻雨", 67: "强冻雨",
        71: "小雪", 73: "中雪", 75: "大雪",
        77: "雪粒",
        80: "小阵雨", 81: "中阵雨", 82: "强阵雨",
        85: "小阵雪", 86: "强阵雪",
        95: "雷雨", 96: "雷雨伴冰雹", 99: "强雷雨伴冰雹",
    }
    return codes.get(code, "未知")
