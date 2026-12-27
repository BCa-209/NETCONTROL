# Guion de presentación y demostración en vivo — NETCONTROL

## 1. Estructura de la presentación

1. **Portada:** NETCONTROL — Plataforma de administración, monitorización y automatización de redes mediante APIs REST y SDN.
2. **Problema y objetivo:** Superar las limitaciones de la gestión tradicional por CLI mediante un plano de control programable con OpenFlow 1.3.
3. **Arquitectura (8 servicios Docker):** `switch` (`s1`---`s2`---`s3`), `controller` (`MASTER`), `controller-2` (`SLAVE`), `backend` (FastAPI), `frontend` (React + Nginx), `prometheus`, `alertmanager` y `grafana`.
4. **Seguridad, roles y auditoría:** PBKDF2, JWT con `refresh_token`, roles `administrador` / `operador` / `observador`, CRUD de usuarios y auditoría en SQLite.
5. **Observabilidad y anomalías:** Métricas `Packet-In`, flujos y latencia API, alertas vía Alertmanager, tablero SLA y detección estadística con mitigación aprobable.
6. **Demostración en vivo:** Política distribuida multi-switch, detección de anomalía y failover de controlador.
7. **Resultados experimentales (Etapa 9):**
   - Experimento A: `427.63 ms` (2 ops. CLI) vs. `28.94 ms` (1 op. API SDN con verificación).
   - Experimento B: Recuperación determinista en `248.13 ms` promedio (`0%` pérdida).
   - Experimento C: Correlación `iperf3` vs. Ryu/Prometheus (`~0.14%` de sobrecarga de cabeceras L2–L4).
8. **Conclusiones:** Gestión reproducible, auditable, tolerante a fallos y verificable con `19/19` pruebas automatizadas.

---

## 2. Guion de demostración en vivo (5 minutos)

1. **Verificar los 8 servicios activos y conectividad `h1 <-> h2 <-> h3`:**
   ```powershell
   docker compose ps
   docker compose exec -T switch /app/verify_lab.sh
   ```
2. **Panel web (`http://localhost:5173`) — Roles y Usuarios:**
   - Mostrar topología multi-switch (`s1`, `s2`, `s3`) y enlaces inter-switch en el SVG.
   - Mostrar pestaña **Usuarios** y **Auditoría** como `admin`.
3. **Política distribuida (`h1 10.0.0.1 -> h3 10.0.0.3`):**
   - Crear política `deny icmp` con **Orquestar en todos los switches (distribuida)** -> verificada en `dpids=[1,2,3]`.
   - Comprobar `ping` `h1 -> h3` (`100% packet loss`), eliminar política y comprobar recuperación (`0% packet loss`).
4. **Anomalías, Failover y Grafana:**
   - Mostrar pestaña **Anomalías** (análisis y botón **Aprobar**).
   - Detener `controller` (`docker compose stop controller`) y mostrar en `/api/v1/controller/status` que `controller-2` asume `master` sin perder conectividad.
   - Abrir Grafana (`http://localhost:3000`) y mostrar los 3 dashboards (Tráfico, Disponibilidad y SLA).
