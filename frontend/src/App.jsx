import React, { useCallback, useEffect, useState } from "react";
import { api, setAuthTokens } from "./api";
import TopologyView from "./components/TopologyView";

const INITIAL_FORM = {
  name: "",
  dpid: 1,
  apply_all_switches: true,
  src_ip: "10.0.0.1",
  dst_ip: "10.0.0.3",
  action: "deny",
  priority: 200,
  protocol: "icmp",
};

export default function App() {
  const [user, setUser] = useState(null);
  const [loginUser, setLoginUser] = useState("admin");
  const [loginPassword, setLoginPassword] = useState("");
  const [loginError, setLoginError] = useState(null);
  const [tab, setTab] = useState("resumen");
  const [autoRefresh, setAutoRefresh] = useState(true);

  const [controllerStatus, setControllerStatus] = useState(null);
  const [topology, setTopology] = useState(null);
  const [nodes, setNodes] = useState(null);
  const [flows, setFlows] = useState(null);
  const [policies, setPolicies] = useState([]);
  const [events, setEvents] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [usersList, setUsersList] = useState([]);
  const [anomalies, setAnomalies] = useState([]);
  const [userForm, setUserForm] = useState({ username: "", password: "", role: "operador" });

  const [form, setForm] = useState(INITIAL_FORM);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState(null);

  const loadAll = useCallback(async () => {
    if (!user) return;
    try {
      const requests = [
        api.getControllerStatus(),
        api.getTopology(),
        api.getNodes(),
        api.getFlows(),
        api.getPolicies(),
        api.getEvents(50),
        api.getAnomalies(),
      ];
      if (user.role === "administrador") {
        requests.push(api.getAudit(100));
        requests.push(api.getUsers());
      }

      const [ctrlRes, topoRes, nodesRes, flowsRes, polRes, evRes, anomRes, auditRes, usersRes] =
        await Promise.allSettled(requests);

      if (ctrlRes.status === "rejected" && ctrlRes.reason?.status === 401) {
        setAuthTokens(null, null);
        setUser(null);
        setLoginError("Sesión expirada. Inicia sesión nuevamente.");
        return;
      }

      if (ctrlRes.status === "fulfilled") setControllerStatus(ctrlRes.value);
      else setControllerStatus({ status: "disconnected", error: ctrlRes.reason?.message });

      if (topoRes.status === "fulfilled") setTopology(topoRes.value);
      if (nodesRes.status === "fulfilled") setNodes(nodesRes.value);
      if (flowsRes.status === "fulfilled") setFlows(flowsRes.value);
      if (polRes.status === "fulfilled") setPolicies(polRes.value.policies || []);
      if (evRes.status === "fulfilled") setEvents(evRes.value.events || []);
      if (anomRes.status === "fulfilled") setAnomalies(anomRes.value.anomalies || []);
      if (auditRes && auditRes.status === "fulfilled") setAuditLogs(auditRes.value.logs || []);
      if (usersRes && usersRes.status === "fulfilled") setUsersList(usersRes.value.users || []);
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    }
  }, [user]);

  useEffect(() => {
    if (!user) return;
    loadAll();
  }, [user, loadAll]);

  useEffect(() => {
    if (!user || !autoRefresh) return undefined;
    const id = setInterval(loadAll, 5000);
    return () => clearInterval(id);
  }, [user, autoRefresh, loadAll]);

  const handleLogin = async (e) => {
    e.preventDefault();
    if (!loginUser.trim() || !loginPassword) return;
    setBusy(true);
    setLoginError(null);
    try {
      const res = await api.login(loginUser.trim(), loginPassword);
      setAuthTokens(res.access_token, res.refresh_token);
      setUser(res.user);
      setLoginPassword("");
      setFeedback(null);
    } catch (err) {
      setLoginError(err.message || "Error al iniciar sesión");
    } finally {
      setBusy(false);
    }
  };

  const handleLogout = async () => {
    try {
      await api.logout();
    } catch {
      // ignore logout error
    }
    setAuthTokens(null, null);
    setUser(null);
    setAuditLogs([]);
    setUsersList([]);
    setTab("resumen");
  };

  const handleCreateUser = async (e) => {
    e.preventDefault();
    setBusy(true);
    setFeedback(null);
    try {
      await api.createUser(userForm);
      setFeedback({ type: "success", text: `Usuario "${userForm.username}" creado correctamente.` });
      setUserForm({ username: "", password: "", role: "operador" });
      await loadAll();
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    } finally {
      setBusy(false);
    }
  };

  const handleUpdateUser = async (username, patch) => {
    setBusy(true);
    setFeedback(null);
    try {
      await api.updateUser(username, patch);
      setFeedback({ type: "success", text: `Usuario "${username}" actualizado.` });
      await loadAll();
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    } finally {
      setBusy(false);
    }
  };

  const handleDeleteUser = async (username) => {
    setBusy(true);
    setFeedback(null);
    try {
      await api.deleteUser(username);
      setFeedback({ type: "success", text: `Usuario "${username}" eliminado.` });
      await loadAll();
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    } finally {
      setBusy(false);
    }
  };

  const handleScanAnomalies = async () => {
    setBusy(true);
    try {
      await api.scanAnomalies();
      await loadAll();
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    } finally {
      setBusy(false);
    }
  };

  const handleApproveAnomaly = async (id) => {
    setBusy(true);
    setFeedback(null);
    try {
      const res = await api.approveAnomaly(id);
      setFeedback({
        type: "success",
        text: `Mitigación aprobada e instalada en el switch (política id=${res.policy.id}).`,
      });
      await loadAll();
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    } finally {
      setBusy(false);
    }
  };

  const handleDismissAnomaly = async (id) => {
    setBusy(true);
    try {
      await api.dismissAnomaly(id);
      await loadAll();
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    } finally {
      setBusy(false);
    }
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
          {loginError && <div className="alert alert-err">{loginError}</div>}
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
            Contraseña
            <input
              type="password"
              value={loginPassword}
              onChange={(e) => setLoginPassword(e.target.value)}
              required
            />
          </label>
          <button type="submit" className="btn-primary" disabled={busy}>
            {busy ? "Verificando..." : "Ingresar al panel"}
          </button>
        </form>
      </div>
    );
  }

  const isAdmin = user.role === "administrador";
  const canWritePolicies = user.role === "administrador" || user.role === "operador";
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
          <button className={tab === "anomalias" ? "active" : ""} onClick={() => setTab("anomalias")}>
            Anomalías ({anomalies.length})
          </button>
          {isAdmin && (
            <>
              <button className={tab === "auditoria" ? "active" : ""} onClick={() => setTab("auditoria")}>
                Auditoría ({auditLogs.length})
              </button>
              <button className={tab === "usuarios" ? "active" : ""} onClick={() => setTab("usuarios")}>
                Usuarios ({usersList.length})
              </button>
            </>
          )}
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
          <button className="btn-secondary" onClick={handleLogout}>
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
            {canWritePolicies && (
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
                <label className="toggle">
                  <input
                    type="checkbox"
                    checked={form.apply_all_switches}
                    onChange={(e) =>
                      setForm({ ...form, apply_all_switches: e.target.checked })
                    }
                  />
                  Orquestar en todos los switches (distribuida)
                </label>
                <button type="submit" className="btn-primary" disabled={busy}>
                  {busy ? "Aplicando..." : "Instalar y verificar"}
                </button>
              </form>
            )}

            <div className="panel">
              <div className="panel-header">
                <h3>Políticas instaladas</h3>
                {canWritePolicies && (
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
                      {canWritePolicies && <th>Acciones</th>}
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
                        {canWritePolicies && (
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
            <h3>Eventos operativos y conectividad</h3>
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

        {tab === "anomalias" && (
          <div className="panel">
            <div className="panel-header">
              <h3>Detección de anomalías y mitigación asistida</h3>
              <button className="btn-secondary" onClick={handleScanAnomalies} disabled={busy}>
                Analizar tráfico ahora
              </button>
            </div>
            {anomalies.length === 0 ? (
              <p className="muted">No se han detectado anomalías estadísticas en la ventana actual.</p>
            ) : (
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Fecha</th>
                    <th>Severidad</th>
                    <th>Motivo</th>
                    <th>Mitigación sugerida</th>
                    <th>Estado</th>
                    {canWritePolicies && <th>Acciones</th>}
                  </tr>
                </thead>
                <tbody>
                  {anomalies.map((a) => (
                    <tr key={a.id}>
                      <td>{new Date(a.timestamp).toLocaleString()}</td>
                      <td>
                        <span className={`badge ${a.severity === "critical" ? "badge-err" : "badge-ok"}`}>
                          {a.severity}
                        </span>
                      </td>
                      <td>{a.reason}</td>
                      <td>
                        <code>
                          {a.suggested_policy.action} {a.suggested_policy.src_ip}→{a.suggested_policy.dst_ip}
                        </code>
                      </td>
                      <td>{a.status}</td>
                      {canWritePolicies && (
                        <td style={{ display: "flex", gap: "0.4rem" }}>
                          {a.status === "pending_approval" && (
                            <>
                              <button
                                className="btn-primary"
                                disabled={busy}
                                onClick={() => handleApproveAnomaly(a.id)}
                              >
                                Aprobar
                              </button>
                              <button
                                className="btn-secondary"
                                disabled={busy}
                                onClick={() => handleDismissAnomaly(a.id)}
                              >
                                Descartar
                              </button>
                            </>
                          )}
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        )}

        {tab === "auditoria" && isAdmin && (
          <div className="panel">
            <h3>Historial persistente de auditoría</h3>
            {auditLogs.length === 0 ? (
              <p className="muted">No hay registros de auditoría aún.</p>
            ) : (
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Fecha</th>
                    <th>Usuario (Rol)</th>
                    <th>Operación</th>
                    <th>Recurso</th>
                    <th>Resultado</th>
                    <th>Detalle</th>
                  </tr>
                </thead>
                <tbody>
                  {auditLogs.map((log) => (
                    <tr key={log.id}>
                      <td>{new Date(log.timestamp).toLocaleString()}</td>
                      <td>{log.username} ({log.role})</td>
                      <td><code>{log.operation}</code></td>
                      <td><code>{log.resource}</code></td>
                      <td>
                        <span className={`badge ${log.result === "SUCCESS" ? "badge-ok" : "badge-err"}`}>
                          {log.result}
                        </span>
                      </td>
                      <td>{log.detail || "-"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        )}
        {tab === "usuarios" && isAdmin && (
          <div className="policies-layout">
            <form className="panel policy-form" onSubmit={handleCreateUser}>
              <h3>Crear cuenta de usuario</h3>
              <label>
                Usuario
                <input
                  type="text"
                  value={userForm.username}
                  onChange={(e) => setUserForm({ ...userForm, username: e.target.value })}
                  required
                  minLength={2}
                />
              </label>
              <label>
                Contraseña (mín. 6 caracteres)
                <input
                  type="password"
                  value={userForm.password}
                  onChange={(e) => setUserForm({ ...userForm, password: e.target.value })}
                  required
                  minLength={6}
                />
              </label>
              <label>
                Rol
                <select
                  value={userForm.role}
                  onChange={(e) => setUserForm({ ...userForm, role: e.target.value })}
                >
                  <option value="operador">Operador (gestiona políticas)</option>
                  <option value="observador">Observador (solo lectura)</option>
                  <option value="administrador">Administrador (acceso total)</option>
                </select>
              </label>
              <button type="submit" className="btn-primary" disabled={busy}>
                Crear usuario
              </button>
            </form>

            <div className="panel">
              <h3>Directorio de usuarios</h3>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Usuario</th>
                    <th>Rol</th>
                    <th>Estado</th>
                    <th>Acciones</th>
                  </tr>
                </thead>
                <tbody>
                  {usersList.map((u) => (
                    <tr key={u.username}>
                      <td><code>{u.username}</code></td>
                      <td>
                        <select
                          value={u.role}
                          disabled={busy || u.username === user.username}
                          onChange={(e) => handleUpdateUser(u.username, { role: e.target.value })}
                        >
                          <option value="administrador">administrador</option>
                          <option value="operador">operador</option>
                          <option value="observador">observador</option>
                        </select>
                      </td>
                      <td>
                        <span className={`badge ${u.active ? "badge-ok" : "badge-err"}`}>
                          {u.active ? "Activo" : "Deshabilitado"}
                        </span>
                      </td>
                      <td style={{ display: "flex", gap: "0.4rem" }}>
                        {u.username !== user.username && (
                          <>
                            <button
                              className="btn-secondary"
                              disabled={busy}
                              onClick={() => handleUpdateUser(u.username, { active: !u.active })}
                            >
                              {u.active ? "Deshabilitar" : "Habilitar"}
                            </button>
                            <button
                              className="btn-danger-sm"
                              disabled={busy}
                              onClick={() => handleDeleteUser(u.username)}
                            >
                              Eliminar
                            </button>
                          </>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
