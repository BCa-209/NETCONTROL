import React, { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import TopologyView from "./components/TopologyView";

const INITIAL_FORM = {
  name: "",
  dpid: 1,
  src_ip: "10.0.0.1",
  dst_ip: "10.0.0.2",
  action: "deny",
  priority: 200,
  protocol: "icmp",
};

export default function App() {
  const [user, setUser] = useState(null);
  const [loginUser, setLoginUser] = useState("admin");
  const [loginRole, setLoginRole] = useState("administrador");
  const [tab, setTab] = useState("resumen");
  const [autoRefresh, setAutoRefresh] = useState(true);

  const [controllerStatus, setControllerStatus] = useState(null);
  const [topology, setTopology] = useState(null);
  const [nodes, setNodes] = useState(null);
  const [flows, setFlows] = useState(null);
  const [policies, setPolicies] = useState([]);
  const [events, setEvents] = useState([]);

  const [form, setForm] = useState(INITIAL_FORM);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState(null);

  const loadAll = useCallback(async () => {
    try {
      const [ctrlRes, topoRes, nodesRes, flowsRes, polRes, evRes] =
        await Promise.allSettled([
          api.getControllerStatus(),
          api.getTopology(),
          api.getNodes(),
          api.getFlows(),
          api.getPolicies(),
          api.getEvents(50),
        ]);

      if (ctrlRes.status === "fulfilled") setControllerStatus(ctrlRes.value);
      else setControllerStatus({ status: "disconnected", error: ctrlRes.reason?.message });

      if (topoRes.status === "fulfilled") setTopology(topoRes.value);
      if (nodesRes.status === "fulfilled") setNodes(nodesRes.value);
      if (flowsRes.status === "fulfilled") setFlows(flowsRes.value);
      if (polRes.status === "fulfilled") setPolicies(polRes.value.policies || []);
      if (evRes.status === "fulfilled") setEvents(evRes.value.events || []);
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    }
  }, []);

  useEffect(() => {
    if (!user) return;
    loadAll();
  }, [user, loadAll]);

  useEffect(() => {
    if (!user || !autoRefresh) return undefined;
    const id = setInterval(loadAll, 5000);
    return () => clearInterval(id);
  }, [user, autoRefresh, loadAll]);

  const handleLogin = (e) => {
    e.preventDefault();
    if (!loginUser.trim()) return;
    setUser({ username: loginUser.trim(), role: loginRole });
    setFeedback(null);
  };

  const handleCreatePolicy = async (e) => {
    e.preventDefault();
    setBusy(true);
    setFeedback(null);
    try {
      const created = await api.createPolicy({
        ...form,
        dpid: Number(form.dpid),
        priority: Number(form.priority),
      });
      setFeedback({
        type: "success",
        text: `Política "${created.name}" instalada y verificada en el switch (cookie ${created.cookie}).`,
      });
      setForm(INITIAL_FORM);
      await loadAll();
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    } finally {
      setBusy(false);
    }
  };

  const handleDeletePolicy = async (id, name) => {
    setBusy(true);
    setFeedback(null);
    try {
      await api.deletePolicy(id);
      setFeedback({
        type: "success",
        text: `Política "${name}" eliminada y verificada en el plano de datos.`,
      });
      await loadAll();
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    } finally {
      setBusy(false);
    }
  };

  const handleResetPolicies = async () => {
    setBusy(true);
    setFeedback(null);
    try {
      const res = await api.resetPolicies();
      setFeedback({
        type: "success",
        text: `Estado inicial restaurado (${res.removed_count} políticas eliminadas).`,
      });
      await loadAll();
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    } finally {
      setBusy(false);
    }
  };

  if (!user) {
    return (
      <div className="login-page">
        <form className="login-card" onSubmit={handleLogin}>
          <h1>NETCONTROL</h1>
          <p className="muted">Plataforma de administración SDN (OpenFlow 1.3)</p>
          <label>
            Usuario
            <input
              type="text"
              value={loginUser}
              onChange={(e) => setLoginUser(e.target.value)}
              required
            />
          </label>
          <label>
            Rol de sesión (Etapa 6)
            <select value={loginRole} onChange={(e) => setLoginRole(e.target.value)}>
              <option value="administrador">Administrador</option>
              <option value="observador">Observador</option>
            </select>
          </label>
          <button type="submit" className="btn-primary">
            Ingresar al panel
          </button>
        </form>
      </div>
    );
  }

  const isAdmin = user.role === "administrador";
  const isConnected = controllerStatus?.status === "connected";

  return (
    <div className="app-shell">
      <header className="topbar">
        <div>
          <strong>NETCONTROL</strong>
          <span className={`pill ${isConnected ? "pill-ok" : "pill-err"}`}>
            {isConnected
              ? `Ryu conectado (${controllerStatus.switches_count} switch)`
              : "Ryu desconectado"}
          </span>
        </div>

        <nav className="tabs">
          <button className={tab === "resumen" ? "active" : ""} onClick={() => setTab("resumen")}>
            Resumen
          </button>
          <button className={tab === "topologia" ? "active" : ""} onClick={() => setTab("topologia")}>
            Topología e Inventario
          </button>
          <button className={tab === "politicas" ? "active" : ""} onClick={() => setTab("politicas")}>
            Políticas ({policies.length})
          </button>
          <button className={tab === "eventos" ? "active" : ""} onClick={() => setTab("eventos")}>
            Eventos ({events.length})
          </button>
        </nav>

        <div className="topbar-actions">
          <label className="toggle">
            <input
              type="checkbox"
              checked={autoRefresh}
              onChange={(e) => setAutoRefresh(e.target.checked)}
            />
            Auto 5s
          </label>
          <button className="btn-secondary" onClick={loadAll}>
            Refrescar
          </button>
          <span className="user-tag">
            {user.username} ({user.role})
          </span>
          <button className="btn-secondary" onClick={() => setUser(null)}>
            Salir
          </button>
        </div>
      </header>

      {feedback && (
        <div className={`alert ${feedback.type === "error" ? "alert-err" : "alert-ok"}`}>
          {feedback.text}
        </div>
      )}

      <main className="content">
        {tab === "resumen" && (
          <>
            <section className="kpi-grid">
              <div className="kpi-card">
                <span>Controlador SDN</span>
                <strong>{isConnected ? "Conectado" : "Desconectado"}</strong>
              </div>
              <div className="kpi-card">
                <span>Switches activos</span>
                <strong>{nodes?.total_switches ?? 0}</strong>
              </div>
              <div className="kpi-card">
                <span>Flujos OpenFlow</span>
                <strong>{flows?.total_flows ?? 0}</strong>
              </div>
              <div className="kpi-card">
                <span>Políticas activas</span>
                <strong>{policies.length}</strong>
              </div>
            </section>
            <TopologyView topology={topology} controllerStatus={controllerStatus} />
          </>
        )}

        {tab === "topologia" && (
          <>
            <TopologyView topology={topology} controllerStatus={controllerStatus} />
            <div className="panel">
              <h3>Inventario de dispositivos</h3>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Tipo</th>
                    <th>Identificador</th>
                    <th>Puertos / Direcciones</th>
                  </tr>
                </thead>
                <tbody>
                  {(nodes?.switches || []).map((sw) => (
                    <tr key={sw.dpid}>
                      <td>Switch OVS</td>
                      <td><code>{sw.dpid}</code></td>
                      <td>
                        {(sw.ports || []).map((p) => `${p.name} (${p.hw_addr})`).join(", ")}
                      </td>
                    </tr>
                  ))}
                  {(nodes?.hosts || []).map((h) => (
                    <tr key={h.mac}>
                      <td>Host</td>
                      <td><code>{h.mac}</code></td>
                      <td>{(h.ipv4 || []).join(", ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}

        {tab === "politicas" && (
          <div className="policies-layout">
            {isAdmin && (
              <form className="panel policy-form" onSubmit={handleCreatePolicy}>
                <h3>Nueva política de comunicación</h3>
                <label>
                  Nombre
                  <input
                    type="text"
                    placeholder="ej. bloquear-icmp-h1-h2"
                    value={form.name}
                    onChange={(e) => setForm({ ...form, name: e.target.value })}
                    required
                    minLength={2}
                  />
                </label>
                <div className="row-2">
                  <label>
                    IP Origen
                    <input
                      type="text"
                      value={form.src_ip}
                      onChange={(e) => setForm({ ...form, src_ip: e.target.value })}
                      required
                    />
                  </label>
                  <label>
                    IP Destino
                    <input
                      type="text"
                      value={form.dst_ip}
                      onChange={(e) => setForm({ ...form, dst_ip: e.target.value })}
                      required
                    />
                  </label>
                </div>
                <div className="row-3">
                  <label>
                    Acción
                    <select
                      value={form.action}
                      onChange={(e) => setForm({ ...form, action: e.target.value })}
                    >
                      <option value="deny">deny (bloquear)</option>
                      <option value="allow">allow (permitir)</option>
                    </select>
                  </label>
                  <label>
                    Protocolo
                    <select
                      value={form.protocol}
                      onChange={(e) => setForm({ ...form, protocol: e.target.value })}
                    >
                      <option value="icmp">icmp</option>
                      <option value="tcp">tcp</option>
                      <option value="udp">udp</option>
                      <option value="any">any</option>
                    </select>
                  </label>
                  <label>
                    Prioridad
                    <input
                      type="number"
                      min={10}
                      max={65000}
                      value={form.priority}
                      onChange={(e) => setForm({ ...form, priority: e.target.value })}
                    />
                  </label>
                </div>
                <button type="submit" className="btn-primary" disabled={busy}>
                  {busy ? "Aplicando..." : "Instalar y verificar"}
                </button>
              </form>
            )}

            <div className="panel">
              <div className="panel-header">
                <h3>Políticas instaladas</h3>
                {isAdmin && (
                  <button
                    className="btn-danger"
                    onClick={handleResetPolicies}
                    disabled={busy || policies.length === 0}
                  >
                    Restaurar estado inicial
                  </button>
                )}
              </div>
              {policies.length === 0 ? (
                <p className="muted">No hay políticas activas en el switch.</p>
              ) : (
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Nombre</th>
                      <th>Origen → Destino</th>
                      <th>Acción</th>
                      <th>Proto / Prio</th>
                      <th>Estado</th>
                      {isAdmin && <th>Acciones</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {policies.map((p) => (
                      <tr key={p.id}>
                        <td>{p.name}</td>
                        <td>
                          <code>{p.src_ip}</code> → <code>{p.dst_ip}</code>
                        </td>
                        <td>
                          <span className={`badge ${p.action === "deny" ? "badge-err" : "badge-ok"}`}>
                            {p.action}
                          </span>
                        </td>
                        <td>
                          {p.protocol} / {p.priority}
                        </td>
                        <td>
                          <span className={`badge ${p.verified ? "badge-ok" : "badge-err"}`}>
                            {p.verified ? "Verificada" : p.status}
                          </span>
                        </td>
                        {isAdmin && (
                          <td>
                            <button
                              className="btn-danger-sm"
                              disabled={busy}
                              onClick={() => handleDeletePolicy(p.id, p.name)}
                            >
                              Eliminar
                            </button>
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </div>
        )}

        {tab === "eventos" && (
          <div className="panel">
            <h3>Eventos operativos y auditoría</h3>
            {events.length === 0 ? (
              <p className="muted">Aún no se han registrado eventos.</p>
            ) : (
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Fecha (UTC)</th>
                    <th>Nivel</th>
                    <th>Origen</th>
                    <th>Mensaje</th>
                  </tr>
                </thead>
                <tbody>
                  {events.map((ev) => (
                    <tr key={ev.id}>
                      <td>{new Date(ev.timestamp).toLocaleString()}</td>
                      <td>
                        <span className={`badge ${ev.level === "ERROR" ? "badge-err" : "badge-ok"}`}>
                          {ev.level}
                        </span>
                      </td>
                      <td>{ev.source}</td>
                      <td>{ev.message}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
