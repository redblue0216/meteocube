"""适配器基类"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from ..models.dto import WeatherDataDTO, AlertDataDTO, HealthStatusDTO


class BaseWeatherAdapter(ABC):
    """天气数据适配器基类"""

    name: str = "base"

    @abstractmethod
    async def get_current(self, latitude: float, longitude: float, **kwargs: Any) -> WeatherDataDTO:
        """获取当前天气"""
        pass

    @abstractmethod
    async def get_forecast(self, latitude: float, longitude: float, days: int = 7, **kwargs: Any) -> Dict[str, Any]:
        """获取预报"""
        pass

    @abstractmethod
    async def get_historical(self, latitude: float, longitude: float, start_date: str, end_date: str, **kwargs: Any) -> Dict[str, Any]:
        """获取历史数据"""
        pass

    @abstractmethod
    async def health_check(self) -> HealthStatusDTO:
        """健康检查"""
        pass


class BaseAlertAdapter(ABC):
    """预警数据适配器基类"""

    name: str = "base"

    @abstractmethod
    async def get_alerts(self, country: str, region: Optional[str] = None, **kwargs: Any) -> List[AlertDataDTO]:
        """获取预警信息"""
        pass

    @abstractmethod
    async def health_check(self) -> HealthStatusDTO:
        """健康检查"""
        pass
