const BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

// Kept for this browser tab only.
const PASSWORD_KEY = "qa-boomi-password";

export const session = {
  hasPassword: () => Boolean(sessionStorage.getItem(PASSWORD_KEY)),
  setPassword: (password) => sessionStorage.setItem(PASSWORD_KEY, password),
  clear: () => sessionStorage.removeItem(PASSWORD_KEY),
  // Set by AuthGate; called when the server rejects or requires a password.
  onUnauthorized: () => {},
};

async function send(path, options = {}) {
  const password = sessionStorage.getItem(PASSWORD_KEY);
  const res = await fetch(`${BASE_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(password ? { Authorization: `Bearer ${password}` } : {}),
    },
  });
  if (res.status === 401) {
    session.clear();
    session.onUnauthorized();
    throw new Error("Please sign in.");
  }
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`${options.method || "GET"} ${path} failed (${res.status}): ${text}`);
  }
  return res;
}

async function request(path, options) {
  const res = await send(path, options);
  if (res.status === 204) return null;
  const contentType = res.headers.get("content-type") || "";
  return contentType.includes("application/json") ? res.json() : res.text();
}

export const api = {
  checkAccess: () => request("/auth/check"),

  // Environments
  listEnvironments: () => request("/environments"),
  createEnvironment: (body) => request("/environments", { method: "POST", body: JSON.stringify(body) }),
  updateEnvironment: (id, body) => request(`/environments/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  deleteEnvironment: (id) => request(`/environments/${id}`, { method: "DELETE" }),
  testConnection: (id) => request(`/environments/${id}/test-connection`, { method: "POST" }),

  // Test Suites
  listSuites: () => request("/test-suites"),
  getSuite: (id) => request(`/test-suites/${id}`),
  createSuite: (body) => request("/test-suites", { method: "POST", body: JSON.stringify(body) }),
  updateSuite: (id, body) => request(`/test-suites/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  deleteSuite: (id) => request(`/test-suites/${id}`, { method: "DELETE" }),
  runSuite: (id) => request(`/test-suites/${id}/run`, { method: "POST" }),

  // Test Cases
  createTestCase: (suiteId, body) =>
    request(`/test-suites/${suiteId}/test-cases`, { method: "POST", body: JSON.stringify(body) }),
  updateTestCase: (suiteId, caseId, body) =>
    request(`/test-suites/${suiteId}/test-cases/${caseId}`, { method: "PUT", body: JSON.stringify(body) }),
  deleteTestCase: (suiteId, caseId) =>
    request(`/test-suites/${suiteId}/test-cases/${caseId}`, { method: "DELETE" }),

  // Test Runs
  listRuns: (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/test-runs${qs ? `?${qs}` : ""}`);
  },
  getRun: (id) => request(`/test-runs/${id}`),
  // Fetched rather than linked to, because a plain link can't send the password.
  downloadRunCsv: async (id) => {
    const res = await send(`/test-runs/${id}/export.csv`);
    const url = URL.createObjectURL(await res.blob());
    const link = document.createElement("a");
    link.href = url;
    link.download = `run_${id}.csv`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  },

  // Executions
  listExecutions: (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/executions${qs ? `?${qs}` : ""}`);
  },
  syncExecutions: (environmentId) =>
    request(`/executions/sync?environment_id=${environmentId}`, { method: "POST" }),

  // Schedules
  listSchedules: () => request("/schedules"),
  createSchedule: (body) => request("/schedules", { method: "POST", body: JSON.stringify(body) }),
  updateSchedule: (id, body) => request(`/schedules/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  deleteSchedule: (id) => request(`/schedules/${id}`, { method: "DELETE" }),

  // Dashboard
  dashboardSummary: () => request("/dashboard/summary"),
  dashboardTrend: (days = 14) => request(`/dashboard/trend?days=${days}`),
};
