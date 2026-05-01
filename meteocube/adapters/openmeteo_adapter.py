"""Open-Meteo 适配器（v2.2.1 增强版）"""

import asyncio
import time
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import aiohttp
import numpy as np
import openmeteo_requests
import requests_cache
from requests.adapters import HTTPAdapter
from retry_requests import retry

from ..core.config import MeteoConfig
from ..core.constants import OPENMETEO_MODELS, OPENMETEO_VARIABLES, TimeResolution
from ..core.exceptions import DataSourceException, ParameterException
from ..core.logger import get_logger
from ..models.common import BoundingBox
from ..models.dto import HealthStatusDTO
from ..utils.converters import map_fields, weather_code_to_desc
from ..utils.formatters import to_iso
from .base import BaseWeatherAdapter

logger = get_logger(__name__)


class OpenMeteoAdapter(BaseWeatherAdapter):
    """Open-Meteo SDK 适配器（单例客户端）"""

    name = "openmeteo"
    _client: Optional[openmeteo_requests.Client] = None

    MODEL_PATHS = {
        "ecmwf_ifs04": "/ecmwf",
        "ecmwf_ifs025": "/ecmwf",
        "ecmwf_aifs025_single": "/ecmwf",
        "gfs_seamless": "/forecast",
        "gfs_global": "/gfs",
        "gfs_hrrr": "/gfs",
        "icon_seamless": "/dwd-icon",
        "icon_global": "/dwd-icon",
        "icon_eu": "/dwd-icon",
        "icon_d2": "/dwd-icon",
        "ukmo_global_deterministic_10km": "/ukmo",
        "ukmo_uk_deterministic_2km": "/ukmo",
        "arpege_world": "/meteofrance",
        "arpege_europe": "/meteofrance",
        "arome_france": "/meteofrance",
        "gem_global": "/gem",
        "gem_regional": "/gem",
        "access_global": "/bom",
        "grapes_global": "/cma",
    }

    def __init__(self) -> None:
        self.config = MeteoConfig().sdk
        self._ensure_client()

    def _ensure_client(self) -> None:
        if OpenMeteoAdapter._client is None:
            cache_session = requests_cache.CachedSession(
                ".cache/openmeteo",
                expire_after=3600,
                backend="sqlite"
            )
            retry_session = retry(cache_session, retries=self.config.retries, backoff_factor=0.2)
            OpenMeteoAdapter._client = openmeteo_requests.Client(session=retry_session)
            logger.info("OpenMeteo client initialized")

    @property
    def client(self) -> openmeteo_requests.Client:
        if OpenMeteoAdapter._client is None:
            self._ensure_client()
        return OpenMeteoAdapter._client  # type: ignore[return-value]

    def _resolve_endpoint(self, models: List[str]) -> str:
        base = self.config.openmeteo_url.rstrip("/")
        if not models:
            return f"{base}/forecast"
        primary = models[0]
        path = self.MODEL_PATHS.get(primary, "/forecast")
        return f"{base}{path}"

    def _build_params(
        self,
        latitude: float,
        longitude: float,
        variables: List[str],
        time_resolution: str,
        models: List[str],
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        timezone: str = "UTC",
    ) -> Dict[str, Any]:
        params: Dict[str, Any] = {
            "latitude": latitude,
            "longitude": longitude,
            "timezone": timezone,
        }
        if time_resolution != TimeResolution.CURRENT and start_date and end_date:
            params["start_date"] = start_date
            params["end_date"] = end_date

        if time_resolution == TimeResolution.HOURLY:
            params["hourly"] = variables
        elif time_resolution == TimeResolution.DAILY:
            params["daily"] = variables
        elif time_resolution == TimeResolution.CURRENT:
            params["current"] = variables
        else:
            params["hourly"] = variables

        if models and models[0] != "gfs_seamless":
            params["models"] = ",".join(models)

        return params

    def _validate_variables(self, variables: List[str], time_resolution: str) -> List[str]:
        valid = OPENMETEO_VARIABLES.get(time_resolution, OPENMETEO_VARIABLES["hourly"])
        invalid = [v for v in variables if v not in valid]
        if invalid:
            raise ParameterException(f"不支持的变量: {invalid}，时间分辨率: {time_resolution}", field="variables")
        return variables

    def _validate_models(self, models: List[str]) -> List[str]:
        invalid = [m for m in models if m not in OPENMETEO_MODELS]
        if invalid:
            raise ParameterException(f"不支持的模型: {invalid}", field="models")
        return models

    async def get_current(self, latitude: float, longitude: float, timezone: str = "UTC"):
        return await self.get_advanced_forecast(
            latitude=latitude,
            longitude=longitude,
            variables=["temperature_2m", "relative_humidity_2m", "wind_speed_10m",
                       "wind_direction_10m", "precipitation", "pressure_msl", "weather_code"],
            time_resolution="current",
            start_date="",
            end_date="",
            timezone=timezone,
        )

    async def get_forecast(self, latitude: float, longitude: float, start_date: str, end_date: str, timezone: str = "UTC"):
        return await self.get_advanced_forecast(
            latitude=latitude,
            longitude=longitude,
            variables=["temperature_2m_max", "temperature_2m_min", "precipitation_sum",
                      "weather_code", "wind_speed_10m_max"],
            time_resolution="daily",
            start_date=start_date,
            end_date=end_date,
            timezone=timezone,
        )

    async def get_historical(self, latitude: float, longitude: float, start_date: str, end_date: str, timezone: str = "UTC"):
        return await self.get_advanced_forecast(
            latitude=latitude,
            longitude=longitude,
            variables=["temperature_2m_max", "temperature_2m_min", "precipitation_sum", "weather_code"],
            time_resolution="daily",
            start_date=start_date,
            end_date=end_date,
            timezone=timezone,
        )

    async def get_advanced_forecast(
        self,
        latitude: float,
        longitude: float,
        variables: List[str],
        time_resolution: str = "hourly",
        models: Optional[List[str]] = None,
        start_date: str = "",
        end_date: str = "",
        timezone: str = "UTC",
    ) -> Dict[str, Any]:
        models = models or ["gfs_seamless"]
        self._validate_variables(variables, time_resolution)
        self._validate_models(models)

        if time_resolution != TimeResolution.CURRENT and (not start_date or not end_date):
            raise ParameterException("hourly/daily 模式必须提供 start_date 和 end_date", field="date_range")

        use_historical = False
        if time_resolution != TimeResolution.CURRENT and start_date and end_date:
            try:
                sd = date.fromisoformat(start_date)
                if (date.today() - sd).days > 90:
                    use_historical = True
            except ValueError:
                pass

        if use_historical:
            base = self.config.openmeteo_url.rstrip("/")
            if base == "https://api.open-meteo.com/v1":
                url = "https://historical-forecast-api.open-meteo.com/v1/forecast"
            else:
                url = f"{base}/forecast"
            params: Dict[str, Any] = {
                "latitude": latitude,
                "longitude": longitude,
                "start_date": start_date,
                "end_date": end_date,
                "timezone": timezone,
            }
            if time_resolution == TimeResolution.HOURLY:
                params["hourly"] = variables
            elif time_resolution == TimeResolution.DAILY:
                params["daily"] = variables
            else:
                params["hourly"] = variables
        else:
            url = self._resolve_endpoint(models)
            params = self._build_params(
                latitude, longitude, variables, time_resolution,
                models, start_date, end_date, timezone
            )

        try:
            start = time.time()
            responses = await asyncio.to_thread(self.client.weather_api, url, params=params)
            response = responses[0]
            result = self._parse_response(response, time_resolution, variables)
            result["latitude"] = latitude
            result["longitude"] = longitude
            result["models"] = models
            result["timestamp"] = to_iso()
            latency = time.time() - start
            api_type = "historical" if use_historical else "forecast"
            logger.info(
                f"OpenMeteo {api_type} forecast lat={latitude} lon={longitude} "
                f"vars={len(variables)} models={models} latency={latency:.3f}s"
            )
            return result
        except Exception as e:
            logger.error(f"OpenMeteo advanced forecast failed: {e}")
            raise DataSourceException(f"OpenMeteo 高级查询失败: {e}", source=self.name)

    async def get_historical_forecast(
        self,
        latitude: float,
        longitude: float,
        start_date: str,
        end_date: str,
        variables: List[str],
        time_resolution: str = "hourly",
        timezone: str = "UTC",
    ) -> Dict[str, Any]:
        self._validate_variables(variables, time_resolution)
        url = "https://historical-forecast-api.open-meteo.com/v1/forecast"
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "start_date": start_date,
            "end_date": end_date,
            "timezone": timezone,
        }
        if time_resolution == TimeResolution.HOURLY:
            params["hourly"] = variables
        elif time_resolution == TimeResolution.DAILY:
            params["daily"] = variables
        else:
            params["hourly"] = variables

        try:
            start = time.time()
            responses = await asyncio.to_thread(self.client.weather_api, url, params=params)
            response = responses[0]
            result = self._parse_response(response, time_resolution, variables)
            result["latitude"] = latitude
            result["longitude"] = longitude
            result["timestamp"] = to_iso()
            latency = time.time() - start
            logger.info(f"OpenMeteo historical forecast lat={latitude} lon={longitude} latency={latency:.3f}s")
            return result
        except Exception as e:
            logger.error(f"OpenMeteo historical forecast failed: {e}")
            raise DataSourceException(f"OpenMeteo 历史预报查询失败: {e}", source=self.name)

    async def get_range_forecast(
        self,
        bbox: BoundingBox,
        variables: List[str],
        time_resolution: str = "hourly",
        models: Optional[List[str]] = None,
        start_date: str = "",
        end_date: str = "",
        timezone: str = "UTC",
        max_concurrent: int = 10,
    ) -> Dict[str, Any]:
        models = models or ["gfs_seamless"]
        self._validate_variables(variables, time_resolution)
        self._validate_models(models)

        if not start_date or not end_date:
            raise ParameterException("范围查询必须提供 start_date 和 end_date", field="date_range")

        grid_points = self._generate_grid(bbox)
        total = len(grid_points)
        logger.info(f"Range forecast grid: {total} points, bbox={bbox.model_dump()}")

        if total > 100:
            raise ParameterException(f"网格点数过多({total})，最大支持100个点。请增大步长。", field="bbox")

        semaphore = asyncio.Semaphore(max_concurrent)

        async def _fetch_one(lat: float, lon: float) -> Dict[str, Any]:
            async with semaphore:
                return await self.get_advanced_forecast(
                    lat, lon, variables, time_resolution, models,
                    start_date, end_date, timezone
                )

        tasks = [_fetch_one(lat, lon) for lat, lon in grid_points]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        grid_data = self._aggregate_grid_results(
            grid_points, results, variables, time_resolution
        )
        grid_data["bbox"] = bbox.model_dump()
        grid_data["models"] = models
        grid_data["total_points"] = total
        grid_data["success_points"] = sum(1 for r in results if not isinstance(r, Exception))
        grid_data["timestamp"] = to_iso()
        return grid_data

    def _generate_grid(self, bbox: BoundingBox) -> List[Tuple[float, float]]:
        lats = np.arange(bbox.lat_min, bbox.lat_max + bbox.step / 2, bbox.step)
        lons = np.arange(bbox.lon_min, bbox.lon_max + bbox.step / 2, bbox.step)
        points = []
        for lat in lats:
            for lon in lons:
                points.append((round(float(lat), 4), round(float(lon), 4)))
        return points

    def _aggregate_grid_results(
        self,
        grid_points: List[Tuple[float, float]],
        results: List[Any],
        variables: List[str],
        time_resolution: str,
    ) -> Dict[str, Any]:
        lats = sorted(list(set(p[0] for p in grid_points)))
        lons = sorted(list(set(p[1] for p in grid_points)))
        lat_idx = {lat: i for i, lat in enumerate(lats)}
        lon_idx = {lon: i for i, lon in enumerate(lons)}

        grid_shape = (len(lats), len(lons))

        time_axis: List[str] = []
        for r in results:
            if isinstance(r, dict) and time_resolution in r:
                time_data = r[time_resolution]
                if "time" in time_data:
                    time_axis = time_data["time"]
                    break

        aggregated: Dict[str, Any] = {
            "latitudes": lats,
            "longitudes": lons,
            "time": time_axis,
            "time_resolution": time_resolution,
        }

        for var in variables:
            data_cube = np.full((len(lats), len(lons), len(time_axis)), np.nan, dtype=np.float32)
            for (lat, lon), result in zip(grid_points, results):
                if isinstance(result, dict) and time_resolution in result:
                    time_data = result[time_resolution]
                    if var in time_data:
                        values = time_data[var]
                        if isinstance(values, list):
                            li = lat_idx[lat]
                            lj = lon_idx[lon]
                            for ti, val in enumerate(values):
                                if ti < len(time_axis):
                                    data_cube[li, lj, ti] = val
            aggregated[var] = data_cube.tolist()

        return {time_resolution: aggregated}

    # v2.2.1: 常用变量单位映射
    UNITS = {
        "temperature_2m": "°C", "temperature_2m_max": "°C", "temperature_2m_min": "°C",
        "relative_humidity_2m": "%", "dew_point_2m": "°C",
        "apparent_temperature": "°C", "apparent_temperature_max": "°C", "apparent_temperature_min": "°C",
        "precipitation": "mm", "precipitation_sum": "mm", "rain": "mm", "snowfall": "cm",
        "weather_code": "wmo code", "cloud_cover": "%", "cloud_cover_low": "%", "cloud_cover_mid": "%", "cloud_cover_high": "%",
        "wind_speed_10m": "km/h", "wind_speed_10m_max": "km/h", "wind_direction_10m": "°",
        "wind_gusts_10m": "km/h", "pressure_msl": "hPa", "surface_pressure": "hPa",
        "soil_temperature_0_to_7cm": "°C", "soil_moisture_0_to_7cm": "m³/m³",
        "uv_index": "", "uv_index_clear_sky": "", "is_day": "", "sunshine_duration": "s",
        "shortwave_radiation": "W/m²", "direct_radiation": "W/m²", "diffuse_radiation": "W/m²",
        "et0_fao_evapotranspiration": "mm", "vapour_pressure_deficit": "kPa",
    }

    def _parse_response(self, response, time_resolution: str, variables: List[str]) -> Dict[str, Any]:
        result: Dict[str, Any] = {"units": {}}  # v2.2.1: 返回单位信息
        for var in variables:
            if var in self.UNITS:
                result["units"][var] = self.UNITS[var]
        if time_resolution == TimeResolution.CURRENT and hasattr(response, "Current"):
            current = response.Current()
            data = {}
            for i, var in enumerate(variables):
                try:
                    data[var] = current.Variables(i).Value()
                except Exception:
                    data[var] = None
            result["current"] = data
        elif time_resolution == TimeResolution.DAILY and hasattr(response, "Daily"):
            daily = response.Daily()
            data = {}
            if hasattr(daily, "Time") and hasattr(daily, "Interval"):
                start_time = daily.Time()
                interval = daily.Interval()
                sample_values = daily.Variables(0).ValuesAsNumpy()
                n_steps = len(sample_values)
                data["time"] = [datetime.fromtimestamp(start_time + i * interval, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") for i in range(n_steps)]
            for i, var in enumerate(variables):
                try:
                    values = daily.Variables(i).ValuesAsNumpy()
                    data[var] = [float(v) for v in values]
                except Exception:
                    data[var] = []
            result["daily"] = data
        elif time_resolution == TimeResolution.HOURLY and hasattr(response, "Hourly"):
            hourly = response.Hourly()
            data = {}
            if hasattr(hourly, "Time") and hasattr(hourly, "Interval"):
                start_time = hourly.Time()
                interval = hourly.Interval()
                sample_values = hourly.Variables(0).ValuesAsNumpy()
                n_steps = len(sample_values)
                data["time"] = [datetime.fromtimestamp(start_time + i * interval, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") for i in range(n_steps)]
            for i, var in enumerate(variables):
                try:
                    values = hourly.Variables(i).ValuesAsNumpy()
                    data[var] = [float(v) for v in values]
                except Exception:
                    data[var] = []
            result["hourly"] = data
        else:
            result["raw"] = True
        return result

    async def health_check(self) -> HealthStatusDTO:
        start = time.time()
        base = self.config.openmeteo_url.rstrip("/")
        try:
            timeout = aiohttp.ClientTimeout(total=5)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(f"{base}/forecast?latitude=0&longitude=0&current=temperature_2m") as resp:
                    ok = resp.status == 200
        except Exception:
            ok = False
        latency = (time.time() - start) * 1000
        return HealthStatusDTO(
            source=self.name,
            status="up" if ok else "down",
            response_time_ms=round(latency, 2),
            last_checked=to_iso(),
            error=None if ok else "Connection failed"
        )
