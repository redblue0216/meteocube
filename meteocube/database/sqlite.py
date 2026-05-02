"""SQLite 数据存储（v2.2.1 增强版，WAL模式）"""

import json
import os
import sqlite3
import threading
import time
from contextlib import contextmanager
from typing import Any, Dict, List, Optional

from ..core.config import MeteoConfig
from ..core.logger import get_logger

logger = get_logger(__name__)


class SQLiteStore:
    """SQLite 存储（单例）"""
    _instance: Optional["SQLiteStore"] = None
    _lock = threading.Lock()

    def __new__(cls) -> "SQLiteStore":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        if self._initialized:
            return
        config = MeteoConfig()
        self.db_path = config.database.path
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_tables()
        self._initialized = True

    def _init_tables(self) -> None:
        """初始化表结构（含迁移）"""
        with self._connection() as conn:
            # v2.2.1: 启用 WAL 模式，大幅提升读写并发
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")

            conn.execute("""
                CREATE TABLE IF NOT EXISTS weather_cache (
                    key TEXT PRIMARY KEY,
                    data TEXT NOT NULL,
                    created_at INTEGER DEFAULT (unixepoch()),
                    ttl INTEGER DEFAULT 300
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS request_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    request_id TEXT,
                    endpoint TEXT,
                    status_code INTEGER,
                    latency_ms REAL,
                    source TEXT,
                    params TEXT,
                    created_at INTEGER DEFAULT (unixepoch())
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS alerts_cache (
                    key TEXT PRIMARY KEY,
                    data TEXT NOT NULL,
                    created_at INTEGER DEFAULT (unixepoch()),
                    ttl INTEGER DEFAULT 300
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS export_tasks (
                    task_id TEXT PRIMARY KEY,
                    task_type TEXT NOT NULL,
                    params TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    h5_path TEXT,
                    record_count INTEGER DEFAULT 0,
                    error_message TEXT,
                    created_at INTEGER DEFAULT (unixepoch()),
                    completed_at INTEGER
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS frontend_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    action TEXT NOT NULL,
                    params TEXT,
                    duration_ms INTEGER,
                    status TEXT,
                    message TEXT,
                    user_agent TEXT,
                    created_at INTEGER DEFAULT (unixepoch())
                )
            """)
            conn.commit()

        # 检查 request_logs 表是否有 params 列（v1→v2 迁移）
        with self._connection() as conn:
            try:
                conn.execute("SELECT params FROM request_logs LIMIT 1")
            except sqlite3.OperationalError:
                conn.execute("ALTER TABLE request_logs ADD COLUMN params TEXT")
                conn.commit()
                logger.info("Migrated request_logs: added params column")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS alerts_cache (
                    key TEXT PRIMARY KEY,
                    data TEXT NOT NULL,
                    created_at INTEGER DEFAULT (unixepoch()),
                    ttl INTEGER DEFAULT 300
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS export_tasks (
                    task_id TEXT PRIMARY KEY,
                    task_type TEXT NOT NULL,
                    params TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    h5_path TEXT,
                    record_count INTEGER DEFAULT 0,
                    error_message TEXT,
                    created_at INTEGER DEFAULT (unixepoch()),
                    completed_at INTEGER
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS frontend_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    action TEXT NOT NULL,
                    params TEXT,
                    duration_ms INTEGER,
                    status TEXT,
                    message TEXT,
                    user_agent TEXT,
                    created_at INTEGER DEFAULT (unixepoch())
                )
            """)
            conn.commit()

    @contextmanager
    def _connection(self):
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        try:
            conn.row_factory = sqlite3.Row
            yield conn
        finally:
            conn.close()

    # ---- 缓存操作 ----
    def get(self, key: str, table: str = "weather_cache") -> Optional[Dict[str, Any]]:
        with self._connection() as conn:
            row = conn.execute(
                f"SELECT data, created_at, ttl FROM {table} WHERE key = ? AND (unixepoch() - created_at) < ttl",
                (key,)
            ).fetchone()
            if row:
                return json.loads(row["data"])
            return None

    def set(self, key: str, data: Dict[str, Any], ttl: int = 300, table: str = "weather_cache") -> None:
        with self._connection() as conn:
            conn.execute(
                f"INSERT OR REPLACE INTO {table} (key, data, ttl) VALUES (?, ?, ?)",
                (key, json.dumps(data, default=str), ttl)
            )
            conn.commit()

    def delete(self, key: str, table: str = "weather_cache") -> None:
        with self._connection() as conn:
            conn.execute(f"DELETE FROM {table} WHERE key = ?", (key,))
            conn.commit()

    # ---- 后端请求日志 ----
    def log_request(
        self,
        request_id: str,
        endpoint: str,
        status_code: int,
        latency_ms: float,
        source: str = "",
        params: Optional[Dict[str, Any]] = None,
    ) -> None:
        with self._connection() as conn:
            conn.execute(
                "INSERT INTO request_logs (request_id, endpoint, status_code, latency_ms, source, params) VALUES (?, ?, ?, ?, ?, ?)",
                (request_id, endpoint, status_code, latency_ms, source, json.dumps(params or {}, default=str))
            )
            conn.commit()

    def get_logs(self, limit: int = 100, table: str = "request_logs") -> List[Dict[str, Any]]:
        with self._connection() as conn:
            rows = conn.execute(
                f"SELECT * FROM {table} ORDER BY id DESC LIMIT ?",
                (limit,)
            ).fetchall()
            return [dict(row) for row in rows]

    def get_logs_by_endpoint(self, endpoint: str, limit: int = 100) -> List[Dict[str, Any]]:
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT * FROM request_logs WHERE endpoint LIKE ? ORDER BY id DESC LIMIT ?",
                (f"%{endpoint}%", limit)
            ).fetchall()
            return [dict(row) for row in rows]

    # ---- 前端日志 ----
    def log_frontend(
        self,
        action: str,
        params: Optional[Dict[str, Any]] = None,
        duration_ms: Optional[int] = None,
        status: str = "ok",
        message: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        with self._connection() as conn:
            conn.execute(
                "INSERT INTO frontend_logs (action, params, duration_ms, status, message, user_agent) VALUES (?, ?, ?, ?, ?, ?)",
                (action, json.dumps(params or {}, default=str), duration_ms, status, message, user_agent)
            )
            conn.commit()

    def get_frontend_logs(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT * FROM frontend_logs ORDER BY id DESC LIMIT ?",
                (limit,)
            ).fetchall()
            return [dict(row) for row in rows]

    # ---- 导出任务 ----
    def create_export_task(self, task_id: str, task_type: str, params: Dict[str, Any]) -> None:
        with self._connection() as conn:
            conn.execute(
                "INSERT INTO export_tasks (task_id, task_type, params, status) VALUES (?, ?, ?, ?)",
                (task_id, task_type, json.dumps(params, default=str), "pending")
            )
            conn.commit()

    def update_export_task(
        self,
        task_id: str,
        status: str,
        h5_path: Optional[str] = None,
        record_count: int = 0,
        error_message: Optional[str] = None,
    ) -> None:
        with self._connection() as conn:
            completed_at = "unixepoch()" if status in ("completed", "failed") else None
            if completed_at:
                conn.execute(
                    "UPDATE export_tasks SET status = ?, h5_path = ?, record_count = ?, error_message = ?, completed_at = unixepoch() WHERE task_id = ?",
                    (status, h5_path, record_count, error_message, task_id)
                )
            else:
                conn.execute(
                    "UPDATE export_tasks SET status = ?, h5_path = ?, record_count = ?, error_message = ? WHERE task_id = ?",
                    (status, h5_path, record_count, error_message, task_id)
                )
            conn.commit()

    def get_export_task(self, task_id: str) -> Optional[Dict[str, Any]]:
        with self._connection() as conn:
            row = conn.execute(
                "SELECT * FROM export_tasks WHERE task_id = ?",
                (task_id,)
            ).fetchone()
            return dict(row) if row else None

    def get_export_tasks(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT * FROM export_tasks ORDER BY created_at DESC LIMIT ?",
                (limit,)
            ).fetchall()
            return [dict(row) for row in rows]

    def delete_export_task(self, task_id: str) -> None:
        with self._connection() as conn:
            conn.execute("DELETE FROM export_tasks WHERE task_id = ?", (task_id,))
            conn.commit()


