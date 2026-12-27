# Etapa 15 — Gestión distribuida (Topología multi-switch y orquestación atómica)

**Fecha de validación:** 2026-12-27  
**Estado:** Aprobada (H14 cumplido)

## 1. Topología multi-switch y orquestación atómica

- **Topología distribuida ([switch/topology.py](../switch/topology.py)):**
  - Perfil `TOPOLOGY_PROFILE=distributed`: 3 switches Open vSwitch interconectados (`s1`---`s2`---`s3`, `dpids` `1`, `2`, `3`) y 3 hosts distribuidos (`h1` `10.0.0.1/24` en `s1`, `h2` `10.0.0.2/24` en `s2`, `h3` `10.0.0.3/24` en `s3`).
  - Los 3 switches se conectan simultáneamente a `controller` y `controller-2`.
- **Orquestación atómica en FastAPI ([backend/app/main.py](../backend/app/main.py), [backend/app/policies.py](../backend/app/policies.py), [backend/app/schemas.py](../backend/app/schemas.py)):**
  - `PolicyCreate` soporta `dpids` y `apply_all_switches: true`.
  - `POST /api/v1/policies` instala y verifica la `cookie` en **todos** los switches involucrados; si algún switch falla la verificación, ejecuta **rollback atómico** en todos y devuelve `HTTP 502`.
  - `DELETE /api/v1/policies/{id}` y `POST /api/v1/policies/reset` retiran y verifican en todos los `dpids` asociados.
- **Frontend ([frontend/src/components/TopologyView.jsx](../frontend/src/components/TopologyView.jsx), [frontend/src/App.jsx](../frontend/src/App.jsx)):**
  - Diagrama SVG multi-switch con enlaces inter-switch (`topology.links`) y opción de orquestación distribuida en el formulario de políticas.

## 2. Evidencia de pruebas

- `docker compose exec -T backend pytest -v`: **19/19 passed** en `1.11s` (incluye [test_distributed.py](../backend/tests/test_distributed.py) con prueba de rollback atómico).
- `docker compose exec -T switch /app/verify_lab.sh`: `h1 -> h2`, `h1 -> h3` y `h2 -> h3` con `0% packet loss`.
- **Prueba en vivo de política distribuida (`h1 10.0.0.1 -> h3 10.0.0.3`):**
  - `GET /api/v1/topology`: `Switches=3`, `Links=4`.
  - `POST /api/v1/policies` (`apply_all_switches=true`): `dpids=[1, 2, 3]`, `verified=True`.
  - `ping h1 -> h3` durante bloqueo: `100% packet loss`.
  - `ping h1 -> h3` tras `DELETE /api/v1/policies/{id}`: `2/2` recibidos, **`0% packet loss`**.
