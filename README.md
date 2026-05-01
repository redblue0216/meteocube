# MeteoCube v2.2.1

基于 Open-Meteo 和 MeteoAlarm 的气象数据服务。支持实时天气查询、预报（含历史自动路由）、气象预警、批量查询、数据导出、日志持久化、IP 限流、熔断保护。

**版本**：v2.2.1 | **Python**：3.10+ | **Node.js**：18+

---

## 目录

- [一、项目简介](#一项目简介)
- [二、目录结构](#二目录结构)
- [三、快速开始](#三快速开始)
- [四、CLI 完整指南](#四cli-完整指南)
- [五、API 完整指南](#五api-完整指南)
- [六、构建与打包](#六构建与打包)
- [七、安全配置](#七安全配置)
- [八、缓存与熔断](#八缓存与熔断)
- [九、性能参考](#九性能参考)
- [十、故障排查](#十故障排查)

---

## 一、项目简介

| 特性 | 说明 |
|------|------|
| 实时天气 | `GET /weather/current`，返回温度/湿度/风速/UV等 |
| 预报 | `POST /forecast`，≤90天forecast API，>90天自动路由historical |
| 范围网格 | `POST /forecast` + `bbox`，支持矩形区域网格查询 |
| 预警 | `GET /alerts`，支持国家/区域过滤，MeteoAlarm 数据源 |
| 批量 | `POST /batch/weather` / `/batch/alerts`，最多50个请求并行 |
| 导出 | `POST /export/weather` / `/export/alerts`，后台异步HDF5导出 |
| 限流 | IP级限流，可配置阈值，5个环境变量控制 |
| 熔断 | 半开探测、排除4xx、30秒恢复 |
| 缓存 | 内存TTLCache(5min) + SQLite WAL(1h)，二级缓存 |
| 日志 | TimedRotatingFileHandler，按天轮转，保留30天 |
| CLI | `meteocubectl`，支持start/stop/query/alerts/export/tasks/clean-exports |
| Web UI | TypeScript + Tailwind CSS + Vite，构建产物内嵌Python包 |

---

## 二、目录结构

```
meteocube/                        ← 项目根目录
├── meteocube/                    ← Python 包目录
│   ├── __init__.py
│   ├── adapters/                 ← OpenMeteo / MeteoAlarm 适配器
│   ├── cli/                      ← CLI 入口
│   ├── core/                     ← 配置 / 日志 / 异常
│   ├── database/                 ← SQLite 存储（WAL模式）
│   ├── models/                   ← Pydantic 模型
│   ├── repositories/             ← 仓库层（熔断/缓存）
│   ├── services/                 ← CacheService
│   ├── utils/                    ← 工具函数
│   └── web/                      ← FastAPI
│       ├── main.py               ← 应用工厂
│       ├── routers/              ← API路由
│       └── static/               ← 前端构建产物（Vite输出）
├── webui/                        ← 前端源码
│   ├── index.html
│   ├── package.json
│   ├── vite.config.ts
│   └── src/                      ← TypeScript源码
├── build.py                      ← 自动化构建脚本
├── pyproject.toml                ← Python 包配置
└── README.md                     ← 本文档
```

### 2.1 进 Git vs 不进 Git

**上传 Git**：Python源码、前端源码、配置文件、文档

| 路径 | 说明 |
|------|------|
| `meteocube/**/*.py` | Python源码 |
| `webui/{src/,index.html,package.json,vite.config.ts,tsconfig.json}` | 前端源码+配置 |
| `build.py` | 构建脚本 |
| `pyproject.toml` | 打包配置 |
| `README.md` | 本文档 |

**不上传 Git**：构建产物、运行时文件

| 路径 | 说明 |
|------|------|
| `build/` / `dist/` / `*.egg-info/` | setuptools产物 |
| `__pycache__/` | Python字节码 |
| `.cache/` | OpenMeteo客户端缓存 |
| `webui/node_modules/` | npm依赖（`npm install`恢复） |
| `meteocube/web/static/` | 前端构建产物（`npm run build`生成） |
| `~/.meteocube/` | CLI运行时数据（数据库/日志/导出） |

### 2.2 .gitignore

```gitignore
build/
dist/
*.egg-info/
__pycache__/
*.py[cod]
webui/node_modules/
meteocube/web/static/
.cache/
*.db *.db-wal *.db-shm
.vscode/ .idea/ .DS_Store
```

---

## 三、快速开始

### 3.1 环境要求

- Python 3.10+
- Node.js 18+
- npm 9+

### 3.2 安装

```bash
cd meteocube

# 创建并激活虚拟环境（手动）
python -m venv venv
source venv/bin/activate        # macOS/Linux

# 构建前端 + Python打包 + 安装
# （uv 会自动安装，无需手动准备）
python build.py --install
```

### 3.3 启动服务

```bash
# 单进程（开发）
meteocubectl start

# 多进程生产模式（4 worker，推荐）
meteocubectl start --workers 4
```

服务地址：`http://127.0.0.1:8000`

### 3.4 CLI 快速查询

```bash
meteocubectl query --lat 39.9 --lon 116.4 --days 7
meteocubectl alerts --country DE
meteocubectl health
meteocubectl status
```

### 3.5 API 快速查询

```bash
# 当前天气
curl "http://127.0.0.1:8000/weather/current?latitude=39.9&longitude=116.4"

# 预报
curl -X POST "http://127.0.0.1:8000/forecast" \
  -H "Content-Type: application/json" \
  -d '{"coordinates":{"latitude":39.9,"longitude":116.4},"start_date":"2026-05-01","end_date":"2026-05-07"}'

# 预警
curl "http://127.0.0.1:8000/alerts?country=DE"

# 健康
curl "http://127.0.0.1:8000/health"
```

---

## 四、CLI 完整指南

```bash
meteocubectl start [--workers N] [--port N]    # 启动服务
meteocubectl stop                                # 停止服务
meteocubectl status                              # 查看状态
meteocubectl query --lat 39.9 --lon 116.4 [--days N]   # 查天气
meteocubectl alerts --country DE                 # 查预警
meteocubectl health                              # 健康检查
meteocubectl tasks                               # 查看导出任务
meteocubectl clean-exports [--older-than 7] [--max-total-size 10]   # 清理导出文件
meteocubectl webui                               # 启动前端开发服务器
```

**clean-exports 说明**：清理 `~/.meteocube/exports/` 下的导出文件（按时间和总大小双重规则），以及 `~/.meteocube/logs/` 下超过30天的轮转日志。

---

## 五、API 完整指南

> 基础地址：`http://127.0.0.1:8000`
>
> 统一响应格式：`{"code":"SUCCESS","message":"success","data":{...},"metadata":{...}}`

### 5.1 当前天气

```bash
curl "http://127.0.0.1:8000/weather/current?latitude=39.9&longitude=116.4"
curl "http://127.0.0.1:8000/weather/current?latitude=39.9&longitude=116.4&timezone=Asia/Shanghai"
curl "http://127.0.0.1:8000/weather/current?latitude=39.9&longitude=116.4&units=imperial"
```

**参数**：`latitude`[-90,90], `longitude`[-180,180], `timezone`(默认UTC), `units`(metric/imperial)

**响应**：`location` + `current`(温度/湿度/风速/UV等) + `units`(各变量单位)

### 5.2 天气预报

**单点基础查询**
```bash
curl -X POST "http://127.0.0.1:8000/forecast" \
  -H "Content-Type: application/json" \
  -d '{"coordinates":{"latitude":39.9,"longitude":116.4},"start_date":"2026-05-01","end_date":"2026-05-07"}'
```

**自定义变量 + 模型 + daily**
```bash
curl -X POST "http://127.0.0.1:8000/forecast" \
  -H "Content-Type: application/json" \
  -d '{
    "coordinates":{"latitude":39.9,"longitude":116.4},
    "variables":["temperature_2m_max","temperature_2m_min","precipitation_sum","weather_code"],
    "time_resolution":"daily","models":["gfs_seamless"],
    "start_date":"2026-05-01","end_date":"2026-05-07"
  }'
```

**范围网格（bbox）**
```bash
curl -X POST "http://127.0.0.1:8000/forecast" \
  -H "Content-Type: application/json" \
  -d '{
    "bbox":{"lat_min":39.0,"lat_max":40.0,"lon_min":116.0,"lon_max":117.0,"step":0.25},
    "variables":["temperature_2m_max","precipitation_sum"],
    "time_resolution":"daily","start_date":"2026-05-01","end_date":"2026-05-03"
  }'
```

**当前时刻**
```bash
curl -X POST "http://127.0.0.1:8000/forecast" \
  -H "Content-Type: application/json" \
  -d '{"coordinates":{"latitude":39.9,"longitude":116.4},"time_resolution":"current","start_date":"2026-05-01","end_date":"2026-05-01"}'
```

**历史数据（>90天自动路由historical）**
```bash
curl -X POST "http://127.0.0.1:8000/forecast" \
  -H "Content-Type: application/json" \
  -d '{
    "coordinates":{"latitude":39.9,"longitude":116.4},
    "variables":["temperature_2m_max","temperature_2m_min","precipitation_sum"],
    "start_date":"2025-01-01","end_date":"2025-01-07","time_resolution":"daily"
  }'
```

**参数**：`coordinates`/`bbox`(二选一), `variables`(默认3个), `time_resolution`(hourly/daily/current), `models`, `start_date`/`end_date`(YYYY-MM-DD)

### 5.3 可用变量 / 模型

```bash
curl "http://127.0.0.1:8000/forecast/variables"
curl "http://127.0.0.1:8000/forecast/models"
```

### 5.4 气象预警

**按国家/区域**
```bash
curl "http://127.0.0.1:8000/alerts?country=DE"
curl "http://127.0.0.1:8000/alerts?country=DE&region=BY"
curl "http://127.0.0.1:8000/alerts?country=IT&region=LOM"
```

**全局扫描**
```bash
curl -X POST "http://127.0.0.1:8000/alerts/global" -H "Content-Type: application/json" -d '{}'
curl -X POST "http://127.0.0.1:8000/alerts/global" -H "Content-Type: application/json" -d '{"start_date":"2026-05-01","end_date":"2026-05-03"}'
```

**批量预警查询**
```bash
curl -X POST "http://127.0.0.1:8000/alerts/batch" \
  -H "Content-Type: application/json" \
  -d '{"countries":["DE","IT","FR"],"start_date":"2026-05-01","end_date":"2026-05-03"}'
```

**预警历史**
```bash
curl -X POST "http://127.0.0.1:8000/alerts/history?country=DE&start_date=2026-04-01&end_date=2026-05-01"
curl -X POST "http://127.0.0.1:8000/alerts/history?country=DE&region=BY&start_date=2026-04-01&end_date=2026-05-01"
```

### 5.5 批量查询

```bash
# 批量天气
curl -X POST "http://127.0.0.1:8000/batch/weather" \
  -H "Content-Type: application/json" \
  -d '{"requests":[
    {"coordinates":{"latitude":39.9,"longitude":116.4},"start_date":"2026-05-01","end_date":"2026-05-03"},
    {"coordinates":{"latitude":31.2,"longitude":121.5},"start_date":"2026-05-01","end_date":"2026-05-03"}
  ]}'

# 批量预警
curl -X POST "http://127.0.0.1:8000/batch/alerts" \
  -H "Content-Type: application/json" \
  -d '{"requests":[{"country":"DE"},{"country":"IT","region":"LOM"}]}'
```

### 5.6 数据导出

```bash
# 导出天气
curl -X POST "http://127.0.0.1:8000/export/weather" \
  -H "Content-Type: application/json" \
  -d '{"task_type":"weather","params":{"coordinates":{"latitude":39.9,"longitude":116.4},"start_date":"2026-05-01","end_date":"2026-05-07"}}'

# 导出预警
curl -X POST "http://127.0.0.1:8000/export/alerts" \
  -H "Content-Type: application/json" \
  -d '{"task_type":"alerts","params":{"country":"DE","start_date":"2026-05-01","end_date":"2026-05-07"}}'

# 查看任务
curl "http://127.0.0.1:8000/export/tasks?limit=10"

# 下载文件（等待status=completed）
curl -O "http://127.0.0.1:8000/export/download/{task_id}"
```

### 5.7 日志

```bash
# 前端日志上报
curl -X POST "http://127.0.0.1:8000/logs/frontend" \
  -H "Content-Type: application/json" \
  -d '{"action":"search_weather","params":{"lat":39.9,"lon":116.4},"duration_ms":250,"status":"ok"}'

# 后端日志（支持endpoint过滤）
curl "http://127.0.0.1:8000/logs/backend?limit=20&endpoint=/weather/current"

# 前端日志
curl "http://127.0.0.1:8000/logs/frontend?limit=20"

# 所有日志
curl "http://127.0.0.1:8000/logs/all?limit=20"
```

### 5.8 监控与文档

```bash
curl "http://127.0.0.1:8000/health"
curl "http://127.0.0.1:8000/api/docs"       # Swagger UI
curl "http://127.0.0.1:8000/api/openapi.json"
```

### 5.9 错误码速查

| 状态码 | 场景 | 示例 |
|--------|------|------|
| 413 | 请求体>1MB | `POST /forecast` + 2MB body |
| 422 | 参数校验失败 | `GET /weather/current?latitude=999` |
| 429 | IP限流 | 40次 `/alerts` 超30/min |
| 500 | 业务错误(dev可见详情) | `GET /alerts?country=XX` |
| 500 | 生产脱敏(仅INTERNAL_ERROR) | `METEO_ENV=production` |

---

## 六、构建与打包

### 6.1 自动化构建脚本

```bash
python build.py              # 构建前端 + Python打包
python build.py --install    # 构建 + 打包 + pip安装
python build.py --clean      # 清理产物 + 重新构建
python build.py --skip-frontend  # 仅打包（跳过前端）
python build.py --verbose    # 显示详细输出
```

**前置条件（需手动准备）：**
- Python 虚拟环境已激活
- Node.js >= 18 + npm >= 9 已安装

**脚本分步：**
1. 检查环境（Node.js / npm / Python），`uv` 缺失时**自动安装**
2. `cd webui && npm install && npm run build`（产物→`meteocube/web/static/`）
3. `uv build`
4. `pip install --force-reinstall dist/*.whl`（--install时）

### 6.2 手动构建

```bash
cd meteocube

# 1. 构建前端
cd webui
npm install
npm run build
cd ..

# 2. 打包 Python
uv build

# 3. 安装
pip install --force-reinstall dist/meteocube-2.2.1-py3-none-any.whl
```

### 6.3 pyproject.toml 关键配置

```toml
[tool.setuptools.package-data]
meteocube = ["web/static/*", "web/static/**/*"]
```

`vite.config.ts` 中 `outDir: '../meteocube/web/static'`，确保前端产物直接输出到 Python 包内。

---

## 七、安全配置

### 7.1 环境变量

```bash
export METEO_ENV=production
export METEO_CORS_ORIGINS=https://your-domain.com
export METEO_THREAD_POOL_SIZE=128
export METEO_CONN_POOL_SIZE=50
export METEO_CONN_POOL_MAXSIZE=100
export METEO_RATE_LIMIT_ENABLED=true
export METEO_RATE_LIMIT_DEFAULT="60,300"
export METEO_RATE_LIMIT_ALERTS="60,30"
export METEO_RATE_LIMIT_ALERTS_GLOBAL="3600,10"
export METEO_RATE_LIMIT_EXPORT="3600,20"
```

### 7.2 CORS

```bash
export METEO_CORS_ORIGINS='*'                                    # 开发
export METEO_CORS_ORIGINS='https://a.com,https://b.com'          # 生产
```

### 7.3 请求体限制

默认 1MB，超返回 413。通过 `Content-Length` 头判断，不消费请求体流。

### 7.4 IP限流

| 端点 | 窗口 | 默认限制 | 环境变量 |
|------|------|----------|----------|
| `/export/*` | 1h | 20 | `METEO_RATE_LIMIT_EXPORT` |
| `/alerts/global` | 1h | 10 | `METEO_RATE_LIMIT_ALERTS_GLOBAL` |
| `/alerts/*` | 1min | 30 | `METEO_RATE_LIMIT_ALERTS` |
| 其他 | 1min | 300 | `METEO_RATE_LIMIT_DEFAULT` |

关闭：`METEO_RATE_LIMIT_ENABLED=false`

> 多 worker 下为进程级独立计数，生产公网建议配合 Nginx `limit_req`。

### 7.5 生产脱敏

`METEO_ENV=production`：非预期异常只返回 `INTERNAL_ERROR`，不暴露堆栈。

---

## 八、缓存与熔断

### 8.1 二级缓存

| 层级 | 实现 | TTL | 容量 |
|------|------|-----|------|
| L1 内存 | `cachetools.TTLCache` | 5min | 1000条 |
| L2 SQLite | WAL模式 | 天气1h / 预警5min | 无限制 |

命中标识：`metadata.cached = true`

### 8.2 熔断器

- 失败阈值：连续5次（排除4xx）
- 恢复超时：30秒
- 半开探测：最多3个试探请求
- 恢复条件：连续2次成功
- 查看状态：`GET /health`

---

## 九、性能参考

| 场景 | 并发 | 耗时 | 成功率 |
|------|------|------|--------|
| 缓存命中 | 50 | 0.05s | 100% |
| 缓存命中 | 100 | 0.15s | 100% |
| 缓存命中 | **200** | **0.03s** | **100%** |
| 冷缓存 | 50 | 1.29s | 100% |
| 冷缓存 | 100 | 0.55s | 100% |
| 冷缓存 | **200** | **1.10s** | **100%** |

4 worker 支撑 400-800 并发，配合 Nginx/HAProxy 可扩展。

---

## 十、故障排查

| 问题 | 排查 |
|------|------|
| 服务启动失败 | `meteocubectl status` → `meteocubectl stop && meteocubectl start --workers 4` |
| 缓存未命中过慢 | 检查 `~/.meteocube/.cache/openmeteo/` |
| 导出文件占磁盘 | `meteocubectl clean-exports --older-than 7 --max-total-size 10` |
| 实时日志 | `tail -f ~/.meteocube/logs/meteocube.log` |
| 限流429 | `curl http://127.0.0.1:8000/health` → 检查限流配置 |
| wheel缺少前端 | 确认 `npm run build` 已执行，`meteocube/web/static/index.html` 存在 |
| 前端修改不生效 | `cd webui && npm run build && cd .. && pip install -e .` |

---

**版本**：v2.2.1  
**Python**：>= 3.10  
**Node.js**：>= 18
