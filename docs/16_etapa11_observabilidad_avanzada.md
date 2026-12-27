# Etapa 11 — Observabilidad avanzada (Prometheus, Alertmanager y Grafana)

**Fecha de validación:** 2026-12-27  
**Estado:** Aprobada (H10 cumplido)

## 1. Persistencia y nuevas métricas

- **Volúmenes Docker ([docker-compose.yml](../docker-compose.yml)):**
  - `prometheus-data:/prometheus` con retención de `15d`.
  - `grafana-data:/var/lib/grafana` para dashboards y preferencias.
- **Controlador Ryu ([controller/netcontrol_app.py](../controller/netcontrol_app.py)):**
  - Conteo de eventos `EventOFPPacketIn` expuesto vía `GET /netcontrol/stats`.
- **Backend FastAPI ([backend/app/metrics.py](../backend/app/metrics.py), [backend/app/main.py](../backend/app/main.py)):**
  - `netcontrol_controller_packet_in_total{dpid}`
  - `netcontrol_flow_packets{dpid,priority,cookie}` y `netcontrol_flow_bytes{dpid,priority,cookie}`
  - `netcontrol_api_requests_total{method,path,status}` y `netcontrol_api_request_duration_seconds{method,path}`

## 2. Alertmanager y tablero SLA

- **Alertmanager ([monitoring/alertmanager/alertmanager.yml](../monitoring/alertmanager/alertmanager.yml)):** envía webhooks a `POST /api/v1/alerts/webhook` en FastAPI, registrando alertas `firing`/`resolved` en `/api/v1/events` y `/api/v1/alerts`.
- **Dashboard SLA en Grafana ([monitoring/grafana/dashboards/netcontrol-sla.json](../monitoring/grafana/dashboards/netcontrol-sla.json)):** SLA del controlador (`avg_over_time(netcontrol_controller_up[1h]) * 100`), tasa de `Packet-In`, latencia promedio de API REST y bytes por flujo OpenFlow.

## 3. Evidencia de verificación

- `pytest -v`: **13/13 passed**.
- `GET http://localhost:8081/netcontrol/stats`: `{"packet_in_total": 0, "packet_in_by_dpid": {"1": 0}}`.
- `GET http://localhost:9093/-/healthy`: HTTP `200`; Prometheus reporta `http://alertmanager:9093/api/v2/alerts` activo.
- `docker volume ls`: `netcontrol_prometheus-data`, `netcontrol_grafana-data` y `netcontrol_netcontrol-data` creados.
