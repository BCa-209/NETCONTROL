# Guion de presentación y demostración en vivo — NETCONTROL

## 1. Estructura de la presentación

1. **Portada:** NETCONTROL — Plataforma de administración, monitorización y automatización de redes mediante APIs REST y SDN.
2. **Problema y objetivo:** Comparar la gestión tradicional por CLI dispositivo a dispositivo frente a un plano de control programable con OpenFlow 1.3.
3. **Arquitectura:** Diagrama de 6 servicios en Docker Compose (`switch`, `controller`, `backend`, `frontend`, `prometheus`, `grafana`).
4. **Seguridad y trazabilidad:** Autenticación JWT, roles `administrador` / `observador` y auditoría persistente en SQLite.
5. **Demostración en vivo:** Flujo completo desde el panel web y verificación en el plano de datos.
6. **Resultados experimentales (Etapa 9):**
   - Experimento A: `427.63 ms` (2 ops. CLI) vs. `28.94 ms` (1 op. API SDN con verificación).
   - Experimento B: Recuperación determinista en `248.13 ms` promedio (`0%` pérdida).
   - Experimento C: Correlación `iperf3` vs. Ryu/Prometheus (`~0.14%` de sobrecarga de cabeceras L2–L4).
7. **Conclusiones y trabajo futuro:** Extensión a múltiples switches, QoS y políticas basadas en estado.

---

## 2. Guion de demostración en vivo (5 minutos)

1. **Verificar servicios activos:**
   ```powershell
   docker compose ps
   ```
2. **Mostrar conectividad inicial `h1 -> h2`:**
   ```powershell
   docker compose exec -T switch /app/verify_lab.sh
   ```
3. **Acceder al panel web (`http://localhost:5173`):**
   - Iniciar sesión como `observer` -> mostrar que puede ver topología y políticas, pero no tiene formulario de creación ni pestaña de auditoría.
   - Cerrar sesión e iniciar como `admin`.
4. **Crear política `deny icmp` desde la UI (`10.0.0.1 -> 10.0.0.2`, prioridad `200`):**
   - Comprobar que aparece como `Verificada`.
   - Ejecutar `ping` desde `h1` a `h2` y mostrar `100% packet loss`.
5. **Eliminar la política desde la UI y comprobar recuperación:**
   - Repetir `ping` y mostrar `0% packet loss`.
6. **Revisar Auditoría y Grafana:**
   - Mostrar la pestaña **Auditoría** en React con el usuario, fecha y resultado.
   - Abrir Grafana (`http://localhost:3000`) y mostrar los dashboards de tráfico y disponibilidad.
