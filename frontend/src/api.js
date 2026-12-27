const BASE = "/api/v1";

let authToken = null;
let refreshToken = null;

export function setAuthTokens(access, refresh = null) {
  authToken = access;
  refreshToken = refresh;
}

async function rawFetch(path, options = {}) {
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };
  if (authToken) {
    headers.Authorization = `Bearer ${authToken}`;
  }
  return fetch(`${BASE}${path}`, { ...options, headers });
}

async function request(path, options = {}, allowRetry = true) {
  let response = await rawFetch(path, options);

  if (response.status === 401 && allowRetry && refreshToken && !path.startsWith("/auth/")) {
    const refreshRes = await fetch(`${BASE}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
    if (refreshRes.ok) {
      const tokens = await refreshRes.json();
      setAuthTokens(tokens.access_token, tokens.refresh_token);
      response = await rawFetch(path, options);
    } else {
      setAuthTokens(null, null);
    }
  }

  const text = await response.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = { detail: text || "Respuesta no válida del servidor" };
  }

  if (!response.ok) {
    const message =
      (data && (data.detail || data.message)) ||
      `Error HTTP ${response.status}`;
    const err = new Error(message);
    err.status = response.status;
    throw err;
  }
  return data;
}

export const api = {
  login: (username, password) =>
    request("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }, false),
  logout: () =>
    refreshToken
      ? request("/auth/logout", {
          method: "POST",
          body: JSON.stringify({ refresh_token: refreshToken }),
        }, false)
      : Promise.resolve(),
  getHealth: () => request("/health"),
  getControllerStatus: () => request("/controller/status"),
  getTopology: () => request("/topology"),
  getNodes: () => request("/nodes"),
  getFlows: () => request("/flows"),
  getPolicies: () => request("/policies"),
  createPolicy: (payload) =>
    request("/policies", { method: "POST", body: JSON.stringify(payload) }),
  deletePolicy: (id) => request(`/policies/${id}`, { method: "DELETE" }),
  resetPolicies: () => request("/policies/reset", { method: "POST" }),
  getEvents: (limit = 50) => request(`/events?limit=${limit}`),
  getAudit: (limit = 100) => request(`/audit?limit=${limit}`),
  getUsers: () => request("/users"),
  createUser: (payload) =>
    request("/users", { method: "POST", body: JSON.stringify(payload) }),
  updateUser: (username, payload) =>
    request(`/users/${encodeURIComponent(username)}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteUser: (username) =>
    request(`/users/${encodeURIComponent(username)}`, { method: "DELETE" }),
  getAnomalies: () => request("/anomalies"),
  scanAnomalies: () => request("/anomalies/scan", { method: "POST" }),
  approveAnomaly: (id) => request(`/anomalies/${id}/approve`, { method: "POST" }),
  dismissAnomaly: (id) => request(`/anomalies/${id}/dismiss`, { method: "POST" }),
};
