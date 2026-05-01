"""常量集中管理"""

from enum import Enum


class ErrorCode(str, Enum):
    """错误码枚举"""
    SUCCESS = "SUCCESS"
    PARAM_ERROR = "PARAM_ERROR"
    DATA_SOURCE_ERROR = "DATA_SOURCE_ERROR"
    NOT_FOUND = "NOT_FOUND"
    CACHE_ERROR = "CACHE_ERROR"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"
    EXPORT_ERROR = "EXPORT_ERROR"
    TASK_NOT_FOUND = "TASK_NOT_FOUND"


class WeatherType(str, Enum):
    """气象类型枚举"""
    CURRENT = "current"
    FORECAST = "forecast"
    HISTORICAL = "historical"
    ALERTS = "alerts"
    AIR_QUALITY = "air_quality"
    ADVANCED = "advanced"
    RANGE = "range"


class DataSource(str, Enum):
    """数据源枚举"""
    OPENMETEO = "openmeteo"
    METEOALARM = "meteoalarm"
    CACHE = "cache"


class TimeResolution(str, Enum):
    """时间分辨率"""
    HOURLY = "hourly"
    DAILY = "daily"
    CURRENT = "current"


# 缓存键前缀
CACHE_KEY_PREFIX = "meteocube"
CACHE_KEY_WEATHER = f"{CACHE_KEY_PREFIX}:weather"
CACHE_KEY_ALERTS = f"{CACHE_KEY_PREFIX}:alerts"
CACHE_KEY_HEALTH = f"{CACHE_KEY_PREFIX}:health"

# OpenMeteo 支持的气象变量（按时间分辨率分类）
OPENMETEO_VARIABLES = {
    "hourly": [
        "temperature_2m", "relative_humidity_2m", "dew_point_2m", "apparent_temperature",
        "precipitation", "rain", "showers", "snowfall", "snow_depth",
        "weather_code", "pressure_msl", "surface_pressure",
        "cloud_cover", "cloud_cover_low", "cloud_cover_mid", "cloud_cover_high",
        "wind_speed_10m", "wind_speed_80m", "wind_speed_120m",
        "wind_direction_10m", "wind_direction_80m", "wind_direction_120m",
        "wind_gusts_10m", "shortwave_radiation", "direct_radiation", "diffuse_radiation",
        "direct_normal_irradiance", "global_tilted_irradiance", "sunshine_duration",
        "evapotranspiration", "et0_fao_evapotranspiration", "vapour_pressure_deficit",
        "cape", "lifted_index", "visibility",
        "soil_temperature_0cm", "soil_temperature_6cm", "soil_temperature_18cm", "soil_temperature_54cm",
        "soil_moisture_0_1cm", "soil_moisture_1_3cm", "soil_moisture_3_9cm",
        "soil_moisture_9_27cm", "soil_moisture_27_81cm",
    ],
    "daily": [
        "temperature_2m_max", "temperature_2m_min", "temperature_2m_mean",
        "apparent_temperature_max", "apparent_temperature_min", "apparent_temperature_mean",
        "sunrise", "sunset", "daylight_duration", "sunshine_duration",
        "precipitation_sum", "rain_sum", "showers_sum", "snowfall_sum", "precipitation_hours",
        "weather_code", "wind_speed_10m_max", "wind_gusts_10m_max", "wind_direction_10m_dominant",
        "shortwave_radiation_sum", "et0_fao_evapotranspiration",
    ],
    "current": [
        "temperature_2m", "relative_humidity_2m", "apparent_temperature", "is_day",
        "precipitation", "rain", "showers", "snowfall", "weather_code",
        "cloud_cover", "pressure_msl", "surface_pressure",
        "wind_speed_10m", "wind_direction_10m", "wind_gusts_10m",
    ],
}

# OpenMeteo 支持的数据产品源（weather models）
OPENMETEO_MODELS = [
    # GFS / NOAA
    "gfs_seamless", "gfs_global", "gfs_hrrr", "gfs_graphcast025",
    # ICON / DWD
    "icon_seamless", "icon_global", "icon_eu", "icon_d2",
    # ECMWF
    "ecmwf_ifs04", "ecmwf_ifs025", "ecmwf_aifs025_single",
    # UK Met Office
    "ukmo_global_deterministic_10km", "ukmo_uk_deterministic_2km",
    # Meteo-France
    "arpege_world", "arpege_europe", "arome_france", "arome_france_hd",
    # JMA
    "jma_gsm", "jma_msm",
    # Others
    "metno_nordic_pp",
    "gem_global", "gem_regional", "gem_hrdps_continental",
    "access_global",
    "grapes_global",
    "icon_ch1", "icon_ch2",
    "harmonie_arome_dini_scandinavia", "harmonie_arome_netherlands",
    "arpae_icon_2i",
    # Ensemble
    "gfs025 Ensemble", "gfs05 Ensemble", "icon_eps_global", "icon_eps_eu",
    "ecmwf_ifs025 Ensemble", "ecmwf_aifs025 Ensemble",
]

# 字段名映射
FIELD_MAPPING = {
    "temperature_2m": "temperature",
    "relative_humidity_2m": "humidity",
    "wind_speed_10m": "wind_speed",
    "wind_direction_10m": "wind_direction",
    "precipitation": "precipitation",
    "pressure_msl": "pressure",
    "weather_code": "weather_code",
}

# HTTP 状态码映射
HTTP_STATUS_MAP = {
    ErrorCode.SUCCESS: 200,
    ErrorCode.PARAM_ERROR: 400,
    ErrorCode.NOT_FOUND: 404,
    ErrorCode.TASK_NOT_FOUND: 404,
    ErrorCode.DATA_SOURCE_ERROR: 503,
    ErrorCode.EXPORT_ERROR: 500,
    ErrorCode.CACHE_ERROR: 500,
    ErrorCode.INTERNAL_ERROR: 500,
    ErrorCode.SERVICE_UNAVAILABLE: 503,
}

# 时间格式
DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"
ISO_FORMAT = "%Y-%m-%dT%H:%M:%SZ"

# 导出任务状态
class ExportStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"

# 默认网格步长（度）
DEFAULT_GRID_STEP = 0.25

# 并发查询限制
MAX_CONCURRENT_QUERIES = 10
