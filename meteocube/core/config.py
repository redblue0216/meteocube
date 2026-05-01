"""配置管理模块"""

import os
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class SDKConfig:
    """SDK 配置"""
    timeout: float = 10.0
    retries: int = 3
    openmeteo_url: str = "https://api.open-meteo.com/v1"
    meteoalarm_url: str = "https://api.meteoalarm.org/v1"


@dataclass
class CacheConfig:
    """缓存配置"""
    ttl: int = 300  # 默认5分钟
    max_size: int = 1000
    enabled: bool = True


@dataclass
class DatabaseConfig:
    """数据库配置"""
    path: str = field(default_factory=lambda: os.path.join(os.path.expanduser("~"), ".meteocube", "meteocube.db"))


@dataclass
class LoggingConfig:
    """日志配置"""
    level: str = "INFO"
    format: str = "%(asctime)s [%(request_id)s] %(levelname)s %(name)s - %(message)s"
    json_format: bool = True


@dataclass
class ConcurrencyConfig:
    """并发配置（v2.2.1）"""
    thread_pool_size: int = 128          # ThreadPoolExecutor max_workers
    connection_pool_size: int = 50       # urllib3 pool_connections
    connection_pool_maxsize: int = 100   # urllib3 pool_maxsize


@dataclass
class RateLimitConfig:
    """限流配置（v2.2.1）"""
    enabled: bool = True
    # 各端点限流阈值：(window_seconds, max_requests)
    default: tuple = (60, 300)           # 其他端点：每分钟 300 次
    alerts: tuple = (60, 30)             # 预警端点：每分钟 30 次
    alerts_global: tuple = (3600, 10)    # 全局扫描：每小时 10 次
    export: tuple = (3600, 20)           # 导出端点：每小时 20 次


@dataclass
class ServiceConfig:
    """服务配置"""
    host: str = "0.0.0.0"
    port: int = 8000
    workers: int = 1
    reload: bool = False
    frontend_static_path: Optional[str] = None


class MeteoConfig:
    """全局配置管理（单例）"""
    _instance: Optional["MeteoConfig"] = None

    # 支持的气象类型
    SUPPORTED_WEATHER_TYPES: List[str] = [
        "current", "forecast", "historical", "alerts", "air_quality"
    ]

    def __new__(cls) -> "MeteoConfig":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.sdk = SDKConfig()
            cls._instance.cache = CacheConfig()
            cls._instance.database = DatabaseConfig()
            cls._instance.logging = LoggingConfig()
            cls._instance.service = ServiceConfig()
            cls._instance.concurrency = ConcurrencyConfig()
            cls._instance.rate_limit = RateLimitConfig()
            cls._instance.update_from_env()
        return cls._instance

    def update_from_env(self) -> None:
        """从环境变量更新配置"""
        if timeout := os.getenv("METEO_SDK_TIMEOUT"):
            self.sdk.timeout = float(timeout)
        if ttl := os.getenv("METEO_CACHE_TTL"):
            self.cache.ttl = int(ttl)
        if path := os.getenv("METEO_DB_PATH"):
            self.database.path = path
        if level := os.getenv("METEO_LOG_LEVEL"):
            self.logging.level = level
        if host := os.getenv("METEO_HOST"):
            self.service.host = host
        if port := os.getenv("METEO_PORT"):
            self.service.port = int(port)
        if openmeteo_url := os.getenv("OPENMETEO_BASE_URL"):
            self.sdk.openmeteo_url = openmeteo_url.rstrip("/")
        if tp_size := os.getenv("METEO_THREAD_POOL_SIZE"):
            self.concurrency.thread_pool_size = int(tp_size)
        if pool_size := os.getenv("METEO_CONN_POOL_SIZE"):
            self.concurrency.connection_pool_size = int(pool_size)
        if pool_max := os.getenv("METEO_CONN_POOL_MAXSIZE"):
            self.concurrency.connection_pool_maxsize = int(pool_max)
        # v2.2.1: 限流配置
        if env := os.getenv("METEO_RATE_LIMIT_ENABLED"):
            self.rate_limit.enabled = env.lower() in ("true", "1", "yes")
        if env := os.getenv("METEO_RATE_LIMIT_DEFAULT"):
            parts = env.split(",")
            self.rate_limit.default = (int(parts[0]), int(parts[1]))
        if env := os.getenv("METEO_RATE_LIMIT_ALERTS"):
            parts = env.split(",")
            self.rate_limit.alerts = (int(parts[0]), int(parts[1]))
        if env := os.getenv("METEO_RATE_LIMIT_ALERTS_GLOBAL"):
            parts = env.split(",")
            self.rate_limit.alerts_global = (int(parts[0]), int(parts[1]))
        if env := os.getenv("METEO_RATE_LIMIT_EXPORT"):
            parts = env.split(",")
            self.rate_limit.export = (int(parts[0]), int(parts[1]))
