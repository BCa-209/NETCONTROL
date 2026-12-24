# Etapa 7 — Observabilidad (Prometheus y Grafana)

**Fecha de validación:** 2026-12-24  
**Estado:** Aprobada (H7 cumplido)

## 1. Fuentes e intervalos de métricas

- **Recolector:** [backend/app/metrics.py](../backend/app/metrics.py) consulta en tiempo real la API REST de Ryu (`/stats/switches`, `/stats/flow/{dpid}`, `/stats/port/{dpid}`) y expone:
  - `GET /metrics` (formato Prometheus text exposition).
  - `GET /api/v1/metrics/summary` (resumen JSON con fuente y marca temporal).
- **Intervalo de scraping:** `5s` configurado en [monitoring/prometheus/prometheus.yml](../monitoring/prometheus/prometheus.yml).
- **Métricas expuestas:**
  - Disponibilidad: `netcontrol_controller_up`, `netcontrol_switches_connected`, `netcontrol_policies_active`, `netcontrol_switch_flows_count`.
  - Tráfico y salud por puerto: `netcontrol_port_rx_bytes`, `netcontrol_port_tx_bytes`, `netcontrol_port_rx_packets`, `netcontrol_port_tx_packets`, `netcontrol_port_rx_dropped`, `netcontrol_port_tx_dropped`, `netcontrol_port_rx_errors`, `netcontrol_port_tx_errors`.

## 2. Alertas y dashboards

- **Reglas de alerta ([monitoring/prometheus/alerts.yml](../monitoring/prometheus/alerts.yml)):**
  - `NetcontrolControllerDown` (`netcontrol_controller_up == 0` por `15s`, severidad `critical`).
  - `NetcontrolPortErrors` (errores RX/TX > 0 por `15s`, severidad `warning`).
  - `NetcontrolPortDrops` (descartes RX/TX > 0 por `30s`, severidad `warning`).
- **Dashboards provisionados en Grafana (`http://localhost:3000`, `admin`/`admin`):**
  - [netcontrol-traffic.json](../monitoring/grafana/dashboards/netcontrol-traffic.json): tasas RX/TX por puerto, paquetes acumulados y flujos OpenFlow.
  - [netcontrol-availability.json](../monitoring/grafana/dashboards/netcontrol-availability.json): estado del controlador, switches conectados, políticas activas y errores/descartes.

## 3. Evidencia de verificación

- `pytest -v`: **9/9 passed**.
- Prometheus (`/api/v1/targets`): target `backend:8001/metrics` en estado `"up"`; consulta `netcontrol_controller_up` = `"1"`.
- Grafana (`/api/health`): versión `11.3.0`, `"database": "ok"`.
- Consumo total de los 6 contenedores (`docker stats --no-stream`): **~376 MiB** (`18.26MiB` Prometheus, `65.14MiB` Grafana).
