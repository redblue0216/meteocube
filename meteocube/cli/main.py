"""CLI 命令行工具 meteocubectl（v2.0 简化版）"""

import asyncio
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import click
import requests

PID_FILE = os.path.join(os.path.expanduser("~"), ".meteocube", "meteocube.pid")
CONFIG_FILE = os.path.join(os.path.expanduser("~"), ".meteocube", "config.json")


def _ensure_dir():
    os.makedirs(os.path.dirname(PID_FILE), exist_ok=True)


def _write_pid(pid: int):
    _ensure_dir()
    with open(PID_FILE, "w") as f:
        f.write(str(pid))


def _read_pid() -> int:
    if not os.path.exists(PID_FILE):
        return 0
    with open(PID_FILE) as f:
        return int(f.read().strip())


def _remove_pid():
    if os.path.exists(PID_FILE):
        os.remove(PID_FILE)


def _base_url() -> str:
    cfg = {}
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE) as f:
            cfg = json.load(f)
    host = cfg.get("host", "127.0.0.1")
    port = cfg.get("port", 8000)
    return f"http://{host}:{port}"


@click.group()
@click.version_option(version="2.2.1", prog_name="meteocubectl")
def cli():
    """MeteoCube CLI 控制工具 v2.1"""
    pass


@cli.command()
@click.option("--host", default="127.0.0.1", help="绑定地址")
@click.option("--port", default=8000, help="绑定端口")
@click.option("--reload", is_flag=True, help="开发模式自动重载")
@click.option("--workers", default=1, help="工作进程数")
def start(host: str, port: int, reload: bool, workers: int):
    """启动 MeteoCube 服务"""
    pid = _read_pid()
    if pid and _is_running(pid):
        click.echo(f"服务已在运行中 (PID: {pid})")
        return

    _ensure_dir()
    with open(CONFIG_FILE, "w") as f:
        json.dump({"host": host, "port": port}, f)

    click.echo(f"启动 MeteoCube 服务 {host}:{port} ...")
    env = os.environ.copy()
    env["METEO_HOST"] = host
    env["METEO_PORT"] = str(port)

    cmd = [
        sys.executable, "-m", "uvicorn",
        "meteocube.web.main:create_app",
        "--host", host,
        "--port", str(port),
        "--factory"
    ]
    if reload:
        cmd.append("--reload")
    if workers > 1 and not reload:
        cmd.extend(["--workers", str(workers)])

    if sys.platform == "win32":
        proc = subprocess.Popen(cmd, env=env, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    else:
        proc = subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

    time.sleep(2)
    if proc.poll() is None:
        _write_pid(proc.pid)
        click.echo(f"服务启动成功 (PID: {proc.pid})")
    else:
        click.echo("服务启动失败")


@cli.command()
def stop():
    """停止 MeteoCube 服务"""
    pid = _read_pid()
    if not pid:
        click.echo("服务未运行")
        return
    try:
        if sys.platform == "win32":
            os.kill(pid, signal.CTRL_BREAK_EVENT)
        else:
            os.kill(pid, signal.SIGTERM)
        click.echo(f"服务已停止 (PID: {pid})")
    except ProcessLookupError:
        click.echo("进程已不存在")
    finally:
        _remove_pid()


@cli.command()
def status():
    """查看服务状态"""
    pid = _read_pid()
    if pid and _is_running(pid):
        click.echo(f"服务运行中 (PID: {pid})")
        try:
            r = requests.get(f"{_base_url()}/health", timeout=5)
            data = r.json()
            click.echo(f"健康状态: {data.get('data', {}).get('status', 'unknown')}")
        except Exception as e:
            click.echo(f"健康检查失败: {e}")
    else:
        click.echo("服务未运行")


@cli.command()
@click.option("--lat", required=True, type=float, help="纬度")
@click.option("--lon", required=True, type=float, help="经度")
def query(lat: float, lon: float):
    """查询当前天气"""
    base = _base_url()
    try:
        r = requests.get(f"{base}/weather/current", params={"latitude": lat, "longitude": lon}, timeout=10)
        r.raise_for_status()
        click.echo(json.dumps(r.json(), ensure_ascii=False, indent=2))
    except requests.RequestException as e:
        click.echo(f"查询失败: {e}")


@cli.command()
@click.option("--country", required=True, help="国家代码(如 DE, FR)")
def alerts(country: str):
    """查询气象预警"""
    base = _base_url()
    try:
        r = requests.get(f"{base}/alerts", params={"country": country.upper()}, timeout=10)
        r.raise_for_status()
        click.echo(json.dumps(r.json(), ensure_ascii=False, indent=2))
    except requests.RequestException as e:
        click.echo(f"查询失败: {e}")


@cli.command()
def health():
    """健康检查"""
    base = _base_url()
    try:
        r = requests.get(f"{base}/health", timeout=10)
        r.raise_for_status()
        click.echo(json.dumps(r.json(), ensure_ascii=False, indent=2))
    except requests.RequestException as e:
        click.echo(f"检查失败: {e}")


@cli.command()
@click.option("--host", default="127.0.0.1", help="绑定地址")
@click.option("--port", default=8000, help="绑定端口")
def webui(host: str, port: int):
    """启动 Web UI（同时启动后端服务）"""
    ctx = click.get_current_context()
    ctx.invoke(start, host=host, port=port, reload=False, workers=1)
    time.sleep(3)
    click.echo(f"WebUI 地址: http://{host}:{port}/")


# ---- 导出命令 ----

@cli.command()
@click.option("--var", multiple=True, default=["temperature_2m"], help="气象变量（可多选）")
@click.option("--model", default="gfs_seamless", help="数据产品源")
@click.option("--lat-min", type=float, help="最小纬度")
@click.option("--lat-max", type=float, help="最大纬度")
@click.option("--lon-min", type=float, help="最小经度")
@click.option("--lon-max", type=float, help="最大经度")
@click.option("--step", default=0.25, type=float, help="网格步长（度）")
@click.option("--start-date", required=True, help="起报开始日期 YYYY-MM-DD")
@click.option("--end-date", required=True, help="起报结束日期 YYYY-MM-DD")
@click.option("--resolution", default="hourly", type=click.Choice(["hourly", "daily", "current"]), help="时间分辨率")
@click.option("--timezone", default="UTC", help="时区")
@click.option("--output-dir", help="输出目录（默认 ~/.meteocube/exports）")
@click.option("--lat", type=float, help="单点纬度（与范围二选一）")
@click.option("--lon", type=float, help="单点经度（与范围二选一）")
def export_weather(var, model, lat_min, lat_max, lon_min, lon_max, step,
                   start_date, end_date, resolution, timezone, output_dir, lat, lon):
    """批量导出天气数据到 H5（统一使用日期范围）"""
    base = _base_url()
    params = {
        "variables": list(var),
        "models": [model],
        "start_date": start_date,
        "end_date": end_date,
        "time_resolution": resolution,
        "timezone": timezone,
    }

    if lat is not None and lon is not None:
        params["coordinates"] = {"latitude": lat, "longitude": lon}
    elif all(v is not None for v in [lat_min, lat_max, lon_min, lon_max]):
        params["bbox"] = {
            "lat_min": lat_min,
            "lat_max": lat_max,
            "lon_min": lon_min,
            "lon_max": lon_max,
            "step": step,
        }
    else:
        click.echo("错误: 必须提供 --lat/--lon（单点）或 --lat-min/--lat-max/--lon-min/--lon-max（范围）")
        return

    if output_dir:
        params["output_dir"] = output_dir

    try:
        r = requests.post(f"{base}/export/weather", json={"task_type": "weather", "params": params}, timeout=10)
        r.raise_for_status()
        data = r.json()
        task_id = data["data"]["task_id"]
        click.echo(f"导出任务已创建: {task_id}")
        click.echo("正在后台执行，使用 `meteocubectl tasks` 查看进度")
    except requests.RequestException as e:
        click.echo(f"创建导出任务失败: {e}")


@cli.command()
@click.option("--country", multiple=True, required=True, help="国家代码（可多选）")
@click.option("--start-date", help="开始日期 YYYY-MM-DD")
@click.option("--end-date", help="结束日期 YYYY-MM-DD")
@click.option("--output-dir", help="输出目录")
def export_alerts(country, start_date, end_date, output_dir):
    """批量导出预警数据到 H5"""
    base = _base_url()
    params = {
        "countries": [c.upper() for c in country],
    }
    if start_date:
        params["start_date"] = start_date
    if end_date:
        params["end_date"] = end_date
    if output_dir:
        params["output_dir"] = output_dir

    try:
        r = requests.post(f"{base}/export/alerts", json={"task_type": "alerts", "params": params}, timeout=10)
        r.raise_for_status()
        data = r.json()
        task_id = data["data"]["task_id"]
        click.echo(f"导出任务已创建: {task_id}")
    except requests.RequestException as e:
        click.echo(f"创建导出任务失败: {e}")


@cli.command()
@click.option("--limit", default=20, help="显示数量")
def tasks(limit: int):
    """查看导出任务列表"""
    base = _base_url()
    try:
        r = requests.get(f"{base}/export/tasks", params={"limit": limit}, timeout=10)
        r.raise_for_status()
        data = r.json()
        tasks_list = data.get("data", [])
        if not tasks_list:
            click.echo("暂无导出任务")
            return
        click.echo(f"{'Task ID':<36} {'Type':<10} {'Status':<12} {'Records':<8} {'Path'}")
        click.echo("-" * 100)
        for t in tasks_list:
            click.echo(f"{t['task_id']:<36} {t['task_type']:<10} {t['status']:<12} {t.get('record_count', 0):<8} {t.get('h5_path', '-')}")
    except requests.RequestException as e:
        click.echo(f"查询失败: {e}")


@cli.command()
@click.option("--task-id", required=True, help="任务ID")
@click.option("--output", help="保存路径（默认当前目录）")
def download(task_id: str, output: str):
    """下载导出任务的 H5 文件"""
    base = _base_url()
    url = f"{base}/export/download/{task_id}"
    output_path = output or f"{task_id}.h5"
    try:
        r = requests.get(url, timeout=60, stream=True)
        r.raise_for_status()
        with open(output_path, "wb") as f:
            for chunk in r.iter_content(chunk_size=8192):
                f.write(chunk)
        click.echo(f"下载完成: {output_path}")
    except requests.RequestException as e:
        click.echo(f"下载失败: {e}")


@cli.command()
@click.option("--older-than", default=7, help="删除多少天前的导出文件（默认7天）")
@click.option("--max-total-size", default=10, help="总大小限制 GB（超过则删除最旧的，默认10GB）")
@click.option("--dry-run", is_flag=True, help="仅显示要删除的文件，不实际删除")
def clean_exports(older_than: int, max_total_size: int, dry_run: bool):
    """清理磁盘上的导出文件和日志（独立 CLI 命令，服务 stop 后仍可执行）"""
    exports_dir = os.path.join(os.path.expanduser("~"), ".meteocube", "exports")
    logs_dir = os.path.join(os.path.expanduser("~"), ".meteocube", "logs")
    now = time.time()
    removed = []

    # 1. 清理旧导出文件
    if os.path.isdir(exports_dir):
        for fname in os.listdir(exports_dir):
            fpath = os.path.join(exports_dir, fname)
            if os.path.isfile(fpath):
                mtime = os.path.getmtime(fpath)
                age_days = (now - mtime) / 86400
                if age_days > older_than:
                    removed.append((fpath, age_days, os.path.getsize(fpath)))

    # 2. 按总大小限制清理（从最旧的开始）
    all_files = []
    if os.path.isdir(exports_dir):
        for fname in os.listdir(exports_dir):
            fpath = os.path.join(exports_dir, fname)
            if os.path.isfile(fpath):
                all_files.append((os.path.getmtime(fpath), fpath, os.path.getsize(fpath)))
    all_files.sort()
    total_gb = sum(sz for _, _, sz in all_files) / (1024 ** 3)
    if total_gb > max_total_size:
        need_free = total_gb - max_total_size
        freed = 0
        for mtime, fpath, sz in all_files:
            if freed >= need_free:
                break
            age_days = (now - mtime) / 86400
            removed.append((fpath, age_days, sz))
            freed += sz / (1024 ** 3)

    # 去重
    seen = set()
    unique_removed = []
    for item in removed:
        if item[0] not in seen:
            seen.add(item[0])
            unique_removed.append(item)

    if not unique_removed:
        click.echo("没有需要清理的导出文件")
    else:
        action = "[DRY-RUN] 将要删除" if dry_run else "已删除"
        total_bytes = sum(sz for _, _, sz in unique_removed)
        click.echo(f"{action} {len(unique_removed)} 个导出文件，释放 {total_bytes / (1024**2):.2f} MB:")
        for fpath, age_days, sz in unique_removed:
            click.echo(f"  {fpath} ({age_days:.1f}天, {sz/1024/1024:.2f}MB)")
            if not dry_run:
                try:
                    os.remove(fpath)
                except OSError as e:
                    click.echo(f"    删除失败: {e}")

    # 3. 清理旧日志文件（保留 30 天外的 .log.* 轮转文件）
    if os.path.isdir(logs_dir):
        log_removed = 0
        for fname in os.listdir(logs_dir):
            if fname.startswith("meteocube.log.") and not fname.endswith(".log"):
                fpath = os.path.join(logs_dir, fname)
                mtime = os.path.getmtime(fpath)
                age_days = (now - mtime) / 86400
                if age_days > 30:
                    log_removed += 1
                    if not dry_run:
                        try:
                            os.remove(fpath)
                        except OSError:
                            pass
        if log_removed:
            click.echo(f"{'[DRY-RUN] 将要删除' if dry_run else '已删除'} {log_removed} 个旧日志轮转文件")


def _is_running(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except (OSError, ProcessLookupError):
        return False


def main():
    cli()


if __name__ == "__main__":
    main()
