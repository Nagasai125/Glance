const API_BASE = 'http://localhost:8000/api';

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const isGet = !options.method || options.method === 'GET';
  const config: RequestInit = {
    cache: isGet ? 'no-store' : 'default',
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  };
  const res = await fetch(`${API_BASE}${path}`, config);
  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || 'Request failed');
  }
  return res.json();
}

export const api = {
  // Health
  health: () => request<any>('/health'),

  // Schema
  listDatabases: () => request<any[]>('/schema/databases'),
  getSchema: (dbId: string) => request<any>(`/schema/databases/${dbId}`),
  getSampleData: (dbId: string, tableName: string) => request<any>(`/schema/databases/${dbId}/sample-data/${tableName}`),

  // Query
  generateSQL: (data: { question: string; db_id: string; evidence?: string; difficulty?: string }) =>
    request<any>('/query/', { method: 'POST', body: JSON.stringify(data) }),
  executeSQL: (data: { sql: string; db_id: string }) =>
    request<any>('/query/execute-sql', { method: 'POST', body: JSON.stringify(data) }),

  // Orchestrator (Dashboard creation)
  orchestrate: (data: { query: string; db_id: string }) =>
    request<any>('/orchestrate/', { method: 'POST', body: JSON.stringify(data) }),
  getStaticDashboard: (dbId: string) => request<any>(`/boards/static/${dbId}`),
  getPersonaDashboard: (dbId: string, table: string, persona: string) => 
    request<any>(`/boards/persona?db_id=${dbId}&table_name=${table}&persona=${persona}`),
  getJSXPersonaDashboard: (dbId: string, table: string, persona: string) => 
    request<any>(`/boards/jsx-persona?db_id=${dbId}&table_name=${table}&persona=${persona}`),

  // Evaluation
  startEvaluation: (data: any) => request<any>('/evaluate/start', { method: 'POST', body: JSON.stringify(data) }),
  pauseEvaluation: () => request<any>('/evaluate/pause', { method: 'POST' }),
  resumeEvaluation: () => request<any>('/evaluate/resume', { method: 'POST' }),
  cancelEvaluation: () => request<any>('/evaluate/cancel', { method: 'POST' }),
  clearEvalError: () => request<any>('/evaluate/clear-error', { method: 'POST' }),
  resetEvaluation: () => request<any>('/evaluate/reset', { method: 'POST' }),
  getEvalProgress: () => request<any>(`/evaluate/progress?_t=${Date.now()}`),
  getLatestResult: () => request<any>(`/evaluate/latest-result?_t=${Date.now()}`),
  getEvalResults: () => request<any>(`/evaluate/results?_t=${Date.now()}`),
  getEvalResult: (runId: string) => request<any>(`/evaluate/results/${runId}?_t=${Date.now()}`),
  clearEvalHistory: () => request<any>('/evaluate/history', { method: 'DELETE' }),
  deleteEvalRun: (runId: string) => request<any>(`/evaluate/results/${runId}`, { method: 'DELETE' }),
  getAuditLog: (sinceIndex = 0) => request<any>(`/evaluate/audit?since_index=${sinceIndex}&_t=${Date.now()}`),

  // Config
  getConfig: () => request<any>('/config/'),
  getProviders: () => request<any>('/config/providers'),
  getModels: (provider: string) => request<any>(`/config/models/${provider}`),
  updateConfig: (data: any) => request<any>('/config/', { method: 'PUT', body: JSON.stringify(data) }),
  testConnection: () => request<any>('/config/test-connection', { method: 'POST' }),

  // Insights (PRISM)
  processSource: (data: any) => request<any>('/insights/process_source', { method: 'POST', body: JSON.stringify(data) }),
  invokeInsights: (data: any) => request<any>('/insights/invoke', { method: 'POST', body: JSON.stringify(data) }),
  exportReport: (data: any) => request<any>('/insights/export_report', { method: 'POST', body: JSON.stringify(data) }),

  // Modeling (PRISM)
  startModeling: (data: any) => request<any>('/modeling/start', { method: 'POST', body: JSON.stringify(data) }),

  // Logs
  listRuns: () => request<any>('/logs/runs'),
  getRunDetail: (runId: string) => request<any>(`/logs/runs/${runId}`),
};
