"""异常处理体系"""

from typing import Optional, Any, Dict


class MeteoCubeException(Exception):
    """基础异常类"""
    def __init__(
        self,
        message: str = "服务异常",
        code: str = "INTERNAL_ERROR",
        status_code: int = 500,
        details: Optional[Dict[str, Any]] = None
    ):
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}
        super().__init__(self.message)


class DataSourceException(MeteoCubeException):
    """数据源异常（熔断场景）"""
    def __init__(
        self,
        message: str = "数据源服务异常",
        source: str = "unknown",
        details: Optional[Dict[str, Any]] = None
    ):
        super().__init__(
            message=message,
            code="DATA_SOURCE_ERROR",
            status_code=503,
            details={"source": source, **(details or {})}
        )


class ParameterException(MeteoCubeException):
    """参数异常"""
    def __init__(
        self,
        message: str = "请求参数错误",
        field: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ):
        super().__init__(
            message=message,
            code="PARAM_ERROR",
            status_code=400,
            details={"field": field, **(details or {})}
        )


class NotFoundException(MeteoCubeException):
    """资源不存在异常"""
    def __init__(self, message: str = "资源不存在"):
        super().__init__(
            message=message,
            code="NOT_FOUND",
            status_code=404
        )


class CacheException(MeteoCubeException):
    """缓存异常"""
    def __init__(self, message: str = "缓存操作失败"):
        super().__init__(
            message=message,
            code="CACHE_ERROR",
            status_code=500
        )
