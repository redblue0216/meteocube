"""工厂模式：动态创建不同类型的气象数据服务实例"""

from typing import Any, Dict, Type

from ..adapters.base import BaseAlertAdapter, BaseWeatherAdapter
from ..adapters.meteoalarm_adapter import MeteoAlarmAdapter
from ..adapters.openmeteo_adapter import OpenMeteoAdapter
from ..core.exceptions import ParameterException
from ..core.logger import get_logger
from .cache_service import CacheService

logger = get_logger(__name__)


class AdapterFactory:
    """适配器工厂"""

    _weather_adapters: Dict[str, Type[BaseWeatherAdapter]] = {
        "openmeteo": OpenMeteoAdapter,
    }
    _alert_adapters: Dict[str, Type[BaseAlertAdapter]] = {
        "meteoalarm": MeteoAlarmAdapter,
    }

    @classmethod
    def register_weather(cls, name: str, adapter_cls: Type[BaseWeatherAdapter]) -> None:
        """注册天气适配器"""
        cls._weather_adapters[name] = adapter_cls
        logger.info(f"Registered weather adapter: {name}")

    @classmethod
    def register_alert(cls, name: str, adapter_cls: Type[BaseAlertAdapter]) -> None:
        """注册预警适配器"""
        cls._alert_adapters[name] = adapter_cls
        logger.info(f"Registered alert adapter: {name}")

    @classmethod
    def create_weather(cls, name: str = "openmeteo") -> BaseWeatherAdapter:
        """创建天气适配器实例"""
        if name not in cls._weather_adapters:
            raise ParameterException(f"不支持的天气数据源: {name}", field="source")
        return cls._weather_adapters[name]()

    @classmethod
    def create_alert(cls, name: str = "meteoalarm") -> BaseAlertAdapter:
        """创建预警适配器实例"""
        if name not in cls._alert_adapters:
            raise ParameterException(f"不支持的预警数据源: {name}", field="source")
        return cls._alert_adapters[name]()


class RepositoryFactory:
    """仓储工厂"""

    _instances: Dict[str, Any] = {}  # type: ignore[type-arg]

    @classmethod
    def get_or_create(cls, weather_source: str = "openmeteo", alert_source: str = "meteoalarm"):
        """获取或创建仓储实例"""
        from ..repositories.weather_repository import WeatherRepository
        key = f"{weather_source}:{alert_source}"
        if key not in cls._instances:
            weather_adapter = AdapterFactory.create_weather(weather_source)
            alert_adapter = AdapterFactory.create_alert(alert_source)
            cache_service = CacheService()
            cls._instances[key] = WeatherRepository(
                weather_adapter=weather_adapter,
                alert_adapter=alert_adapter,
                cache_service=cache_service
            )
            logger.info(f"Created repository: {key}")
        return cls._instances[key]

    @classmethod
    def clear(cls) -> None:
        """清除实例缓存"""
        cls._instances.clear()
