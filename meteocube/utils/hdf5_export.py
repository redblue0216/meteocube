"""HDF5 导出工具"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import h5py
import numpy as np

from ..core.logger import get_logger

logger = get_logger(__name__)


def _default_output_dir() -> str:
    return os.path.join(os.path.expanduser("~"), ".meteocube", "exports")


def export_weather_to_h5(
    data: Dict[str, Any],
    filepath: str,
    metadata: Dict[str, Any],
) -> str:
    """将天气数据（单点/多点/网格）导出为 HDF5"""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)

    with h5py.File(filepath, "w") as f:
        # 写入元数据属性
        meta_group = f.create_group("metadata")
        for key, value in metadata.items():
            if isinstance(value, (list, dict)):
                meta_group.attrs[key] = json.dumps(value, ensure_ascii=False, default=str)
            else:
                meta_group.attrs[key] = value

        # 写入数据
        data_group = f.create_group("data")
        _write_dict_to_h5(data_group, data)

    logger.info(f"Weather data exported to H5: {filepath}")
    return filepath


def export_alerts_to_h5(
    alerts: List[Dict[str, Any]],
    filepath: str,
    metadata: Dict[str, Any],
) -> str:
    """将预警列表导出为 HDF5"""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)

    with h5py.File(filepath, "w") as f:
        meta_group = f.create_group("metadata")
        for key, value in metadata.items():
            if isinstance(value, (list, dict)):
                meta_group.attrs[key] = json.dumps(value, ensure_ascii=False, default=str)
            else:
                meta_group.attrs[key] = value

        # 将预警列表转为结构化数组
        if alerts:
            dt = np.dtype([
                ("alert_id", "S64"),
                ("severity", "S16"),
                ("event", "S32"),
                ("headline", "S256"),
                ("description", "S512"),
                ("effective", "S32"),
                ("expires", "S32"),
                ("area", "S128"),
                ("source", "S32"),
            ])
            arr = np.array([
                (
                    a.get("alert_id", "").encode("utf-8"),
                    a.get("severity", "").encode("utf-8"),
                    a.get("event", "").encode("utf-8"),
                    a.get("headline", "").encode("utf-8"),
                    a.get("description", "").encode("utf-8"),
                    a.get("effective", "").encode("utf-8"),
                    (a.get("expires") or "").encode("utf-8"),
                    (a.get("area") or "").encode("utf-8"),
                    a.get("source", "").encode("utf-8"),
                )
                for a in alerts
            ], dtype=dt)
            f.create_dataset("alerts", data=arr)
        else:
            f.create_dataset("alerts", shape=(0,), dtype=np.dtype([("alert_id", "S64")]))

    logger.info(f"Alerts exported to H5: {filepath}, count={len(alerts)}")
    return filepath


def _write_dict_to_h5(group: h5py.Group, data: Dict[str, Any]) -> None:
    """递归将字典写入 HDF5 Group"""
    for key, value in data.items():
        if isinstance(value, dict):
            sub_group = group.create_group(key)
            _write_dict_to_h5(sub_group, value)
        elif isinstance(value, list):
            if not value:
                group.create_dataset(key, shape=(0,), dtype=np.float32)
                continue
            first = value[0]
            if isinstance(first, dict):
                # 列表套字典，转为 JSON 字符串数组
                strs = [json.dumps(v, ensure_ascii=False, default=str).encode("utf-8") for v in value]
                max_len = max(len(s) for s in strs) if strs else 1
                dt = np.dtype(f"S{max_len}")
                arr = np.array(strs, dtype=dt)
                group.create_dataset(key, data=arr)
            elif isinstance(first, str):
                # 字符串数组（如时间戳）
                strs = [v.encode("utf-8") for v in value]
                max_len = max(len(s) for s in strs) if strs else 1
                dt = np.dtype(f"S{max_len}")
                arr = np.array(strs, dtype=dt)
                group.create_dataset(key, data=arr)
            elif isinstance(first, list):
                # 二维/三维数组
                arr = np.array(value, dtype=np.float32)
                group.create_dataset(key, data=arr, compression="gzip")
            else:
                # 一维数值数组
                arr = np.array(value, dtype=np.float32)
                group.create_dataset(key, data=arr, compression="gzip")
        elif isinstance(value, (int, float)):
            group.attrs[key] = value
        elif isinstance(value, str):
            group.attrs[key] = value
        elif isinstance(value, np.ndarray):
            group.create_dataset(key, data=value, compression="gzip")
        else:
            group.attrs[key] = str(value)
