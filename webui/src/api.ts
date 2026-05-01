const BASE = "";

export interface ApiResponse<T> {
  code: string;
  message: string;
  data: T;
  metadata: {
    request_id: string;
    timestamp: string;
    source: string;
    latency_ms: number;
    cached: boolean;
  };
}

async function get<T>(path: string, params?: Record<string, any>): Promise<ApiResponse<T>> {
  const qs = params ? "?" + new URLSearchParams(params).toString() : "";
  const res = await fetch(`${BASE}${path}${qs}`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

async function post<T>(path: string, body: any, params?: Record<string, any>): Promise<ApiResponse<T>> {
  const qs = params ? "?" + new URLSearchParams(params).toString() : "";
  const res = await fetch(`${BASE}${path}${qs}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

export async function logFrontend(action: string, params?: any, duration?: number, status = "ok", message?: string) {
  try {
    await post("/logs/frontend", { action, params, duration_ms: duration, status, message });
  } catch {
    // ignore
  }
}

export const api = {
  current: (lat: number, lon: number) => get<any>("/weather/current", { latitude: lat, longitude: lon }),
  alerts: (country: string) => get<any>("/alerts", { country }),
  alertHistory: (country: string, start_date: string, end_date: string) =>
    post<any>("/alerts/history", null, { country, start_date, end_date }),
  alertsGlobal: (body: { start_date?: string; end_date?: string }) => post<any>("/alerts/global", body),
  health: () => get<any>("/health"),

  // v2.0 统一预报入口
  forecast: (body: any) => post<any>("/forecast", body),
  listVariables: () => get<{ hourly: string[]; daily: string[]; current: string[] }>("/forecast/variables"),
  listModels: () => get<{ models: string[] }>("/forecast/models"),

  exportWeather: (body: any) => post<any>("/export/weather", body),
  exportAlerts: (body: any) => post<any>("/export/alerts", body),
  listTasks: (limit = 50) => get<any[]>("/export/tasks", { limit }),
  downloadTask: (taskId: string) => `${BASE}/export/download/${taskId}`,

  getBackendLogs: (limit = 100) => get<any[]>("/logs/backend", { limit }),
  getFrontendLogs: (limit = 100) => get<any[]>("/logs/frontend", { limit }),
};
