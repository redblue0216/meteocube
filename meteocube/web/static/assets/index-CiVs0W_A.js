(function(){const s=document.createElement("link").relList;if(s&&s.supports&&s.supports("modulepreload"))return;for(const r of document.querySelectorAll('link[rel="modulepreload"]'))a(r);new MutationObserver(r=>{for(const l of r)if(l.type==="childList")for(const o of l.addedNodes)o.tagName==="LINK"&&o.rel==="modulepreload"&&a(o)}).observe(document,{childList:!0,subtree:!0});function n(r){const l={};return r.integrity&&(l.integrity=r.integrity),r.referrerPolicy&&(l.referrerPolicy=r.referrerPolicy),r.crossOrigin==="use-credentials"?l.credentials="include":r.crossOrigin==="anonymous"?l.credentials="omit":l.credentials="same-origin",l}function a(r){if(r.ep)return;r.ep=!0;const l=n(r);fetch(r.href,l)}})();const M="";async function b(t,s){const n=s?"?"+new URLSearchParams(s).toString():"",a=await fetch(`${M}${t}${n}`);if(!a.ok)throw new Error(`HTTP ${a.status}`);return a.json()}async function g(t,s,n){const a=n?"?"+new URLSearchParams(n).toString():"",r=await fetch(`${M}${t}${a}`,{method:"POST",headers:{"Content-Type":"application/json"},body:s?JSON.stringify(s):void 0});if(!r.ok)throw new Error(`HTTP ${r.status}`);return r.json()}async function h(t,s,n,a="ok",r){try{await g("/logs/frontend",{action:t,params:s,duration_ms:n,status:a,message:r})}catch{}}const p={current:(t,s)=>b("/weather/current",{latitude:t,longitude:s}),alerts:t=>b("/alerts",{country:t}),alertHistory:(t,s,n)=>g("/alerts/history",null,{country:t,start_date:s,end_date:n}),alertsGlobal:t=>g("/alerts/global",t),health:()=>b("/health"),forecast:t=>g("/forecast",t),listVariables:()=>b("/forecast/variables"),listModels:()=>b("/forecast/models"),exportWeather:t=>g("/export/weather",t),exportAlerts:t=>g("/export/alerts",t),listTasks:(t=50)=>b("/export/tasks",{limit:t}),downloadTask:t=>`${M}/export/download/${t}`,getBackendLogs:(t=100)=>b("/logs/backend",{limit:t}),getFrontendLogs:(t=100)=>b("/logs/frontend",{limit:t})};function w(t){return t.toISOString().split("T")[0]}const _=new Date,L=new Date(_);L.setDate(_.getDate()+3);const e={page:"weather",toast:"",toastTimer:0,locationMode:"point",lat:"39.9",lon:"116.4",latMin:"39.0",latMax:"40.0",lonMin:"116.0",lonMax:"117.0",step:"0.25",timeResolution:"hourly",selectedVars:new Set(["temperature_2m","relative_humidity_2m","wind_speed_10m"]),model:"gfs_seamless",startDate:w(_),endDate:w(L),timezone:"UTC",weatherResult:null,weatherLoading:!1,alertsCountry:"",alertsStartDate:w(_),alertsEndDate:w(L),alertsResult:null,alertsLoading:!1,initLoading:!0,variables:{hourly:[],daily:[],current:[]},models:[],tasks:[],backendLogs:[],frontendLogs:[],health:null},q=document.getElementById("app");function d(t){e.toast=t,e.toastTimer&&clearTimeout(e.toastTimer),e.toastTimer=window.setTimeout(()=>{e.toast="",E()},3e3),E()}function E(){const t=document.getElementById("toast-msg");if(t&&t.remove(),e.toast){const s=document.createElement("div");s.id="toast-msg",s.className="fixed bottom-4 right-4 bg-slate-800 text-white px-4 py-2 rounded shadow text-sm z-50",s.textContent=e.toast,document.body.appendChild(s)}}function f(){q.innerHTML=`
    <div class="min-h-screen flex flex-col">
      ${N()}
      ${B()}
      <main class="flex-1 max-w-6xl mx-auto w-full px-4 py-4" id="main-content">
        ${O()}
      </main>
    </div>
  `,ne()}function N(){return`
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
  `}function B(){return`
    <nav class="bg-white border-b border-slate-200 shadow-sm">
      <div class="max-w-6xl mx-auto px-4 flex gap-1">
        ${[{key:"weather",label:"🌤 天气"},{key:"alerts",label:"⚠️ 预警"},{key:"tasks",label:"📦 任务"},{key:"logs",label:"📋 日志"},{key:"health",label:"❤️ 健康"}].map(s=>{const n=e.page===s.key;return`<button data-page="${s.key}" class="px-4 py-2.5 text-sm font-medium border-b-2 transition-colors ${n?"border-primary text-primary":"border-transparent text-slate-500 hover:text-slate-700"}">${s.label}</button>`}).join("")}
      </div>
    </nav>
  `}function O(){switch(e.page){case"weather":return V();case"alerts":return Y();case"tasks":return Z();case"logs":return se();case"health":return ae()}}function V(){return e.initLoading?'<div class="text-center text-slate-500 py-20">加载中...</div>':`
    <div class="space-y-4" id="weather-container">
      ${z()}
      <div class="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div class="lg:col-span-2 bg-white rounded-lg shadow p-4">
          <div class="flex items-center justify-between mb-3">
            <span class="text-sm font-semibold text-slate-700">📊 气象变量</span>
            <div class="flex gap-2">
              ${k("hourly","Hourly")}
              ${k("daily","Daily")}
              ${k("current","Current")}
            </div>
          </div>
          ${U()}
        </div>
        <div class="bg-white rounded-lg shadow p-4 space-y-4">
          ${J()}
          ${Q()}
          ${K()}
          <button id="btn-query" class="w-full bg-primary hover:bg-primary-dark text-white py-2 rounded text-sm font-medium transition flex items-center justify-center gap-2">
            ${e.weatherLoading?'<span class="inline-block w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></span>':""}
            ${e.weatherLoading?"查询中...":"🚀 执行查询"}
          </button>
          <button id="btn-export" class="w-full bg-white border border-primary text-primary hover:bg-primary/5 py-2 rounded text-sm font-medium transition">
            📥 导出为 H5
          </button>
        </div>
      </div>
      ${T()}
    </div>
  `}function z(){return`
    <div class="bg-white rounded-lg shadow p-4">
      <div class="flex items-center gap-2 mb-3">
        <span class="text-sm font-semibold text-slate-700">📍 位置</span>
        <div class="flex bg-slate-100 rounded p-0.5">
          <button data-loc-mode="point" class="loc-mode-btn px-3 py-1 text-xs rounded ${e.locationMode==="point"?"bg-white shadow text-slate-800":"text-slate-500"}">单点</button>
          <button data-loc-mode="range" class="loc-mode-btn px-3 py-1 text-xs rounded ${e.locationMode==="range"?"bg-white shadow text-slate-800":"text-slate-500"}">范围</button>
        </div>
      </div>
      ${e.locationMode==="point"?H():W()}
    </div>
  `}function H(){return`
    <div class="flex flex-wrap gap-3">
      <div><label class="block text-[10px] text-slate-500 mb-0.5">纬度</label><input id="inp-lat" type="number" step="any" value="${e.lat}" class="border border-slate-300 rounded px-2 py-1.5 text-sm w-32 focus:ring-2 focus:ring-primary focus:outline-none" /></div>
      <div><label class="block text-[10px] text-slate-500 mb-0.5">经度</label><input id="inp-lon" type="number" step="any" value="${e.lon}" class="border border-slate-300 rounded px-2 py-1.5 text-sm w-32 focus:ring-2 focus:ring-primary focus:outline-none" /></div>
    </div>
  `}function W(){return`
    <div class="grid grid-cols-2 md:grid-cols-5 gap-3">
      <div><label class="block text-[10px] text-slate-500 mb-0.5">Lat Min</label><input id="inp-lat-min" type="number" step="any" value="${e.latMin}" class="border border-slate-300 rounded px-2 py-1.5 text-sm w-full" /></div>
      <div><label class="block text-[10px] text-slate-500 mb-0.5">Lat Max</label><input id="inp-lat-max" type="number" step="any" value="${e.latMax}" class="border border-slate-300 rounded px-2 py-1.5 text-sm w-full" /></div>
      <div><label class="block text-[10px] text-slate-500 mb-0.5">Lon Min</label><input id="inp-lon-min" type="number" step="any" value="${e.lonMin}" class="border border-slate-300 rounded px-2 py-1.5 text-sm w-full" /></div>
      <div><label class="block text-[10px] text-slate-500 mb-0.5">Lon Max</label><input id="inp-lon-max" type="number" step="any" value="${e.lonMax}" class="border border-slate-300 rounded px-2 py-1.5 text-sm w-full" /></div>
      <div><label class="block text-[10px] text-slate-500 mb-0.5">步长(°)</label><input id="inp-step" type="number" step="0.01" value="${e.step}" class="border border-slate-300 rounded px-2 py-1.5 text-sm w-full" /></div>
    </div>
  `}function k(t,s){const n=e.timeResolution===t;return`<button id="btn-res-${t}" class="res-btn text-xs px-2 py-1 rounded border ${n?"bg-primary text-white border-primary":"border-slate-300 text-slate-600"}">${s}</button>`}const G={"🌡 Temperature":["temperature_2m","apparent_temperature","dew_point_2m","soil_temperature_0cm","soil_temperature_6cm","soil_temperature_18cm","soil_temperature_54cm"],"💧 Humidity / Precipitation":["relative_humidity_2m","precipitation","rain","showers","snowfall","snow_depth","weather_code"],"💨 Wind":["wind_speed_10m","wind_speed_80m","wind_speed_120m","wind_direction_10m","wind_direction_80m","wind_direction_120m","wind_gusts_10m"],"☀️ Radiation":["shortwave_radiation","direct_radiation","diffuse_radiation","direct_normal_irradiance","global_tilted_irradiance","sunshine_duration"],"☁️ Cloud / Pressure":["cloud_cover","cloud_cover_low","cloud_cover_mid","cloud_cover_high","pressure_msl","surface_pressure"],"🌱 Soil":["soil_moisture_0_1cm","soil_moisture_1_3cm","soil_moisture_3_9cm","soil_moisture_9_27cm","soil_moisture_27_81cm","evapotranspiration","et0_fao_evapotranspiration"],"⚡ Other":["cape","lifted_index","visibility","vapour_pressure_deficit"]};function U(){const t=e.variables[e.timeResolution]||[],s=new Set;let n='<div class="space-y-3">';for(const[r,l]of Object.entries(G)){const o=l.filter(i=>t.includes(i));o.length!==0&&(o.forEach(i=>s.add(i)),n+=`
      <div>
        <div class="text-xs font-medium text-slate-500 mb-1">${r}</div>
        <div class="flex flex-wrap gap-2">
          ${o.map(i=>D(i)).join("")}
        </div>
      </div>
    `)}const a=t.filter(r=>!s.has(r));return a.length>0&&(n+=`
      <div>
        <div class="text-xs font-medium text-slate-500 mb-1">Other</div>
        <div class="flex flex-wrap gap-2">
          ${a.map(r=>D(r)).join("")}
        </div>
      </div>
    `),n+="</div>",n}function D(t){const s=e.selectedVars.has(t)?"checked":"";return`
    <label class="inline-flex items-center gap-1 px-2 py-1 rounded border border-slate-200 bg-slate-50 text-xs cursor-pointer hover:border-primary transition select-none">
      <input type="checkbox" class="var-check accent-primary" value="${t}" ${s} />
      <span>${t}</span>
    </label>
  `}function J(){return`
    <div>
      <label class="block text-xs font-medium text-slate-600 mb-1">🌍 数据产品源</label>
      <select id="sel-models" class="w-full border border-slate-300 rounded px-2 py-1.5 text-sm focus:ring-2 focus:ring-primary focus:outline-none">
        ${e.models.map(t=>`<option value="${t}" ${e.model===t?"selected":""}>${t}</option>`).join("")}
      </select>
    </div>
  `}function Q(){return`
    <div>
      <label class="block text-xs font-medium text-slate-600 mb-1">📅 时间范围</label>
      <div class="grid grid-cols-2 gap-2">
        <div>
          <label class="block text-[10px] text-slate-500 mb-0.5">开始日期</label>
          <input id="inp-start-date" type="date" value="${e.startDate}" class="w-full border border-slate-300 rounded px-2 py-1.5 text-sm" />
        </div>
        <div>
          <label class="block text-[10px] text-slate-500 mb-0.5">结束日期</label>
          <input id="inp-end-date" type="date" value="${e.endDate}" class="w-full border border-slate-300 rounded px-2 py-1.5 text-sm" />
        </div>
      </div>
      <div class="text-[10px] text-slate-400 mt-1">单日查询请将开始和结束设为同一天</div>
    </div>
  `}function K(){return`
    <div>
      <label class="block text-xs font-medium text-slate-600 mb-1">🕐 时区</label>
      <input id="inp-timezone" type="text" value="${e.timezone}" class="w-full border border-slate-300 rounded px-2 py-1.5 text-sm" />
    </div>
  `}function T(){if(!e.weatherResult)return"";const t=e.weatherResult.metadata||{},s=e.weatherResult.data||{},n=Object.values(s).some(a=>a&&Array.isArray(a.latitudes)&&Array.isArray(a.longitudes));return`
    <div class="bg-white rounded-lg shadow p-4" id="weather-result-panel">
      <div class="flex items-center justify-between mb-2">
        <span class="text-sm font-semibold text-slate-700">📋 查询结果</span>
        <span class="text-[10px] text-slate-400">${t.request_id||""} | ${t.latency_ms||0}ms | 缓存:${t.cached?"是":"否"}</span>
      </div>
      ${n?X(s):R(s)}
    </div>
  `}function R(t){return`
    <div class="text-xs font-mono bg-slate-50 rounded p-3 overflow-auto max-h-96">
      <pre>${JSON.stringify(t,null,2)}</pre>
    </div>
  `}function X(t){var n;const s=Object.values(t).find(a=>a&&Array.isArray(a.latitudes));return s?`
    <div class="space-y-2">
      <div class="text-sm text-slate-600">
        网格: ${s.latitudes.length} × ${s.longitudes.length} 点 | 时间步: ${((n=s.time)==null?void 0:n.length)||0}
      </div>
      <div class="text-xs font-mono bg-slate-50 rounded p-3 overflow-auto max-h-96">
        <pre>${JSON.stringify({latitudes:s.latitudes,longitudes:s.longitudes,time:s.time},null,2)}</pre>
      </div>
    </div>
  `:R(t)}function Y(){return`
    <div class="space-y-4" id="alerts-container">
      <div class="bg-white rounded-lg shadow p-4">
        <div class="flex items-center gap-2 mb-3">
          <span class="text-sm font-semibold text-slate-700">⚠️ 气象预警查询</span>
        </div>
        <div class="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div>
            <label class="block text-xs font-medium text-slate-600 mb-1">国家代码（可选）</label>
            <input id="inp-alerts-country" type="text" placeholder="如 CN, DE, FR... 留空查询全区域" value="${e.alertsCountry}" class="w-full border border-slate-300 rounded px-2 py-1.5 text-sm" />
            <div class="text-[10px] text-slate-400 mt-0.5">留空将查询所有有预警的欧洲区域</div>
          </div>
          <div>
            <label class="block text-xs font-medium text-slate-600 mb-1">开始日期</label>
            <input id="inp-alerts-start" type="date" value="${e.alertsStartDate}" class="w-full border border-slate-300 rounded px-2 py-1.5 text-sm" />
          </div>
          <div>
            <label class="block text-xs font-medium text-slate-600 mb-1">结束日期</label>
            <input id="inp-alerts-end" type="date" value="${e.alertsEndDate}" class="w-full border border-slate-300 rounded px-2 py-1.5 text-sm" />
          </div>
        </div>
        <button id="btn-alerts-query" class="mt-3 w-full bg-amber-600 hover:bg-amber-700 text-white py-2 rounded text-sm font-medium transition flex items-center justify-center gap-2">
          ${e.alertsLoading?'<span class="inline-block w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></span>':""}
          ${e.alertsLoading?"查询中...":"🔍 查询预警"}
        </button>
      </div>
      ${C()}
    </div>
  `}function C(){var r;if(!e.alertsResult)return"";const t=e.alertsResult.data||{},s=t.alerts||[],n=t.active_countries!==void 0;let a='<div class="bg-white rounded-lg shadow p-4 space-y-4" id="alerts-result-panel">';if(n){a+=`
      <div class="flex items-center gap-4 text-sm">
        <div class="bg-primary/10 text-primary px-3 py-1.5 rounded">
          <span class="font-semibold">${t.active_count||0}</span> 个区域有预警
        </div>
        <div class="text-slate-500">
          共扫描 ${t.total_countries_checked||0} 个国家/地区，发现 ${t.total_alerts||0} 条预警
        </div>
      </div>
    `;const l=t.country_details||{},o=Object.entries(l);if(o.length>0){a+='<div class="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-2">';for(const[i,m]of o){const u={red:"bg-red-100 text-red-700",orange:"bg-orange-100 text-orange-700",yellow:"bg-yellow-100 text-yellow-700",green:"bg-green-100 text-green-700"},x=m.severities||{},y=((r=Object.entries(x).sort(($,F)=>F[1]-$[1])[0])==null?void 0:r[0])||"unknown",v=u[y]||"bg-slate-100 text-slate-600";a+=`
          <div class="${v} rounded px-2 py-1.5 text-center text-xs cursor-pointer hover:opacity-80 transition" data-filter-country="${i}">
            <div class="font-bold">${i}</div>
            <div>${m.count} 条预警</div>
          </div>
        `}a+="</div>"}}else a+=`
      <div class="text-sm text-slate-600">
        国家: ${t.country||"-"} | 时间范围: ${t.start_date||"-"} ~ ${t.end_date||"-"} | 共 ${t.count||0} 条预警
      </div>
    `;return s.length>0?a+=`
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
            ${s.map(l=>{var i,m,u;const o=l.severity==="red"?"bg-red-50 text-red-700":l.severity==="orange"?"bg-orange-50 text-orange-700":l.severity==="yellow"?"bg-yellow-50 text-yellow-700":"bg-slate-50 text-slate-600";return`
                <tr class="border-b border-slate-50 hover:bg-slate-50">
                  <td class="py-1.5 px-2 font-medium">${((u=(m=(i=l.area)==null?void 0:i.split(","))==null?void 0:m.pop())==null?void 0:u.trim())||"-"}</td>
                  <td class="py-1.5 px-2 text-slate-500">${l.area||"-"}</td>
                  <td class="py-1.5 px-2">${l.event||"-"}</td>
                  <td class="py-1.5 px-2"><span class="text-[10px] px-1.5 py-0.5 rounded ${o}">${l.severity||"unknown"}</span></td>
                  <td class="py-1.5 px-2 text-slate-500">${l.effective?new Date(l.effective).toLocaleString():"-"}</td>
                  <td class="py-1.5 px-2 truncate max-w-xs" title="${l.headline||""}">${l.headline||"-"}</td>
                </tr>
              `}).join("")}
          </tbody>
        </table>
      </div>
    `:a+='<div class="text-sm text-slate-500 text-center py-4">暂无预警数据</div>',a+="</div>",a}function Z(){const t=e.tasks;return`
    <div class="bg-white rounded-lg shadow p-4">
      <div class="flex items-center justify-between mb-4">
        <h2 class="text-lg font-semibold">📦 导出任务</h2>
        <button id="btn-refresh-tasks" class="text-xs bg-slate-100 hover:bg-slate-200 px-3 py-1.5 rounded transition">刷新</button>
      </div>
      ${t.length===0?'<div class="text-sm text-slate-500 py-8 text-center">暂无导出任务</div>':ee(t)}
    </div>
  `}function ee(t){return`
    <table class="w-full text-left text-sm">
      <thead><tr class="text-xs text-slate-500 border-b border-slate-200">
        <th class="py-2 px-2">Task ID</th><th class="py-2 px-2">Type</th><th class="py-2 px-2">Status</th>
        <th class="py-2 px-2">Records</th><th class="py-2 px-2">Created</th><th class="py-2 px-2">Action</th>
      </tr></thead>
      <tbody>
        ${t.map(s=>`
          <tr class="border-b border-slate-100 hover:bg-slate-50">
            <td class="py-2 px-2 font-mono text-xs">${s.task_id.slice(0,8)}...</td>
            <td class="py-2 px-2">${s.task_type}</td>
            <td class="py-2 px-2"><span class="text-xs px-1.5 py-0.5 rounded ${te(s.status)}">${s.status}</span></td>
            <td class="py-2 px-2">${s.record_count||0}</td>
            <td class="py-2 px-2 text-xs text-slate-500">${new Date((s.created_at||0)*1e3).toLocaleString()}</td>
            <td class="py-2 px-2">
              ${s.status==="completed"&&s.h5_path?`<a href="/export/download/${s.task_id}" class="text-primary text-xs hover:underline" download>下载</a>`:"-"}
            </td>
          </tr>
        `).join("")}
      </tbody>
    </table>
  `}function te(t){return t==="completed"?"bg-success/10 text-success":t==="failed"?"bg-danger/10 text-danger":t==="running"?"bg-primary/10 text-primary":"bg-slate-100 text-slate-600"}function se(){return`
    <div class="space-y-4">
      <div class="bg-white rounded-lg shadow p-4">
        <h2 class="text-lg font-semibold mb-3">📋 后端请求日志</h2>
        ${S(e.backendLogs)}
      </div>
      <div class="bg-white rounded-lg shadow p-4">
        <h2 class="text-lg font-semibold mb-3">🖥️ 前端操作日志</h2>
        ${S(e.frontendLogs)}
      </div>
    </div>
  `}function S(t){return t.length===0?'<div class="text-sm text-slate-500 py-4 text-center">暂无日志</div>':`
    <div class="overflow-auto max-h-80">
      <table class="w-full text-left text-xs">
        <thead><tr class="text-slate-500 border-b border-slate-200">
          <th class="py-1.5 px-2">Time</th><th class="py-1.5 px-2">Action/Endpoint</th><th class="py-1.5 px-2">Status</th><th class="py-1.5 px-2">Latency</th><th class="py-1.5 px-2">Details</th>
        </tr></thead>
        <tbody>
          ${t.map(s=>`
            <tr class="border-b border-slate-50 hover:bg-slate-50">
              <td class="py-1.5 px-2 text-slate-500">${new Date((s.created_at||Date.now()/1e3)*1e3).toLocaleString()}</td>
              <td class="py-1.5 px-2">${s.endpoint||s.action||"-"}</td>
              <td class="py-1.5 px-2">${s.status_code!=null?s.status_code:s.status||"-"}</td>
              <td class="py-1.5 px-2">${s.latency_ms!=null?s.latency_ms+"ms":"-"}</td>
              <td class="py-1.5 px-2 text-slate-400 truncate max-w-xs">${s.params||s.message||"-"}</td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    </div>
  `}function ae(){const t=e.health;if(!t)return`
      <div class="bg-white rounded-lg shadow p-6 text-center">
        <div class="text-slate-500 mb-3">点击刷新查看服务健康状态</div>
        <button id="btn-refresh-health" class="bg-primary hover:bg-primary-dark text-white px-4 py-2 rounded text-sm font-medium transition">刷新</button>
      </div>
    `;const s=t.data||{};return`
    <div class="bg-white rounded-lg shadow p-6 space-y-4">
      <div class="flex items-center justify-between">
        <h2 class="text-lg font-semibold">❤️ 服务健康状态</h2>
        <button id="btn-refresh-health" class="text-xs bg-slate-100 hover:bg-slate-200 px-3 py-1.5 rounded transition">刷新</button>
      </div>
      <div class="flex items-center gap-3">
        <span class="text-sm font-medium">整体状态:</span>
        <span class="text-xs px-2 py-0.5 rounded ${s.status==="up"?"bg-success text-white":s.status==="degraded"?"bg-warning text-white":"bg-danger text-white"}">${s.status}</span>
        <span class="text-xs text-slate-500">运行 ${s.uptime_seconds}s | v${s.version}</span>
      </div>
      <div class="space-y-2">
        ${(s.services||[]).map(n=>`
          <div class="flex items-center justify-between border border-slate-100 rounded p-3">
            <div>
              <div class="text-sm font-medium">${n.source}</div>
              <div class="text-xs text-slate-500">${n.error||`响应 ${n.response_time_ms||"-"} ms`}</div>
            </div>
            <span class="text-xs px-2 py-0.5 rounded ${n.status==="up"?"bg-success text-white":"bg-danger text-white"}">${n.status}</span>
          </div>
        `).join("")}
      </div>
    </div>
  `}function ne(){document.querySelectorAll("[data-page]").forEach(t=>{t.addEventListener("click",s=>{e.page=s.currentTarget.dataset.page,h("switch_page",{page:e.page}),f(),e.page==="tasks"&&A(),e.page==="logs"&&pe(),e.page==="health"&&I()})}),e.page==="weather"?re():e.page==="alerts"?le():oe()}function re(){document.querySelectorAll(".loc-mode-btn").forEach(a=>{a.addEventListener("click",r=>{e.locationMode=r.currentTarget.dataset.locMode,f()})}),document.querySelectorAll(".res-btn").forEach(a=>{a.addEventListener("click",r=>{const l=r.currentTarget.id.replace("btn-res-","");e.timeResolution=l;const o=new Set(e.variables[l]||[]);e.selectedVars.forEach(i=>{o.has(i)||e.selectedVars.delete(i)}),f()})}),document.querySelectorAll(".var-check").forEach(a=>{a.addEventListener("change",r=>{const l=r.target;l.checked?e.selectedVars.add(l.value):e.selectedVars.delete(l.value)})}),c("inp-lat",a=>e.lat=a),c("inp-lon",a=>e.lon=a),c("inp-lat-min",a=>e.latMin=a),c("inp-lat-max",a=>e.latMax=a),c("inp-lon-min",a=>e.lonMin=a),c("inp-lon-max",a=>e.lonMax=a),c("inp-step",a=>e.step=a),c("inp-start-date",a=>e.startDate=a),c("inp-end-date",a=>e.endDate=a),c("inp-timezone",a=>e.timezone=a);const t=document.getElementById("sel-models");t&&t.addEventListener("change",()=>{e.model=t.value});const s=document.getElementById("btn-query");s&&s.addEventListener("click",async()=>{if(e.selectedVars.size===0){d("请至少选择一个气象变量");return}if(!e.startDate||!e.endDate){d("请填写完整的日期范围");return}const a=Array.from(e.selectedVars),r=[e.model],l=e.timezone,o=performance.now();e.weatherLoading=!0,j();try{let i={variables:a,time_resolution:e.timeResolution,models:r,start_date:e.startDate,end_date:e.endDate,timezone:l};if(e.locationMode==="point"){const u=parseFloat(e.lat),x=parseFloat(e.lon);if(isNaN(u)||isNaN(x)){d("请输入有效的经纬度");return}i.coordinates={latitude:u,longitude:x}}else{const u=parseFloat(e.latMin),x=parseFloat(e.latMax),y=parseFloat(e.lonMin),v=parseFloat(e.lonMax),$=parseFloat(e.step);if([u,x,y,v].some(isNaN)){d("请输入有效的范围");return}i.bbox={lat_min:u,lat_max:x,lon_min:y,lon_max:v,step:$}}const m=await p.forecast(i);e.weatherResult=m,h("weather_query",{mode:e.locationMode,variables:a,models:r},Math.round(performance.now()-o),"ok")}catch(i){d("查询失败: "+i.message),h("weather_query",{mode:e.locationMode,variables:a},Math.round(performance.now()-o),"error",i.message)}finally{e.weatherLoading=!1,ie()}});const n=document.getElementById("btn-export");n&&n.addEventListener("click",async()=>{if(e.selectedVars.size===0){d("请至少选择一个气象变量");return}if(!e.startDate||!e.endDate){d("请填写完整的日期范围");return}const a=Array.from(e.selectedVars),r=[e.model];let l={variables:a,time_resolution:e.timeResolution,models:r,start_date:e.startDate,end_date:e.endDate,timezone:e.timezone};if(e.locationMode==="point"){const o=parseFloat(e.lat),i=parseFloat(e.lon);if(isNaN(o)||isNaN(i)){d("请输入有效的经纬度");return}l.coordinates={latitude:o,longitude:i}}else{const o=parseFloat(e.latMin),i=parseFloat(e.latMax),m=parseFloat(e.lonMin),u=parseFloat(e.lonMax),x=parseFloat(e.step);l.bbox={lat_min:o,lat_max:i,lon_min:m,lon_max:u,step:x}}try{const o=await p.exportWeather({task_type:"weather",params:l});d("导出任务已创建: "+o.data.task_id),h("export",{mode:e.locationMode,variables:a},void 0,"ok")}catch(o){d("导出失败: "+o.message),h("export",{mode:e.locationMode},void 0,"error",o.message)}})}function le(){c("inp-alerts-country",s=>e.alertsCountry=s.toUpperCase()),c("inp-alerts-start",s=>e.alertsStartDate=s),c("inp-alerts-end",s=>e.alertsEndDate=s);const t=document.getElementById("btn-alerts-query");t&&t.addEventListener("click",async()=>{const s=performance.now();e.alertsLoading=!0,P();try{let n;const a=e.alertsCountry.trim();a?n=await p.alertHistory(a,e.alertsStartDate,e.alertsEndDate):n=await p.alertsGlobal({start_date:e.alertsStartDate,end_date:e.alertsEndDate}),e.alertsResult=n,h("alerts_query",{country:a||"global",start_date:e.alertsStartDate,end_date:e.alertsEndDate},Math.round(performance.now()-s),"ok")}catch(n){d("查询失败: "+n.message),h("alerts_query",{country:e.alertsCountry||"global"},Math.round(performance.now()-s),"error",n.message)}finally{e.alertsLoading=!1,de()}})}function oe(){const t=document.getElementById("btn-refresh-tasks");t&&t.addEventListener("click",A);const s=document.getElementById("btn-refresh-health");s&&s.addEventListener("click",I)}function c(t,s){const n=document.getElementById(t);n&&n.addEventListener("input",()=>s(n.value))}function j(){const t=document.getElementById("btn-query");t&&(t.innerHTML=e.weatherLoading?'<span class="inline-block w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></span> 查询中...':"🚀 执行查询")}function ie(){const t=document.getElementById("weather-container");if(!t)return;const s=document.getElementById("weather-result-panel");s&&s.remove();const n=T();if(n){const a=document.createElement("div");a.innerHTML=n,t.appendChild(a.firstElementChild)}j()}function P(){const t=document.getElementById("btn-alerts-query");t&&(t.innerHTML=e.alertsLoading?'<span class="inline-block w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></span> 查询中...':"🔍 查询预警")}function de(){const t=document.getElementById("alerts-container");if(!t)return;const s=document.getElementById("alerts-result-panel");s&&s.remove();const n=C();if(n){const a=document.createElement("div");a.innerHTML=n,t.appendChild(a.firstElementChild)}P()}async function ce(){try{const t=await p.listVariables();e.variables=t.data}catch(t){console.error("Failed to load variables",t)}}async function ue(){try{const t=await p.listModels();e.models=t.data.models}catch(t){console.error("Failed to load models",t)}}async function A(){try{const t=await p.listTasks(50);e.tasks=t.data,f()}catch(t){d("加载任务失败: "+t.message)}}async function pe(){try{const[t,s]=await Promise.all([p.getBackendLogs(50),p.getFrontendLogs(50)]);e.backendLogs=t.data,e.frontendLogs=s.data,f()}catch(t){d("加载日志失败: "+t.message)}}async function I(){try{const t=await p.health();e.health=t,f()}catch(t){d("健康检查失败: "+t.message)}}async function me(){f(),await Promise.all([ce(),ue()]),e.initLoading=!1,f()}me();
