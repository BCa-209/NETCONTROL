# Etapa 4 — Backend REST con FastAPI

**Fecha de validación:** 2026-12-24  
**Estado:** Aprobada (H4 cumplido)

## 1. Arquitectura del backend

Implementado en [backend/](../backend/) sobre `python:3.11-slim` con FastAPI `0.115.6`, `uvicorn`, `httpx` y `pydantic-settings`:

- [backend/app/config.py](../backend/app/config.py): configuración vía variables de entorno (`APP_NAME`, `APP_ENV`, `LOG_LEVEL`, `CONTROLLER_REST_URL`, `CONTROLLER_TIMEOUT_SECONDS`).
- [backend/app/ryu_client.py](../backend/app/ryu_client.py): cliente HTTP asíncrono (`RyuClient`) con excepciones diferenciadas (`ControllerUnavailableError`, `ControllerResponseError`).
- [backend/app/events.py](../backend/app/events.py): registro en memoria de eventos operativos y fallos de conexión.
- [backend/app/schemas.py](../backend/app/schemas.py): modelos Pydantic v2 para respuestas y errores uniformes (`ErrorResponse`).
- [backend/app/main.py](../backend/app/main.py): endpoints REST, documentación OpenAPI (`/docs`, `/openapi.json`) y manejadores de errores (`503 CONTROLLER_UNAVAILABLE`, `502 CONTROLLER_BAD_RESPONSE`).

## 2. Endpoints implementados

| Método | Endpoint | Propósito |
|---|---|---|
| `GET` | `/api/v1/health` | Estado del backend FastAPI |
| `GET` | `/api/v1/controller/status` | Estado de conexión con Ryu y switches activos |
| `GET` | `/api/v1/topology` | Topología normalizada (switches, hosts, enlaces) |
| `GET` | `/api/v1/nodes` | Inventario de dispositivos conocidos |
| `GET` | `/api/v1/flows` | Reglas OpenFlow instaladas por switch |
| `GET` | `/api/v1/events` | Eventos operativos y errores registrados |

## 3. Evidencia de pruebas

- **Pruebas unitarias (`pytest -v` en [backend/tests/test_api.py](../backend/tests/test_api.py)):**
  - `test_health`, `test_controller_status_connected`, `test_controller_status_unavailable_returns_503_and_logs_event`, `test_controller_bad_response_returns_502`, `test_topology_and_nodes_and_flows`: **5/5 PASSED**.
- **Pruebas de integración en vivo (`http://localhost:8010`):**
  - `GET /api/v1/controller/status` -> `status: "connected"`, `switches_count: 1`, `switch_ids: [1]`.
  - `GET /api/v1/topology` -> switch `0000000000000001` con puertos `s1-eth1` y `s1-eth2`.
  - `GET /api/v1/flows` -> `total_flows: 4` desde Open vSwitch.
  - `GET /openapi.json` -> HTTP `200`.
- **Consumo de recursos medido (`docker stats --no-stream`):**
  - `netcontrol-controller`: `39.16MiB / 256MiB`
  - `netcontrol-switch`: `195.7MiB / 512MiB`
  - `netcontrol-backend`: `43.07MiB / 256MiB`
