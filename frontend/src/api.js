const BASE = "/api/v1";

let authToken = null;

export function setAuthToken(token) {
  authToken = token;
}

async function request(path, options = {}) {
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };
  if (authToken) {
    headers.Authorization = `Bearer ${authToken}`;
  }

  const response = await fetch(`${BASE}${path}`, {
    ...options,
    headers,
  });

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
    }),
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
};
