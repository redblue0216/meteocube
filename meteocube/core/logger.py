"""结构化日志模块（v2.2.1 文件轮转版）"""

import json
import logging
import os
import sys
import time
import uuid
from contextvars import ContextVar
from logging.handlers import TimedRotatingFileHandler
from typing import Any, Dict, Optional

from .config import MeteoConfig

request_id_var: ContextVar[str] = ContextVar("request_id", default="")


class JSONFormatter(logging.Formatter):
    """JSON 结构化日志格式化器"""
    def format(self, record: logging.LogRecord) -> str:
        log_obj: Dict[str, Any] = {
            "timestamp": self.formatTime(record),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", "") or request_id_var.get(),
            "source": getattr(record, "source", ""),
            "endpoint": getattr(record, "endpoint", ""),
            "latency_ms": getattr(record, "latency_ms", None),
            "status_code": getattr(record, "status_code", None),
        }
        if record.exc_info:
            log_obj["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_obj, ensure_ascii=False, default=str)


def get_logger(name: str = "meteocube") -> logging.Logger:
    """获取结构化日志记录器（支持文件轮转）"""
    config = MeteoConfig()
    logger = logging.getLogger(name)
    if not logger.handlers:
        # v2.2.1: 控制台输出
        stream_handler = logging.StreamHandler(sys.stdout)
        if config.logging.json_format:
            formatter = JSONFormatter()
        else:
            formatter = logging.Formatter(
                "%(asctime)s [%(request_id)s] %(levelname)s %(name)s - %(message)s"
            )
        stream_handler.setFormatter(formatter)
        logger.addHandler(stream_handler)

        # v2.2.1: 文件输出（按天轮转，保留 30 天）
        log_dir = os.path.join(os.path.expanduser("~"), ".meteocube", "logs")
        os.makedirs(log_dir, exist_ok=True)
        file_handler = TimedRotatingFileHandler(
            os.path.join(log_dir, "meteocube.log"),
            when="midnight",
            interval=1,
            backupCount=30,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

        logger.setLevel(getattr(logging, config.logging.level.upper(), logging.INFO))
    return logger


def set_request_id(request_id: Optional[str] = None) -> str:
    """设置请求ID"""
    rid = request_id or str(uuid.uuid4())
    request_id_var.set(rid)
    return rid


def log_request(
    logger: logging.Logger,
    endpoint: str,
    latency: float,
    status_code: int,
    source: str = "",
    extra: Optional[Dict[str, Any]] = None
) -> None:
    """记录请求日志"""
    extra = extra or {}
    logger.info(
        f"endpoint={endpoint} status={status_code} latency={latency*1000:.2f}ms",
        extra={
            "request_id": request_id_var.get(),
            "endpoint": endpoint,
            "latency_ms": round(latency * 1000, 2),
            "status_code": status_code,
            "source": source,
            **extra
        }
    )
