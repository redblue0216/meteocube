"""MeteoAlarm 适配器（v2.2.1 修复版）"""

import asyncio
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import feedparser
import requests
import yaml

from ..core.config import MeteoConfig
from ..core.exceptions import DataSourceException
from ..core.logger import get_logger
from ..models.dto import AlertDataDTO, HealthStatusDTO
from ..utils.formatters import to_iso
from .base import BaseAlertAdapter

logger = get_logger(__name__)

ISO_TO_METEO_NAME = {
    "AL": "albania", "AT": "austria", "BA": "bosnia_and_herzegovina",
    "BE": "belgium", "BG": "bulgaria", "CY": "cyprus",
    "CZ": "czech_republic", "DE": "germany", "DK": "denmark",
    "EE": "estonia", "ES": "spain", "FI": "finland",
    "FR": "france", "GB": "united_kingdom", "GR": "greece",
    "HR": "croatia", "HU": "hungary", "IE": "ireland",
    "IS": "iceland", "IT": "italy", "LT": "lithuania",
    "LU": "luxembourg", "LV": "latvia", "ME": "montenegro",
    "MK": "north_macedonia", "MT": "malta", "NL": "netherlands",
    "NO": "norway", "PL": "poland", "PT": "portugal",
    "RO": "romania", "RS": "serbia", "SE": "sweden",
    "SI": "slovenia", "SK": "slovakia", "CH": "switzerland",
    "UA": "ukraine", "IL": "israel", "MD": "moldova",
}

METEO_NAME_TO_ISO = {v: k for k, v in ISO_TO_METEO_NAME.items()}


def _load_country_urls() -> Dict[str, str]:
    try:
        import importlib.resources as resources
        with resources.files("meteoalarm.assets").joinpath("MeteoAlarm_urls.yaml").open("r") as f:
            return yaml.safe_load(f)
    except Exception as e:
        logger.warning(f"Failed to load MeteoAlarm URLs: {e}")
        return {}


COUNTRY_URLS = _load_country_urls()


class MeteoAlarmAdapter(BaseAlertAdapter):
    """MeteoAlarm 预警适配器"""

    name = "meteoalarm"

    def __init__(self) -> None:
        self.config = MeteoConfig().sdk

    def _resolve_country_name(self, country: str) -> str:
        country = country.strip().upper() if len(country) == 2 else country.strip().lower()
        if len(country) == 2 and country in ISO_TO_METEO_NAME:
            return ISO_TO_METEO_NAME[country]
        if country.lower() in COUNTRY_URLS:
            return country.lower()
        for name in COUNTRY_URLS:
            if name.lower() == country.lower():
                return name
        raise ValueError(f"不支持的国家代码: {country}")

    def _severity_from_cap(self, severity: str) -> str:
        s = (severity or "").lower()
        if s in ("extreme", "severe"):
            return "red"
        if s == "moderate":
            return "orange"
        if s == "minor":
            return "yellow"
        return "unknown"

    def _event_from_cap(self, event: str) -> str:
        return (event or "weather").lower()

    def _parse_entry(self, entry: Any, country_iso: str) -> AlertDataDTO:
        title = entry.get("title", "")
        severity = self._severity_from_cap(entry.get("cap_severity", ""))
        event = self._event_from_cap(entry.get("cap_event", ""))
        area = entry.get("cap_areadesc", "")
        effective = entry.get("published", entry.get("updated", to_iso()))
        expires = entry.get("cap_expires", None)
        return AlertDataDTO(
            alert_id=entry.get("id", entry.get("guid", f"{country_iso}-{time.time()}")),
            severity=severity,
            event=event,
            headline=title,
            description=title,
            effective=effective,
            expires=expires,
            area=f"{country_iso} - {area}" if area else country_iso,
            source=self.name,
        )

    def _filter_by_date(self, alerts: List[AlertDataDTO], start_date: Optional[str], end_date: Optional[str]) -> List[AlertDataDTO]:
        if not start_date and not end_date:
            return alerts
        filtered = []
        for alert in alerts:
            try:
                alert_time = datetime.strptime(alert.effective[:10], "%Y-%m-%d").date()
                if start_date:
                    start = datetime.strptime(start_date, "%Y-%m-%d").date()
                    if alert_time < start:
                        continue
                if end_date:
                    end = datetime.strptime(end_date, "%Y-%m-%d").date()
                    if alert_time > end:
                        continue
                filtered.append(alert)
            except Exception:
                filtered.append(alert)
        return filtered

    def _fetch_sync(self, url: str) -> str:
        """同步获取 feed（在线程池中执行）"""
        resp = requests.get(url, timeout=30)
        if resp.status_code == 404:
            return ""
        resp.raise_for_status()
        return resp.text

    async def get_alerts(self, country: str, region: Optional[str] = None, **kwargs: Any) -> List[AlertDataDTO]:
        """获取单个国家预警"""
        country_name = self._resolve_country_name(country)
        url = COUNTRY_URLS.get(country_name)
        if not url:
            logger.warning(f"MeteoAlarm URL not found for: {country_name}")
            return []

        country_iso = METEO_NAME_TO_ISO.get(country_name, country_name.upper()[:2])

        try:
            start = time.time()
            text = await asyncio.to_thread(self._fetch_sync, url)
            if not text:
                logger.warning(f"MeteoAlarm country not found: {country_name}")
                return []
            feed = feedparser.parse(text)
            alerts = [self._parse_entry(entry, country_iso) for entry in feed.entries]
            latency = time.time() - start
            logger.info(f"MeteoAlarm alerts fetched country={country_iso} count={len(alerts)} latency={latency:.3f}s")
            return alerts
        except Exception as e:
            logger.error(f"MeteoAlarm get_alerts failed: {e}")
            raise DataSourceException(f"MeteoAlarm 预警查询失败: {e}", source=self.name)

    async def get_alerts_range(
        self,
        countries: List[str],
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        max_concurrent: int = 5,
    ) -> Dict[str, Any]:
        """多国批量预警查询"""
        semaphore = asyncio.Semaphore(max_concurrent)

        async def _fetch_one(c: str) -> List[AlertDataDTO]:
            async with semaphore:
                return await self.get_alerts(c)

        tasks = [_fetch_one(c) for c in countries]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        all_alerts: List[AlertDataDTO] = []
        country_stats: Dict[str, Any] = {}
        for country, result in zip(countries, results):
            if isinstance(result, Exception):
                country_stats[country.upper()] = {"success": False, "count": 0, "error": str(result)}
            else:
                filtered = self._filter_by_date(result, start_date, end_date)
                country_stats[country.upper()] = {"success": True, "count": len(filtered)}
                all_alerts.extend(filtered)

        return {
            "countries": [c.upper() for c in countries],
            "start_date": start_date,
            "end_date": end_date,
            "alerts": [a.model_dump() for a in all_alerts],
            "total_count": len(all_alerts),
            "stats": country_stats,
            "timestamp": to_iso(),
        }

    async def get_alerts_history(
        self,
        country: str,
        start_date: str,
        end_date: str,
        region: Optional[str] = None,
    ) -> Dict[str, Any]:
        """按时间范围查询预警历史"""
        alerts = await self.get_alerts(country, region)
        filtered = self._filter_by_date(alerts, start_date, end_date)
        return {
            "country": country.upper(),
            "region": region,
            "start_date": start_date,
            "end_date": end_date,
            "alerts": [a.model_dump() for a in filtered],
            "count": len(filtered),
            "timestamp": to_iso(),
        }

    async def get_alerts_global(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        max_concurrent: int = 10,
    ) -> Dict[str, Any]:
        """查询给定时间范围内所有有预警的区域"""
        semaphore = asyncio.Semaphore(max_concurrent)

        async def _fetch_one(name: str, iso: str) -> tuple[str, List[AlertDataDTO]]:
            async with semaphore:
                try:
                    alerts = await self.get_alerts(name)
                    filtered = self._filter_by_date(alerts, start_date, end_date)
                    return iso, filtered
                except Exception:
                    return iso, []

        tasks = [_fetch_one(name, iso) for iso, name in ISO_TO_METEO_NAME.items() if name in COUNTRY_URLS]
        results = await asyncio.gather(*tasks)

        active_countries: List[str] = []
        all_alerts: List[AlertDataDTO] = []
        country_details: Dict[str, Any] = {}

        for iso, alerts in results:
            if alerts:
                active_countries.append(iso)
                all_alerts.extend(alerts)
                severities: Dict[str, int] = {}
                for a in alerts:
                    severities[a.severity] = severities.get(a.severity, 0) + 1
                country_details[iso] = {
                    "count": len(alerts),
                    "severities": severities,
                }

        return {
            "start_date": start_date,
            "end_date": end_date,
            "total_countries_checked": len(tasks),
            "active_countries": active_countries,
            "active_count": len(active_countries),
            "alerts": [a.model_dump() for a in all_alerts],
            "total_alerts": len(all_alerts),
            "country_details": country_details,
            "timestamp": to_iso(),
        }

    async def health_check(self) -> HealthStatusDTO:
        """健康检查"""
        start = time.time()
        try:
            url = COUNTRY_URLS.get("germany", "https://feeds.meteoalarm.org/feeds/meteoalarm-legacy-atom-germany")
            resp = await asyncio.to_thread(requests.get, url, timeout=10)
            ok = resp.status_code in (200, 404)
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
