const BASE = "/api/v1";

async function request(path, options = {}) {
  const response = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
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
    throw new Error(message);
  }
  return data;
}

export const api = {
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
};
