"""缓存服务（v2.2.1 内存+SQLite 双层缓存）"""

import asyncio
import hashlib
import json
from typing import Any, Dict, Optional

try:
    from cachetools import TTLCache
except ImportError:
    TTLCache = None  # type: ignore

from ..core.config import MeteoConfig
from ..core.constants import CACHE_KEY_PREFIX
from ..core.logger import get_logger
from ..database.sqlite import SQLiteStore

logger = get_logger(__name__)


class CacheService:
    """缓存服务层（内存 + SQLite 双层）"""

    def __init__(self) -> None:
        self.config = MeteoConfig().cache
        self.store = SQLiteStore()
        # v2.2.1: 内存缓存层（TTL 60s，避免高频 SQLite 查询）
        if TTLCache is not None:
            self._memory = TTLCache(maxsize=1000, ttl=60)
        else:
            self._memory = {}
            logger.warning("cachetools not installed, memory cache disabled")

    def _make_key(self, prefix: str, params: Dict[str, Any]) -> str:
        """生成缓存键"""
        serialized = json.dumps(params, sort_keys=True, default=str)
        hash_val = hashlib.md5(serialized.encode()).hexdigest()[:12]
        return f"{prefix}:{hash_val}"

    async def get(self, prefix: str, params: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """获取缓存（先内存，后 SQLite）"""
        if not self.config.enabled:
            return None
        key = self._make_key(prefix, params)

        # v2.2.1: 先查内存
        if TTLCache is not None and key in self._memory:
            logger.debug(f"Memory cache hit: {key}")
            return self._memory[key]
        if TTLCache is None and key in self._memory:
            # 简单 dict 无 TTL，需要手动检查（此处简化）
            pass

        # 再查 SQLite
        data = self.store.get(key)
        if data:
            logger.debug(f"SQLite cache hit: {key}")
            # 回填内存
            if TTLCache is not None:
                self._memory[key] = data
        return data

    async def set(
        self,
        prefix: str,
        params: Dict[str, Any],
        data: Dict[str, Any],
        ttl: Optional[int] = None
    ) -> None:
        """设置缓存（内存 + SQLite 双写）"""
        if not self.config.enabled:
            return
        key = self._make_key(prefix, params)
        ttl = ttl or self.config.ttl
        table = "alerts_cache" if prefix == CACHE_KEY_PREFIX + ":alerts" else "weather_cache"

        # v2.2.1: 写入内存
        if TTLCache is not None:
            self._memory[key] = data

        # 写入 SQLite
        self.store.set(key, data, ttl, table=table)
        logger.debug(f"Cache set: {key} ttl={ttl}s")

    async def delete(self, prefix: str, params: Dict[str, Any]) -> None:
        """删除缓存"""
        key = self._make_key(prefix, params)
        if TTLCache is not None and key in self._memory:
            del self._memory[key]
        table = "alerts_cache" if prefix == CACHE_KEY_PREFIX + ":alerts" else "weather_cache"
        self.store.delete(key, table=table)

    async def get_or_set(
        self,
        prefix: str,
        params: Dict[str, Any],
        fetch_func,
        ttl: Optional[int] = None
    ) -> Dict[str, Any]:
        """缓存模式：先查缓存，未命中则执行 fetch_func 并写入缓存"""
        cached = await self.get(prefix, params)
        if cached is not None:
            cached["_cached"] = True
            return cached
        data = await fetch_func()
        await self.set(prefix, params, data, ttl)
        data["_cached"] = False
        return data
