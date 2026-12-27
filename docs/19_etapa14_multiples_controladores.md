# Etapa 14 — Múltiples controladores y failover OpenFlow 1.3

**Fecha de validación:** 2026-12-27  
**Estado:** Aprobada (H13 cumplido)

## 1. Arquitectura multi-controlador

- **Controladores ([docker-compose.yml](../docker-compose.yml)):**
  - `controller` (`netcontrol-controller`, puertos `6653` / `8081->8080`, `CONTROLLER_ROLE=master`).
  - `controller-2` (`netcontrol-controller-2`, puertos `6654` / `8082->8080`, `CONTROLLER_ROLE=slave`).
- **Negociación de roles OpenFlow 1.3 ([controller/netcontrol_app.py](../controller/netcontrol_app.py)):**
  - Envía `OFPRoleRequest` (`OFPCR_ROLE_MASTER` / `OFPCR_ROLE_SLAVE` / `OFPCR_ROLE_EQUAL`) al conectar cada switch y maneja `EventOFPRoleReply`.
  - Expone `POST /netcontrol/role` para promover dinámicamente al controlador secundario.
- **Conexión simultánea en OVS ([switch/topology.py](../switch/topology.py)):**
  - `ovs-vsctl set-controller s1 tcp:<ip1>:6653 tcp:<ip2>:6653`.
- **Failover en FastAPI ([backend/app/ryu_client.py](../backend/app/ryu_client.py)):**
  - `RyuClient` intenta el controlador activo y, ante fallo de red, conmuta automáticamente a `controller-2` promoviéndolo a `MASTER`.

## 2. Evidencia de failover en vivo

1. **Antes del fallo:**
   - `ovs-vsctl show`: ambos controladores con `is_connected: true`.
   - `GET /api/v1/controller/status`: `controller` en rol `master` y `controller-2` en rol `slave`.
2. **Tras detener el primario (`docker compose stop controller`):**
   - `GET /api/v1/controller/status` respondió `200`: `Active=http://controller-2:8080`, `controller-2` promovido a `role: "master"`, `switches: [1]`.
   - Conectividad `h1 -> h2`: `2/2` recibidos, **`0% packet loss`**.
3. `pytest -v`: **17/17 passed** en `1.12s`.
