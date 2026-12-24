# Etapa 5 — Gestión de políticas

**Fecha de validación:** 2026-12-24  
**Estado:** Aprobada (H5 cumplido)

## 1. Modelo y reglas de negocio implementadas

- **Esquema `PolicyCreate` ([backend/app/schemas.py](../backend/app/schemas.py)):**
  - `name`, `dpid` (>= 1), `src_ip`, `dst_ip` (validación IPv4 y `src_ip != dst_ip`), `action` (`allow` | `deny`), `priority` (`10..65000`), `protocol` (`any` | `icmp` | `tcp` | `udp`).
- **Traducción y verificación en el plano de datos ([backend/app/policies.py](../backend/app/policies.py)):**
  - Cada política recibe una `cookie` determinista (`0x4E430000 + id`) para identificarla de forma única en OpenFlow 1.3.
  - Traducción a `ofctl_rest`: `dl_type: 2048` (IPv4), `nw_src`, `nw_dst`, `nw_proto` (`1`/`6`/`17`), `actions: []` para `deny` o `OUTPUT:NORMAL` para `allow`.
  - **Regla RB-04:** ninguna creación o eliminación se confirma sin consultar `GET /stats/flow/{dpid}` y verificar la presencia o ausencia de la `cookie` en el switch.

## 2. Endpoints de políticas ([backend/app/main.py](../backend/app/main.py))

| Método | Endpoint | Propósito |
|---|---|---|
| `POST` | `/api/v1/policies` | Valida, instala en Ryu y verifica la regla en el switch |
| `GET` | `/api/v1/policies` | Lista políticas correlacionadas con el plano de datos |
| `DELETE` | `/api/v1/policies/{policy_id}` | Elimina la regla por `cookie` y verifica su retirada |
| `POST` | `/api/v1/policies/reset` | Revierte todas las políticas y restaura el estado inicial |

## 3. Evidencia de pruebas

- **Pruebas unitarias (`pytest -v`):** **9/9 PASSED** (`test_api.py` + `test_policies.py`).
- **Prueba en vivo de bloqueo y recuperación (`h1` `10.0.0.1` -> `h2` `10.0.0.2`):**
  1. Estado inicial: `2/2` paquetes recibidos (`0% packet loss`, RTT promedio `0.185 ms`).
  2. Tras `POST /api/v1/policies` (`deny icmp`, prioridad `200`, `verified: true`): `0/2` recibidos (**`100% packet loss`**).
  3. Tras `DELETE /api/v1/policies/1` (`verified: true`): `2/2` recibidos (**`0% packet loss`**, RTT promedio `0.151 ms`).
  4. `GET /api/v1/events`: ambos cambios registrados con nivel `INFO`, recurso y marca temporal.
