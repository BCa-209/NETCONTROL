# Etapa 13 — Detección de anomalías

**Fecha de validación:** 2026-12-27  
**Estado:** Aprobada (H12 cumplido)

## 1. Detector en ventanas deslizantes y mitigación asistida

- **Módulo [backend/app/anomaly.py](../backend/app/anomaly.py):**
  - Analiza tasas `rx_bytes/s`, `rx_packets/s`, `Packet-In/s` y descartes en una ventana deslizante (`window_size=20`).
  - Detecta ráfagas estadísticas mediante **media móvil y z-score** (`z >= 2.5`) y umbrales absolutos de tasa de paquetes o `Packet-In`.
  - Registra cada anomalía en `/api/v1/events` con severidad (`warning` / `critical`) y genera una `suggested_policy` sin bloquear tráfico automáticamente sin aprobación del administrador.
- **Endpoints ([backend/app/main.py](../backend/app/main.py)):**
  - `GET /api/v1/anomalies` y `POST /api/v1/anomalies/scan`.
  - `POST /api/v1/anomalies/{anomaly_id}/approve` (instala la política sugerida verificando en el plano de datos y registra `APPROVE_ANOMALY_MITIGATION` en auditoría).
  - `POST /api/v1/anomalies/{anomaly_id}/dismiss`.
- **Frontend ([frontend/src/App.jsx](../frontend/src/App.jsx)):** pestaña **Anomalías** con botón de análisis manual y acciones **Aprobar** / **Descartar**.

## 2. Evidencia de pruebas

- `docker compose exec -T backend pytest -v`: **17/17 passed** en `1.17s` (incluye [test_anomalies.py](../backend/tests/test_anomalies.py)).
- **Prueba en vivo con tráfico `iperf3` (`h1 -> h2`, 2s, `9.06 GB` / `38.9 Gbps`):**
  - Detector generó alerta: `Tasa de paquetes elevada en dpid=1: 150313.7 pkt/s (3745186.3 KB/s)`.
  - Aprobación vía `POST /api/v1/anomalies/{id}/approve`: `status=approved`, `policy_verified=True`.
