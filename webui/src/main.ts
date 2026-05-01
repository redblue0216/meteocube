import { api, logFrontend } from "./api.js";

type Page = "weather" | "alerts" | "tasks" | "logs" | "health";
type LocMode = "point" | "range";

function formatDate(d: Date): string {
  return d.toISOString().split("T")[0];
}

const today = new Date();
const threeDaysLater = new Date(today);
threeDaysLater.setDate(today.getDate() + 3);

const state = {
  page: "weather" as Page,
  toast: "" as string,
  toastTimer: 0 as number,

  // ===== 天气查询状态 =====
  locationMode: "point" as LocMode,
  lat: "39.9",
  lon: "116.4",
  latMin: "39.0",
  latMax: "40.0",
  lonMin: "116.0",
  lonMax: "117.0",
  step: "0.25",
  timeResolution: "hourly",
  selectedVars: new Set<string>(["temperature_2m", "relative_humidity_2m", "wind_speed_10m"]),
  model: "gfs_seamless",
  startDate: formatDate(today),
  endDate: formatDate(threeDaysLater),
  timezone: "UTC",
  weatherResult: null as any,
  weatherLoading: false,

  // ===== 预警查询状态 =====
  alertsCountry: "",
  alertsStartDate: formatDate(today),
  alertsEndDate: formatDate(threeDaysLater),
  alertsResult: null as any,
  alertsLoading: false,

  // ===== 公共状态 =====
  initLoading: true,
  variables: { hourly: [] as string[], daily: [] as string[], current: [] as string[] },
  models: [] as string[],
  tasks: [] as any[],
  backendLogs: [] as any[],
  frontendLogs: [] as any[],
  health: null as any,
};

const app = document.getElementById("app")!;

function showToast(msg: string) {
  state.toast = msg;
  if (state.toastTimer) clearTimeout(state.toastTimer);
  state.toastTimer = window.setTimeout(() => { state.toast = ""; updateToast(); }, 3000);
  updateToast();
}

function updateToast() {
  const existing = document.getElementById("toast-msg");
  if (existing) existing.remove();
  if (state.toast) {
    const div = document.createElement("div");
    div.id = "toast-msg";
    div.className = "fixed bottom-4 right-4 bg-slate-800 text-white px-4 py-2 rounded shadow text-sm z-50";
    div.textContent = state.toast;
    document.body.appendChild(div);
  }
}

function render() {
  app.innerHTML = `
    <div class="min-h-screen flex flex-col">
      ${header()}
      ${nav()}
      <main class="flex-1 max-w-6xl mx-auto w-full px-4 py-4" id="main-content">
        ${pageContent()}
      </main>
    </div>
  `;
  bindEvents();
}

function header() {
  return `
    <header class="bg-primary text-white shadow">
      <div class="max-w-6xl mx-auto px-4 py-3 flex items-center justify-between">
        <div class="flex items-center gap-2">
          <span class="text-xl">🌤</span>
          <h1 class="text-lg font-bold tracking-tight">MeteoCube</h1>
          <span class="text-[10px] bg-white/20 px-1.5 py-0.5 rounded">v2.2.1</span>
        </div>
        <span class="text-xs opacity-80">气象数据服务</span>
      </div>
    </header>
  `;
}

function nav() {
  const tabs = [
    { key: "weather" as Page, label: "🌤 天气" },
    { key: "alerts" as Page, label: "⚠️ 预警" },
    { key: "tasks" as Page, label: "📦 任务" },
    { key: "logs" as Page, label: "📋 日志" },
    { key: "health" as Page, label: "❤️ 健康" },
  ];
  return `
    <nav class="bg-white border-b border-slate-200 shadow-sm">
      <div class="max-w-6xl mx-auto px-4 flex gap-1">
        ${tabs.map(t => {
          const active = state.page === t.key;
          return `<button data-page="${t.key}" class="px-4 py-2.5 text-sm font-medium border-b-2 transition-colors ${active ? "border-primary text-primary" : "border-transparent text-slate-500 hover:text-slate-700"}">${t.label}</button>`;
        }).join("")}
      </div>
    </nav>
  `;
}

function pageContent() {
  switch (state.page) {
    case "weather": return weatherPage();
    case "alerts": return alertsPage();
    case "tasks": return tasksPage();
    case "logs": return logsPage();
    case "health": return healthPage();
  }
}

// ===================== 天气查询页面 =====================

function weatherPage() {
  if (state.initLoading) {
    return `<div class="text-center text-slate-500 py-20">加载中...</div>`;
  }
  return `
    <div class="space-y-4" id="weather-container">
      ${locationPanel()}
      <div class="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div class="lg:col-span-2 bg-white rounded-lg shadow p-4">
          <div class="flex items-center justify-between mb-3">
            <span class="text-sm font-semibold text-slate-700">📊 气象变量</span>
            <div class="flex gap-2">
              ${resBtn("hourly", "Hourly")}
              ${resBtn("daily", "Daily")}
              ${resBtn("current", "Current")}
            </div>
          </div>
          ${variablePanel()}
        </div>
        <div class="bg-white rounded-lg shadow p-4 space-y-4">
          ${modelSelect()}
          ${dateRangeControl()}
          ${timezoneControl()}
          <button id="btn-query" class="w-full bg-primary hover:bg-primary-dark text-white py-2 rounded text-sm font-medium transition flex items-center justify-center gap-2">
            ${state.weatherLoading ? `<span class="inline-block w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></span>` : ""}
            ${state.weatherLoading ? "查询中..." : "🚀 执行查询"}
          </button>
          <button id="btn-export" class="w-full bg-white border border-primary text-primary hover:bg-primary/5 py-2 rounded text-sm font-medium transition">
            📥 导出为 H5
          </button>
        </div>
      </div>
      ${weatherResultPanel()}
    </div>
  `;
}

function locationPanel() {
  return `
    <div class="bg-white rounded-lg shadow p-4">
      <div class="flex items-center gap-2 mb-3">
        <span class="text-sm font-semibold text-slate-700">📍 位置</span>
        <div class="flex bg-slate-100 rounded p-0.5">
          <button data-loc-mode="point" class="loc-mode-btn px-3 py-1 text-xs rounded ${state.locationMode === "point" ? "bg-white shadow text-slate-800" : "text-slate-500"}">单点</button>
          <button data-loc-mode="range" class="loc-mode-btn px-3 py-1 text-xs rounded ${state.locationMode === "range" ? "bg-white shadow text-slate-800" : "text-slate-500"}">范围</button>
        </div>
      </div>
      ${state.locationMode === "point" ? pointInputs() : rangeInputs()}
    </div>
  `;
}

function pointInputs() {
  return `
    <div class="flex flex-wrap gap-3">
      <div><label class="block text-[10px] text-slate-500 mb-0.5">纬度</label><input id="inp-lat" type="number" step="any" value="${state.lat}" class="border border-slate-300 rounded px-2 py-1.5 text-sm w-32 focus:ring-2 focus:ring-primary focus:outline-none" /></div>
      <div><label class="block text-[10px] text-slate-500 mb-0.5">经度</label><input id="inp-lon" type="number" step="any" value="${state.lon}" class="border border-slate-300 rounded px-2 py-1.5 text-sm w-32 focus:ring-2 focus:ring-primary focus:outline-none" /></div>
    </div>
  `;
}

function rangeInputs() {
  return `
    <div class="grid grid-cols-2 md:grid-cols-5 gap-3">
      <div><label class="block text-[10px] text-slate-500 mb-0.5">Lat Min</label><input id="inp-lat-min" type="number" step="any" value="${state.latMin}" class="border border-slate-300 rounded px-2 py-1.5 text-sm w-full" /></div>
      <div><label class="block text-[10px] text-slate-500 mb-0.5">Lat Max</label><input id="inp-lat-max" type="number" step="any" value="${state.latMax}" class="border border-slate-300 rounded px-2 py-1.5 text-sm w-full" /></div>
      <div><label class="block text-[10px] text-slate-500 mb-0.5">Lon Min</label><input id="inp-lon-min" type="number" step="any" value="${state.lonMin}" class="border border-slate-300 rounded px-2 py-1.5 text-sm w-full" /></div>
      <div><label class="block text-[10px] text-slate-500 mb-0.5">Lon Max</label><input id="inp-lon-max" type="number" step="any" value="${state.lonMax}" class="border border-slate-300 rounded px-2 py-1.5 text-sm w-full" /></div>
      <div><label class="block text-[10px] text-slate-500 mb-0.5">步长(°)</label><input id="inp-step" type="number" step="0.01" value="${state.step}" class="border border-slate-300 rounded px-2 py-1.5 text-sm w-full" /></div>
    </div>
  `;
}

function resBtn(key: string, label: string) {
  const active = state.timeResolution === key;
  return `<button id="btn-res-${key}" class="res-btn text-xs px-2 py-1 rounded border ${active ? "bg-primary text-white border-primary" : "border-slate-300 text-slate-600"}">${label}</button>`;
}

const VAR_CATEGORIES: Record<string, string[]> = {
  "🌡 Temperature": ["temperature_2m", "apparent_temperature", "dew_point_2m", "soil_temperature_0cm", "soil_temperature_6cm", "soil_temperature_18cm", "soil_temperature_54cm"],
  "💧 Humidity / Precipitation": ["relative_humidity_2m", "precipitation", "rain", "showers", "snowfall", "snow_depth", "weather_code"],
  "💨 Wind": ["wind_speed_10m", "wind_speed_80m", "wind_speed_120m", "wind_direction_10m", "wind_direction_80m", "wind_direction_120m", "wind_gusts_10m"],
  "☀️ Radiation": ["shortwave_radiation", "direct_radiation", "diffuse_radiation", "direct_normal_irradiance", "global_tilted_irradiance", "sunshine_duration"],
  "☁️ Cloud / Pressure": ["cloud_cover", "cloud_cover_low", "cloud_cover_mid", "cloud_cover_high", "pressure_msl", "surface_pressure"],
  "🌱 Soil": ["soil_moisture_0_1cm", "soil_moisture_1_3cm", "soil_moisture_3_9cm", "soil_moisture_9_27cm", "soil_moisture_27_81cm", "evapotranspiration", "et0_fao_evapotranspiration"],
  "⚡ Other": ["cape", "lifted_index", "visibility", "vapour_pressure_deficit"],
};

function variablePanel() {
  const vars = state.variables[state.timeResolution as keyof typeof state.variables] || [];
  const categorized = new Set<string>();
  let html = `<div class="space-y-3">`;
  for (const [catName, catVars] of Object.entries(VAR_CATEGORIES)) {
    const available = catVars.filter(v => vars.includes(v));
    if (available.length === 0) continue;
    available.forEach(v => categorized.add(v));
    html += `
      <div>
        <div class="text-xs font-medium text-slate-500 mb-1">${catName}</div>
        <div class="flex flex-wrap gap-2">
          ${available.map(v => varCheckbox(v)).join("")}
        </div>
      </div>
    `;
  }
  const others = vars.filter(v => !categorized.has(v));
  if (others.length > 0) {
    html += `
      <div>
        <div class="text-xs font-medium text-slate-500 mb-1">Other</div>
        <div class="flex flex-wrap gap-2">
          ${others.map(v => varCheckbox(v)).join("")}
        </div>
      </div>
    `;
  }
  html += `</div>`;
  return html;
}

function varCheckbox(v: string) {
  const checked = state.selectedVars.has(v) ? "checked" : "";
  return `
    <label class="inline-flex items-center gap-1 px-2 py-1 rounded border border-slate-200 bg-slate-50 text-xs cursor-pointer hover:border-primary transition select-none">
      <input type="checkbox" class="var-check accent-primary" value="${v}" ${checked} />
      <span>${v}</span>
    </label>
  `;
}

function modelSelect() {
  return `
    <div>
      <label class="block text-xs font-medium text-slate-600 mb-1">🌍 数据产品源</label>
      <select id="sel-models" class="w-full border border-slate-300 rounded px-2 py-1.5 text-sm focus:ring-2 focus:ring-primary focus:outline-none">
        ${state.models.map(m => `<option value="${m}" ${state.model === m ? "selected" : ""}>${m}</option>`).join("")}
      </select>
    </div>
  `;
}

function dateRangeControl() {
  return `
    <div>
      <label class="block text-xs font-medium text-slate-600 mb-1">📅 时间范围</label>
      <div class="grid grid-cols-2 gap-2">
        <div>
          <label class="block text-[10px] text-slate-500 mb-0.5">开始日期</label>
          <input id="inp-start-date" type="date" value="${state.startDate}" class="w-full border border-slate-300 rounded px-2 py-1.5 text-sm" />
        </div>
        <div>
          <label class="block text-[10px] text-slate-500 mb-0.5">结束日期</label>
          <input id="inp-end-date" type="date" value="${state.endDate}" class="w-full border border-slate-300 rounded px-2 py-1.5 text-sm" />
        </div>
      </div>
      <div class="text-[10px] text-slate-400 mt-1">单日查询请将开始和结束设为同一天</div>
    </div>
  `;
}

function timezoneControl() {
  return `
    <div>
      <label class="block text-xs font-medium text-slate-600 mb-1">🕐 时区</label>
      <input id="inp-timezone" type="text" value="${state.timezone}" class="w-full border border-slate-300 rounded px-2 py-1.5 text-sm" />
    </div>
  `;
}

function weatherResultPanel() {
  if (!state.weatherResult) return "";
  const meta = state.weatherResult.metadata || {};
  const data = state.weatherResult.data || {};
  const hasGrid = Object.values(data).some((v: any) => v && Array.isArray(v.latitudes) && Array.isArray(v.longitudes));
  return `
    <div class="bg-white rounded-lg shadow p-4" id="weather-result-panel">
      <div class="flex items-center justify-between mb-2">
        <span class="text-sm font-semibold text-slate-700">📋 查询结果</span>
        <span class="text-[10px] text-slate-400">${meta.request_id || ""} | ${meta.latency_ms || 0}ms | 缓存:${meta.cached ? "是" : "否"}</span>
      </div>
      ${hasGrid ? gridResult(data) : pointResult(data)}
    </div>
  `;
}

function pointResult(data: any) {
  return `
    <div class="text-xs font-mono bg-slate-50 rounded p-3 overflow-auto max-h-96">
      <pre>${JSON.stringify(data, null, 2)}</pre>
    </div>
  `;
}

function gridResult(data: any) {
  const hr = Object.values(data).find((v: any) => v && Array.isArray(v.latitudes)) as any;
  if (!hr) return pointResult(data);
  return `
    <div class="space-y-2">
      <div class="text-sm text-slate-600">
        网格: ${hr.latitudes.length} × ${hr.longitudes.length} 点 | 时间步: ${hr.time?.length || 0}
      </div>
      <div class="text-xs font-mono bg-slate-50 rounded p-3 overflow-auto max-h-96">
        <pre>${JSON.stringify({ latitudes: hr.latitudes, longitudes: hr.longitudes, time: hr.time }, null, 2)}</pre>
      </div>
    </div>
  `;
}

// ===================== 预警查询页面 =====================

function alertsPage() {
  return `
    <div class="space-y-4" id="alerts-container">
      <div class="bg-white rounded-lg shadow p-4">
        <div class="flex items-center gap-2 mb-3">
          <span class="text-sm font-semibold text-slate-700">⚠️ 气象预警查询</span>
        </div>
        <div class="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div>
            <label class="block text-xs font-medium text-slate-600 mb-1">国家代码（可选）</label>
            <input id="inp-alerts-country" type="text" placeholder="如 CN, DE, FR... 留空查询全区域" value="${state.alertsCountry}" class="w-full border border-slate-300 rounded px-2 py-1.5 text-sm" />
            <div class="text-[10px] text-slate-400 mt-0.5">留空将查询所有有预警的欧洲区域</div>
          </div>
          <div>
            <label class="block text-xs font-medium text-slate-600 mb-1">开始日期</label>
            <input id="inp-alerts-start" type="date" value="${state.alertsStartDate}" class="w-full border border-slate-300 rounded px-2 py-1.5 text-sm" />
          </div>
          <div>
            <label class="block text-xs font-medium text-slate-600 mb-1">结束日期</label>
            <input id="inp-alerts-end" type="date" value="${state.alertsEndDate}" class="w-full border border-slate-300 rounded px-2 py-1.5 text-sm" />
          </div>
        </div>
        <button id="btn-alerts-query" class="mt-3 w-full bg-amber-600 hover:bg-amber-700 text-white py-2 rounded text-sm font-medium transition flex items-center justify-center gap-2">
          ${state.alertsLoading ? `<span class="inline-block w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></span>` : ""}
          ${state.alertsLoading ? "查询中..." : "🔍 查询预警"}
        </button>
      </div>
      ${alertsResultPanel()}
    </div>
  `;
}

function alertsResultPanel() {
  if (!state.alertsResult) return "";
  const data = state.alertsResult.data || {};
  const alerts = data.alerts || [];
  const isGlobal = data.active_countries !== undefined;

  let html = `<div class="bg-white rounded-lg shadow p-4 space-y-4" id="alerts-result-panel">`;

  // 概览统计
  if (isGlobal) {
    html += `
      <div class="flex items-center gap-4 text-sm">
        <div class="bg-primary/10 text-primary px-3 py-1.5 rounded">
          <span class="font-semibold">${data.active_count || 0}</span> 个区域有预警
        </div>
        <div class="text-slate-500">
          共扫描 ${data.total_countries_checked || 0} 个国家/地区，发现 ${data.total_alerts || 0} 条预警
        </div>
      </div>
    `;
    // 国家概览卡片
    const details: Record<string, any> = data.country_details || {};
    const countryEntries = Object.entries(details);
    if (countryEntries.length > 0) {
      html += `<div class="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-2">`;
      for (const [country, info] of countryEntries) {
        const sevColors: Record<string, string> = { red: "bg-red-100 text-red-700", orange: "bg-orange-100 text-orange-700", yellow: "bg-yellow-100 text-yellow-700", green: "bg-green-100 text-green-700" };
        const severities: Record<string, number> = info.severities || {};
        const topSev = Object.entries(severities).sort((a: any, b: any) => b[1] - a[1])[0]?.[0] || "unknown";
        const color = sevColors[topSev] || "bg-slate-100 text-slate-600";
        html += `
          <div class="${color} rounded px-2 py-1.5 text-center text-xs cursor-pointer hover:opacity-80 transition" data-filter-country="${country}">
            <div class="font-bold">${country}</div>
            <div>${info.count} 条预警</div>
          </div>
        `;
      }
      html += `</div>`;
    }
  } else {
    html += `
      <div class="text-sm text-slate-600">
        国家: ${data.country || "-"} | 时间范围: ${data.start_date || "-"} ~ ${data.end_date || "-"} | 共 ${data.count || 0} 条预警
      </div>
    `;
  }

  // 预警详情表格
  if (alerts.length > 0) {
    html += `
      <div class="overflow-auto max-h-96">
        <table class="w-full text-left text-xs">
          <thead><tr class="text-slate-500 border-b border-slate-200">
            <th class="py-1.5 px-2">国家</th>
            <th class="py-1.5 px-2">区域</th>
            <th class="py-1.5 px-2">事件</th>
            <th class="py-1.5 px-2">等级</th>
            <th class="py-1.5 px-2">生效时间</th>
            <th class="py-1.5 px-2">标题</th>
          </tr></thead>
          <tbody>
            ${alerts.map((a: any) => {
              const sevStyle = a.severity === "red" ? "bg-red-50 text-red-700" : a.severity === "orange" ? "bg-orange-50 text-orange-700" : a.severity === "yellow" ? "bg-yellow-50 text-yellow-700" : "bg-slate-50 text-slate-600";
              return `
                <tr class="border-b border-slate-50 hover:bg-slate-50">
                  <td class="py-1.5 px-2 font-medium">${a.area?.split(",")?.pop()?.trim() || "-"}</td>
                  <td class="py-1.5 px-2 text-slate-500">${a.area || "-"}</td>
                  <td class="py-1.5 px-2">${a.event || "-"}</td>
                  <td class="py-1.5 px-2"><span class="text-[10px] px-1.5 py-0.5 rounded ${sevStyle}">${a.severity || "unknown"}</span></td>
                  <td class="py-1.5 px-2 text-slate-500">${a.effective ? new Date(a.effective).toLocaleString() : "-"}</td>
                  <td class="py-1.5 px-2 truncate max-w-xs" title="${a.headline || ""}">${a.headline || "-"}</td>
                </tr>
              `;
            }).join("")}
          </tbody>
        </table>
      </div>
    `;
  } else {
    html += `<div class="text-sm text-slate-500 text-center py-4">暂无预警数据</div>`;
  }

  html += `</div>`;
  return html;
}

// ===================== 任务页面 =====================

function tasksPage() {
  const tasks = state.tasks;
  return `
    <div class="bg-white rounded-lg shadow p-4">
      <div class="flex items-center justify-between mb-4">
        <h2 class="text-lg font-semibold">📦 导出任务</h2>
        <button id="btn-refresh-tasks" class="text-xs bg-slate-100 hover:bg-slate-200 px-3 py-1.5 rounded transition">刷新</button>
      </div>
      ${tasks.length === 0 ? `<div class="text-sm text-slate-500 py-8 text-center">暂无导出任务</div>` : tasksTable(tasks)}
    </div>
  `;
}

function tasksTable(tasks: any[]) {
  return `
    <table class="w-full text-left text-sm">
      <thead><tr class="text-xs text-slate-500 border-b border-slate-200">
        <th class="py-2 px-2">Task ID</th><th class="py-2 px-2">Type</th><th class="py-2 px-2">Status</th>
        <th class="py-2 px-2">Records</th><th class="py-2 px-2">Created</th><th class="py-2 px-2">Action</th>
      </tr></thead>
      <tbody>
        ${tasks.map(t => `
          <tr class="border-b border-slate-100 hover:bg-slate-50">
            <td class="py-2 px-2 font-mono text-xs">${t.task_id.slice(0, 8)}...</td>
            <td class="py-2 px-2">${t.task_type}</td>
            <td class="py-2 px-2"><span class="text-xs px-1.5 py-0.5 rounded ${statusStyle(t.status)}">${t.status}</span></td>
            <td class="py-2 px-2">${t.record_count || 0}</td>
            <td class="py-2 px-2 text-xs text-slate-500">${new Date((t.created_at || 0) * 1000).toLocaleString()}</td>
            <td class="py-2 px-2">
              ${t.status === "completed" && t.h5_path ? `<a href="/export/download/${t.task_id}" class="text-primary text-xs hover:underline" download>下载</a>` : "-"}
            </td>
          </tr>
        `).join("")}
      </tbody>
    </table>
  `;
}

function statusStyle(s: string) {
  if (s === "completed") return "bg-success/10 text-success";
  if (s === "failed") return "bg-danger/10 text-danger";
  if (s === "running") return "bg-primary/10 text-primary";
  return "bg-slate-100 text-slate-600";
}

// ===================== 日志页面 =====================

function logsPage() {
  return `
    <div class="space-y-4">
      <div class="bg-white rounded-lg shadow p-4">
        <h2 class="text-lg font-semibold mb-3">📋 后端请求日志</h2>
        ${logsTable(state.backendLogs)}
      </div>
      <div class="bg-white rounded-lg shadow p-4">
        <h2 class="text-lg font-semibold mb-3">🖥️ 前端操作日志</h2>
        ${logsTable(state.frontendLogs)}
      </div>
    </div>
  `;
}

function logsTable(logs: any[]) {
  if (logs.length === 0) return `<div class="text-sm text-slate-500 py-4 text-center">暂无日志</div>`;
  return `
    <div class="overflow-auto max-h-80">
      <table class="w-full text-left text-xs">
        <thead><tr class="text-slate-500 border-b border-slate-200">
          <th class="py-1.5 px-2">Time</th><th class="py-1.5 px-2">Action/Endpoint</th><th class="py-1.5 px-2">Status</th><th class="py-1.5 px-2">Latency</th><th class="py-1.5 px-2">Details</th>
        </tr></thead>
        <tbody>
          ${logs.map(l => `
            <tr class="border-b border-slate-50 hover:bg-slate-50">
              <td class="py-1.5 px-2 text-slate-500">${new Date(((l.created_at || Date.now()/1000)) * 1000).toLocaleString()}</td>
              <td class="py-1.5 px-2">${l.endpoint || l.action || "-"}</td>
              <td class="py-1.5 px-2">${l.status_code != null ? l.status_code : (l.status || "-")}</td>
              <td class="py-1.5 px-2">${l.latency_ms != null ? l.latency_ms + "ms" : "-"}</td>
              <td class="py-1.5 px-2 text-slate-400 truncate max-w-xs">${l.params || l.message || "-"}</td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    </div>
  `;
}

// ===================== 健康页面 =====================

function healthPage() {
  const h = state.health;
  if (!h) {
    return `
      <div class="bg-white rounded-lg shadow p-6 text-center">
        <div class="text-slate-500 mb-3">点击刷新查看服务健康状态</div>
        <button id="btn-refresh-health" class="bg-primary hover:bg-primary-dark text-white px-4 py-2 rounded text-sm font-medium transition">刷新</button>
      </div>
    `;
  }
  const data = h.data || {};
  return `
    <div class="bg-white rounded-lg shadow p-6 space-y-4">
      <div class="flex items-center justify-between">
        <h2 class="text-lg font-semibold">❤️ 服务健康状态</h2>
        <button id="btn-refresh-health" class="text-xs bg-slate-100 hover:bg-slate-200 px-3 py-1.5 rounded transition">刷新</button>
      </div>
      <div class="flex items-center gap-3">
        <span class="text-sm font-medium">整体状态:</span>
        <span class="text-xs px-2 py-0.5 rounded ${data.status === "up" ? "bg-success text-white" : data.status === "degraded" ? "bg-warning text-white" : "bg-danger text-white"}">${data.status}</span>
        <span class="text-xs text-slate-500">运行 ${data.uptime_seconds}s | v${data.version}</span>
      </div>
      <div class="space-y-2">
        ${(data.services || []).map((s: any) => `
          <div class="flex items-center justify-between border border-slate-100 rounded p-3">
            <div>
              <div class="text-sm font-medium">${s.source}</div>
              <div class="text-xs text-slate-500">${s.error || `响应 ${s.response_time_ms || "-"} ms`}</div>
            </div>
            <span class="text-xs px-2 py-0.5 rounded ${s.status === "up" ? "bg-success text-white" : "bg-danger text-white"}">${s.status}</span>
          </div>
        `).join("")}
      </div>
    </div>
  `;
}

// ===================== 事件绑定 =====================

function bindEvents() {
  // 导航切换
  document.querySelectorAll("[data-page]").forEach(el => {
    el.addEventListener("click", (e) => {
      state.page = (e.currentTarget as HTMLElement).dataset.page as Page;
      logFrontend("switch_page", { page: state.page });
      render();
      if (state.page === "tasks") loadTasks();
      if (state.page === "logs") loadLogs();
      if (state.page === "health") loadHealth();
    });
  });

  if (state.page === "weather") {
    bindWeatherEvents();
  } else if (state.page === "alerts") {
    bindAlertsEvents();
  } else {
    bindNonQueryEvents();
  }
}

function bindWeatherEvents() {
  // 位置模式切换
  document.querySelectorAll(".loc-mode-btn").forEach(el => {
    el.addEventListener("click", (e) => {
      state.locationMode = (e.currentTarget as HTMLElement).dataset.locMode as LocMode;
      render();
    });
  });

  // 时间分辨率切换
  document.querySelectorAll(".res-btn").forEach(el => {
    el.addEventListener("click", (e) => {
      const res = (e.currentTarget as HTMLElement).id.replace("btn-res-", "");
      state.timeResolution = res;
      const validVars = new Set(state.variables[res as keyof typeof state.variables] || []);
      state.selectedVars.forEach(v => { if (!validVars.has(v)) state.selectedVars.delete(v); });
      render();
    });
  });

  // 变量选择
  document.querySelectorAll(".var-check").forEach(el => {
    el.addEventListener("change", (e) => {
      const cb = e.target as HTMLInputElement;
      if (cb.checked) state.selectedVars.add(cb.value);
      else state.selectedVars.delete(cb.value);
    });
  });

  // 实时同步输入到 state
  syncInput("inp-lat", v => state.lat = v);
  syncInput("inp-lon", v => state.lon = v);
  syncInput("inp-lat-min", v => state.latMin = v);
  syncInput("inp-lat-max", v => state.latMax = v);
  syncInput("inp-lon-min", v => state.lonMin = v);
  syncInput("inp-lon-max", v => state.lonMax = v);
  syncInput("inp-step", v => state.step = v);
  syncInput("inp-start-date", v => state.startDate = v);
  syncInput("inp-end-date", v => state.endDate = v);
  syncInput("inp-timezone", v => state.timezone = v);

  // 模型选择
  const selModel = document.getElementById("sel-models") as HTMLSelectElement;
  if (selModel) {
    selModel.addEventListener("change", () => { state.model = selModel.value; });
  }

  // 天气查询按钮
  const btnQuery = document.getElementById("btn-query");
  if (btnQuery) {
    btnQuery.addEventListener("click", async () => {
      if (state.selectedVars.size === 0) { showToast("请至少选择一个气象变量"); return; }
      if (!state.startDate || !state.endDate) { showToast("请填写完整的日期范围"); return; }

      const variables = Array.from(state.selectedVars);
      const models = [state.model];
      const timezone = state.timezone;

      const queryStart = performance.now();
      state.weatherLoading = true;
      updateWeatherLoading();

      try {
        let body: any = {
          variables,
          time_resolution: state.timeResolution,
          models,
          start_date: state.startDate,
          end_date: state.endDate,
          timezone,
        };
        if (state.locationMode === "point") {
          const lat = parseFloat(state.lat);
          const lon = parseFloat(state.lon);
          if (isNaN(lat) || isNaN(lon)) { showToast("请输入有效的经纬度"); return; }
          body.coordinates = { latitude: lat, longitude: lon };
        } else {
          const latMin = parseFloat(state.latMin);
          const latMax = parseFloat(state.latMax);
          const lonMin = parseFloat(state.lonMin);
          const lonMax = parseFloat(state.lonMax);
          const step = parseFloat(state.step);
          if ([latMin, latMax, lonMin, lonMax].some(isNaN)) { showToast("请输入有效的范围"); return; }
          body.bbox = { lat_min: latMin, lat_max: latMax, lon_min: lonMin, lon_max: lonMax, step };
        }
        const res = await api.forecast(body);
        state.weatherResult = res;
        logFrontend("weather_query", { mode: state.locationMode, variables, models }, Math.round(performance.now() - queryStart), "ok");
      } catch (e) {
        showToast("查询失败: " + (e as Error).message);
        logFrontend("weather_query", { mode: state.locationMode, variables }, Math.round(performance.now() - queryStart), "error", (e as Error).message);
      } finally {
        state.weatherLoading = false;
        updateWeatherResultPanel();
      }
    });
  }

  // 导出按钮
  const btnExport = document.getElementById("btn-export");
  if (btnExport) {
    btnExport.addEventListener("click", async () => {
      if (state.selectedVars.size === 0) { showToast("请至少选择一个气象变量"); return; }
      if (!state.startDate || !state.endDate) { showToast("请填写完整的日期范围"); return; }

      const variables = Array.from(state.selectedVars);
      const models = [state.model];
      let params: any = {
        variables,
        time_resolution: state.timeResolution,
        models,
        start_date: state.startDate,
        end_date: state.endDate,
        timezone: state.timezone,
      };

      if (state.locationMode === "point") {
        const lat = parseFloat(state.lat);
        const lon = parseFloat(state.lon);
        if (isNaN(lat) || isNaN(lon)) { showToast("请输入有效的经纬度"); return; }
        params.coordinates = { latitude: lat, longitude: lon };
      } else {
        const latMin = parseFloat(state.latMin);
        const latMax = parseFloat(state.latMax);
        const lonMin = parseFloat(state.lonMin);
        const lonMax = parseFloat(state.lonMax);
        const step = parseFloat(state.step);
        params.bbox = { lat_min: latMin, lat_max: latMax, lon_min: lonMin, lon_max: lonMax, step };
      }

      try {
        const res = await api.exportWeather({ task_type: "weather", params });
        showToast("导出任务已创建: " + res.data.task_id);
        logFrontend("export", { mode: state.locationMode, variables }, undefined, "ok");
      } catch (e) {
        showToast("导出失败: " + (e as Error).message);
        logFrontend("export", { mode: state.locationMode }, undefined, "error", (e as Error).message);
      }
    });
  }
}

function bindAlertsEvents() {
  syncInput("inp-alerts-country", v => state.alertsCountry = v.toUpperCase());
  syncInput("inp-alerts-start", v => state.alertsStartDate = v);
  syncInput("inp-alerts-end", v => state.alertsEndDate = v);

  const btnQuery = document.getElementById("btn-alerts-query");
  if (btnQuery) {
    btnQuery.addEventListener("click", async () => {
      const queryStart = performance.now();
      state.alertsLoading = true;
      updateAlertsLoading();

      try {
        let res;
        const country = state.alertsCountry.trim();
        if (country) {
          // 单国查询
          res = await api.alertHistory(country, state.alertsStartDate, state.alertsEndDate);
        } else {
          // 全区域查询
          res = await api.alertsGlobal({
            start_date: state.alertsStartDate,
            end_date: state.alertsEndDate,
          });
        }
        state.alertsResult = res;
        logFrontend("alerts_query", { country: country || "global", start_date: state.alertsStartDate, end_date: state.alertsEndDate }, Math.round(performance.now() - queryStart), "ok");
      } catch (e) {
        showToast("查询失败: " + (e as Error).message);
        logFrontend("alerts_query", { country: state.alertsCountry || "global" }, Math.round(performance.now() - queryStart), "error", (e as Error).message);
      } finally {
        state.alertsLoading = false;
        updateAlertsResultPanel();
      }
    });
  }
}

function bindNonQueryEvents() {
  const btnRefreshTasks = document.getElementById("btn-refresh-tasks");
  if (btnRefreshTasks) btnRefreshTasks.addEventListener("click", loadTasks);

  const btnRefreshHealth = document.getElementById("btn-refresh-health");
  if (btnRefreshHealth) btnRefreshHealth.addEventListener("click", loadHealth);
}

function syncInput(id: string, setter: (v: string) => void) {
  const el = document.getElementById(id) as HTMLInputElement;
  if (el) el.addEventListener("input", () => setter(el.value));
}

// 局部更新 helpers
function updateWeatherLoading() {
  const btn = document.getElementById("btn-query");
  if (btn) {
    btn.innerHTML = state.weatherLoading
      ? `<span class="inline-block w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></span> 查询中...`
      : `🚀 执行查询`;
  }
}

function updateWeatherResultPanel() {
  const container = document.getElementById("weather-container");
  if (!container) return;
  const existing = document.getElementById("weather-result-panel");
  if (existing) existing.remove();
  const html = weatherResultPanel();
  if (html) {
    const wrapper = document.createElement("div");
    wrapper.innerHTML = html;
    container.appendChild(wrapper.firstElementChild!);
  }
  updateWeatherLoading();
}

function updateAlertsLoading() {
  const btn = document.getElementById("btn-alerts-query");
  if (btn) {
    btn.innerHTML = state.alertsLoading
      ? `<span class="inline-block w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></span> 查询中...`
      : `🔍 查询预警`;
  }
}

function updateAlertsResultPanel() {
  const container = document.getElementById("alerts-container");
  if (!container) return;
  const existing = document.getElementById("alerts-result-panel");
  if (existing) existing.remove();
  const html = alertsResultPanel();
  if (html) {
    const wrapper = document.createElement("div");
    wrapper.innerHTML = html;
    container.appendChild(wrapper.firstElementChild!);
  }
  updateAlertsLoading();
}

// ===================== 数据加载 =====================

async function loadVariables() {
  try {
    const res = await api.listVariables();
    state.variables = res.data;
  } catch (e) {
    console.error("Failed to load variables", e);
  }
}

async function loadModels() {
  try {
    const res = await api.listModels();
    state.models = res.data.models;
  } catch (e) {
    console.error("Failed to load models", e);
  }
}

async function loadTasks() {
  try {
    const res = await api.listTasks(50);
    state.tasks = res.data;
    render();
  } catch (e) {
    showToast("加载任务失败: " + (e as Error).message);
  }
}

async function loadLogs() {
  try {
    const [b, f] = await Promise.all([api.getBackendLogs(50), api.getFrontendLogs(50)]);
    state.backendLogs = b.data;
    state.frontendLogs = f.data;
    render();
  } catch (e) {
    showToast("加载日志失败: " + (e as Error).message);
  }
}

async function loadHealth() {
  try {
    const res = await api.health();
    state.health = res;
    render();
  } catch (e) {
    showToast("健康检查失败: " + (e as Error).message);
  }
}

// ===================== 初始化 =====================

async function init() {
  render();
  await Promise.all([loadVariables(), loadModels()]);
  state.initLoading = false;
  render();
}

init();
