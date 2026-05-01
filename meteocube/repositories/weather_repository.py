"""天气数据仓储层（v2.0 增强版）"""

import json
import os
import time
import uuid
from typing import Any, Dict, List, Optional

from ..adapters.base import BaseAlertAdapter, BaseWeatherAdapter
from ..core.config import MeteoConfig
from ..core.constants import CACHE_KEY_ALERTS, CACHE_KEY_WEATHER, ExportStatus
from ..core.exceptions import DataSourceException, NotFoundException
from ..core.logger import get_logger, set_request_id
from ..database.sqlite import SQLiteStore
from ..models.common import BoundingBox
from ..models.dto import AlertDataDTO
from ..models.requests import AlertRequest, BaseWeatherRequest, ForecastRequest, HistoricalRequest
from ..services.cache_service import CacheService
from ..utils.formatters import to_iso
from ..utils.hdf5_export import export_alerts_to_h5, export_weather_to_h5

logger = get_logger(__name__)


class WeatherRepository:
    """天气数据仓储（聚合、加工、缓存、统一出参、导出）"""

    def __init__(
        self,
        weather_adapter: BaseWeatherAdapter,
        alert_adapter: BaseAlertAdapter,
        cache_service: Optional[CacheService] = None,
    ) -> None:
        self.weather_adapter = weather_adapter
        self.alert_adapter = alert_adapter
        self.cache = cache_service or CacheService()
        self.store = SQLiteStore()
        self.config = MeteoConfig()
        # v2.2.1: 增强熔断器（半开探测、排除 4xx、成功阈值恢复）
        self._circuit_breaker: Dict[str, Any] = {
            "openmeteo": {
                "failures": 0, "last_failure": 0, "open": False,
                "half_open_calls": 0, "half_open_max": 3, "success_in_half": 0,
                "recovery_timeout": 30, "failure_threshold": 5, "success_threshold": 2,
            },
            "meteoalarm": {
                "failures": 0, "last_failure": 0, "open": False,
                "half_open_calls": 0, "half_open_max": 3, "success_in_half": 0,
                "recovery_timeout": 30, "failure_threshold": 5, "success_threshold": 2,
            },
        }

    def _check_circuit(self, source: str) -> bool:
        cb = self._circuit_breaker.get(source)
        if not cb:
            return True
        if cb["open"]:
            elapsed = time.time() - cb["last_failure"]
            if elapsed > cb["recovery_timeout"]:
                # 进入半开状态
                cb["half_open_calls"] = 0
                cb["success_in_half"] = 0
                logger.info(f"Circuit breaker half-open for {source}")
                return True
            logger.warning(f"Circuit breaker open for {source}")
            return False
        return True

    def _record_failure(self, source: str, status_code: Optional[int] = None) -> None:
        """记录失败，4xx 不计入熔断（客户端错误）"""
        cb = self._circuit_breaker.get(source)
        if not cb:
            return
        # v2.2.1: 4xx 错误不触发熔断
        if status_code and 400 <= status_code < 500:
            return
        cb["failures"] += 1
        cb["last_failure"] = time.time()
        if cb["failures"] >= cb["failure_threshold"]:
            cb["open"] = True
            logger.error(f"Circuit breaker opened for {source} (failures={cb['failures']})")

    def _record_success(self, source: str) -> None:
        cb = self._circuit_breaker.get(source)
        if not cb:
            return
        cb["failures"] = max(0, cb["failures"] - 1)
        # v2.2.1: 半开状态下累计成功次数，达到阈值则完全恢复
        if cb["open"]:
            cb["success_in_half"] += 1
            if cb["success_in_half"] >= cb["success_threshold"]:
                cb["open"] = False
                cb["failures"] = 0
                cb["success_in_half"] = 0
                logger.info(f"Circuit breaker closed for {source} (recovered)")

    # ---- v1.0 兼容方法 ----
    async def get_current(self, req: BaseWeatherRequest) -> Dict[str, Any]:
        params = {"lat": req.coordinates.latitude, "lon": req.coordinates.longitude, "type": "current"}
        cache_prefix = CACHE_KEY_WEATHER
        async def _fetch():
            if not self._check_circuit("openmeteo"):
                raise DataSourceException("OpenMeteo 服务熔断中", source="openmeteo")
            try:
                data = await self.weather_adapter.get_current(
                    req.coordinates.latitude, req.coordinates.longitude, timezone=req.timezone
                )
                self._record_success("openmeteo")
                return {
                    "location": {"latitude": req.coordinates.latitude, "longitude": req.coordinates.longitude},
                    "current": data.get("current", {}),
                    "units": data.get("units", {}),
                    "timestamp": to_iso(),
                }
            except DataSourceException:
                self._record_failure("openmeteo")
                raise
        return await self.cache.get_or_set(cache_prefix, params, _fetch, ttl=self.config.cache.ttl)

    async def get_forecast(self, req: ForecastRequest) -> Dict[str, Any]:
        params = {"lat": req.coordinates.latitude, "lon": req.coordinates.longitude, "start": req.start_date, "end": req.end_date, "type": "forecast"}
        cache_prefix = CACHE_KEY_WEATHER
        async def _fetch():
            if not self._check_circuit("openmeteo"):
                raise DataSourceException("OpenMeteo 服务熔断中", source="openmeteo")
            try:
                data = await self.weather_adapter.get_forecast(
                    req.coordinates.latitude, req.coordinates.longitude,
                    start_date=req.start_date, end_date=req.end_date, timezone=req.timezone
                )
                self._record_success("openmeteo")
                return {
                    "location": {"latitude": req.coordinates.latitude, "longitude": req.coordinates.longitude},
                    "forecast": data,
                    "units": data.get("units", {}),
                    "timestamp": to_iso(),
                }
            except DataSourceException:
                self._record_failure("openmeteo")
                raise
        return await self.cache.get_or_set(cache_prefix, params, _fetch, ttl=self.config.cache.ttl)

    async def get_historical(self, req: HistoricalRequest) -> Dict[str, Any]:
        params = {"lat": req.coordinates.latitude, "lon": req.coordinates.longitude, "start": req.start_date, "end": req.end_date, "type": "historical"}
        cache_prefix = CACHE_KEY_WEATHER
        async def _fetch():
            if not self._check_circuit("openmeteo"):
                raise DataSourceException("OpenMeteo 服务熔断中", source="openmeteo")
            try:
                data = await self.weather_adapter.get_historical(
                    req.coordinates.latitude, req.coordinates.longitude,
                    req.start_date, req.end_date, timezone=req.timezone
                )
                self._record_success("openmeteo")
                return {
                    "location": {"latitude": req.coordinates.latitude, "longitude": req.coordinates.longitude},
                    "historical": data,
                    "timestamp": to_iso(),
                }
            except DataSourceException:
                self._record_failure("openmeteo")
                raise
        return await self.cache.get_or_set(cache_prefix, params, _fetch, ttl=3600)

    async def get_alerts(self, req: AlertRequest) -> Dict[str, Any]:
        params = {"country": req.country.upper(), "region": req.region, "type": "alerts"}
        cache_prefix = CACHE_KEY_ALERTS
        async def _fetch():
            if not self._check_circuit("meteoalarm"):
                raise DataSourceException("MeteoAlarm 服务熔断中", source="meteoalarm")
            try:
                alerts = await self.alert_adapter.get_alerts(req.country, req.region)
                self._record_success("meteoalarm")
                return {
                    "country": req.country.upper(),
                    "region": req.region,
                    "alerts": [a.model_dump() for a in alerts],
                    "count": len(alerts),
                    "timestamp": to_iso(),
                }
            except DataSourceException:
                self._record_failure("meteoalarm")
                raise
        return await self.cache.get_or_set(cache_prefix, params, _fetch, ttl=self.config.cache.ttl)

    # ---- v2.0 高级方法 ----
    async def advanced_forecast(
        self,
        latitude: float,
        longitude: float,
        variables: List[str],
        time_resolution: str,
        models: List[str],
        start_date: str,
        end_date: str,
        timezone: str = "UTC",
    ) -> Dict[str, Any]:
        """高级预报查询"""
        if not self._check_circuit("openmeteo"):
            raise DataSourceException("OpenMeteo 服务熔断中", source="openmeteo")
        try:
            data = await self.weather_adapter.get_advanced_forecast(
                latitude, longitude, variables, time_resolution,
                models, start_date, end_date, timezone
            )
            self._record_success("openmeteo")
            data["timestamp"] = to_iso()
            return data
        except DataSourceException:
            self._record_failure("openmeteo")
            raise

    async def range_forecast(
        self,
        bbox: BoundingBox,
        variables: List[str],
        time_resolution: str,
        models: List[str],
        start_date: str,
        end_date: str,
        timezone: str = "UTC",
    ) -> Dict[str, Any]:
        """范围网格预报查询"""
        if not self._check_circuit("openmeteo"):
            raise DataSourceException("OpenMeteo 服务熔断中", source="openmeteo")
        try:
            data = await self.weather_adapter.get_range_forecast(
                bbox, variables, time_resolution, models, start_date, end_date, timezone
            )
            self._record_success("openmeteo")
            return data
        except DataSourceException:
            self._record_failure("openmeteo")
            raise

    async def historical_forecast(
        self,
        latitude: float,
        longitude: float,
        start_date: str,
        end_date: str,
        variables: List[str],
        time_resolution: str,
        timezone: str = "UTC",
    ) -> Dict[str, Any]:
        """历史预报查询"""
        if not self._check_circuit("openmeteo"):
            raise DataSourceException("OpenMeteo 服务熔断中", source="openmeteo")
        try:
            data = await self.weather_adapter.get_historical_forecast(
                latitude, longitude, start_date, end_date, variables, time_resolution, timezone
            )
            self._record_success("openmeteo")
            return data
        except DataSourceException:
            self._record_failure("openmeteo")
            raise

    async def alerts_range(
        self,
        countries: List[str],
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> Dict[str, Any]:
        """多国批量预警查询"""
        if not self._check_circuit("meteoalarm"):
            raise DataSourceException("MeteoAlarm 服务熔断中", source="meteoalarm")
        try:
            data = await self.alert_adapter.get_alerts_range(countries, start_date, end_date)
            self._record_success("meteoalarm")
            return data
        except DataSourceException:
            self._record_failure("meteoalarm")
            raise

    async def alerts_history(
        self,
        country: str,
        start_date: str,
        end_date: str,
        region: Optional[str] = None,
    ) -> Dict[str, Any]:
        """预警历史查询"""
        if not self._check_circuit("meteoalarm"):
            raise DataSourceException("MeteoAlarm 服务熔断中", source="meteoalarm")
        try:
            data = await self.alert_adapter.get_alerts_history(country, start_date, end_date, region)
            self._record_success("meteoalarm")
            return data
        except DataSourceException:
            self._record_failure("meteoalarm")
            raise

    async def alerts_global(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> Dict[str, Any]:
        """查询给定时间范围内所有有预警的区域"""
        if not self._check_circuit("meteoalarm"):
            raise DataSourceException("MeteoAlarm 服务熔断中", source="meteoalarm")
        try:
            data = await self.alert_adapter.get_alerts_global(start_date, end_date)
            self._record_success("meteoalarm")
            return data
        except DataSourceException:
            self._record_failure("meteoalarm")
            raise

    # ---- 导出任务 ----
    async def create_export_task(self, task_type: str, params: Dict[str, Any]) -> str:
        """创建导出任务，返回 task_id"""
        task_id = str(uuid.uuid4())
        self.store.create_export_task(task_id, task_type, params)
        logger.info(f"Export task created: {task_id}, type={task_type}")
        return task_id

    async def execute_export_task(self, task_id: str) -> None:
        """执行导出任务"""
        task = self.store.get_export_task(task_id)
        if not task:
            raise NotFoundException(f"导出任务不存在: {task_id}")

        params = json.loads(task["params"])
        output_dir = params.get("output_dir") or os.path.join(os.path.expanduser("~"), ".meteocube", "exports")
        os.makedirs(output_dir, exist_ok=True)

        self.store.update_export_task(task_id, ExportStatus.RUNNING)

        try:
            if task["task_type"] == "weather":
                await self._export_weather(task_id, params, output_dir)
            elif task["task_type"] == "alerts":
                await self._export_alerts(task_id, params, output_dir)
            else:
                raise ValueError(f"不支持的任务类型: {task['task_type']}")
        except Exception as e:
            logger.error(f"Export task {task_id} failed: {e}")
            self.store.update_export_task(task_id, ExportStatus.FAILED, error_message=str(e))

    async def _export_weather(self, task_id: str, params: Dict[str, Any], output_dir: str) -> None:
        """执行天气数据导出"""
        bbox_data = params.get("bbox")
        start_date = params.get("start_date", "")
        end_date = params.get("end_date", "")
        if not start_date or not end_date:
            raise ValueError("导出任务必须提供 start_date 和 end_date")
        if bbox_data:
            bbox = BoundingBox(**bbox_data)
            data = await self.range_forecast(
                bbox=bbox,
                variables=params.get("variables", ["temperature_2m"]),
                time_resolution=params.get("time_resolution", "hourly"),
                models=params.get("models", ["gfs_seamless"]),
                start_date=start_date,
                end_date=end_date,
                timezone=params.get("timezone", "UTC"),
            )
        else:
            coords = params.get("coordinates", {})
            lat = coords.get("latitude") if isinstance(coords, dict) else params.get("latitude")
            lon = coords.get("longitude") if isinstance(coords, dict) else params.get("longitude")
            if lat is None or lon is None:
                raise ValueError("缺少坐标参数（coordinates 或 latitude/longitude）")
            data = await self.advanced_forecast(
                latitude=float(lat),
                longitude=float(lon),
                variables=params.get("variables", ["temperature_2m"]),
                time_resolution=params.get("time_resolution", "hourly"),
                models=params.get("models", ["gfs_seamless"]),
                start_date=start_date,
                end_date=end_date,
                timezone=params.get("timezone", "UTC"),
            )

        filepath = os.path.join(output_dir, f"{task_id}.h5")
        metadata = {
            "task_id": task_id,
            "task_type": "weather",
            "params": params,
            "exported_at": to_iso(),
        }
        export_weather_to_h5(data, filepath, metadata)

        record_count = data.get("total_points", 1)
        self.store.update_export_task(task_id, ExportStatus.COMPLETED, h5_path=filepath, record_count=record_count)
        logger.info(f"Weather export completed: {task_id}, path={filepath}")

    async def _export_alerts(self, task_id: str, params: Dict[str, Any], output_dir: str) -> None:
        """执行预警数据导出"""
        data = await self.alerts_range(
            countries=params.get("countries", []),
            start_date=params.get("start_date"),
            end_date=params.get("end_date"),
        )
        alerts = data.get("alerts", [])
        filepath = os.path.join(output_dir, f"{task_id}.h5")
        metadata = {
            "task_id": task_id,
            "task_type": "alerts",
            "params": params,
            "exported_at": to_iso(),
        }
        export_alerts_to_h5(alerts, filepath, metadata)

        record_count = len(alerts)
        self.store.update_export_task(task_id, ExportStatus.COMPLETED, h5_path=filepath, record_count=record_count)
        logger.info(f"Alerts export completed: {task_id}, path={filepath}, count={record_count}")

    async def health_check(self) -> List[Dict[str, Any]]:
        results = []
        for adapter in [self.weather_adapter, self.alert_adapter]:
            try:
                status = await adapter.health_check()
                results.append(status.model_dump())
            except Exception as e:
                results.append({
                    "source": adapter.name,
                    "status": "down",
                    "response_time_ms": None,
                    "last_checked": to_iso(),
                    "error": str(e)
                })
        return results
