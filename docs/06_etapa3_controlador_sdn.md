# Etapa 3 — Integración del controlador SDN (Ryu 4.34)

**Fecha de validación:** 2026-12-24  
**Estado:** Aprobada (H3 cumplido)

## 1. Implementación del controlador

- **Imagen y versión:** `python:3.9-slim` con `ryu==4.34`, `setuptools==58.2.0` y `eventlet==0.30.2` ([controller/Dockerfile](../controller/Dockerfile)).
- **Módulos cargados en [controller/entrypoint.sh](../controller/entrypoint.sh):**
  - `ryu.app.simple_switch_13` (conmutación L2 OpenFlow 1.3)
  - `ryu.app.ofctl_rest` (consulta y programación de flujos y estadísticas vía REST)
  - `ryu.app.rest_topology` (descubrimiento de switches y enlaces con `--observe-links`)
  - [controller/netcontrol_app.py](../controller/netcontrol_app.py) (`NetcontrolMonitorApp`: registro de conexión/desconexión de switches y errores OpenFlow)
- **Puertos:**
  - OpenFlow `6653/tcp` (interno y expuesto al host según `${RYU_OF_PORT}`).
  - REST API `8080/tcp` interno en `netcontrol-net` (expuesto en `${RYU_REST_PORT:-8081}`).

## 2. Conexión Open vSwitch <-> Ryu

En [docker-compose.yml](../docker-compose.yml), `switch` arranca en `TOPOLOGY_MODE=controller` tras el healthcheck positivo de `controller` (`/stats/switches`) y resuelve la IP de `controller` en [switch/topology.py](../switch/topology.py) para configurar `s1` en modo `secure` con `OpenFlow13`.

## 3. Evidencia de verificación

- **Conectividad `h1 <-> h2` a través de `simple_switch_13`:**
  - `h1 -> h2`: `4/4` recibidos, `0% packet loss` (primer paquete `2.94 ms` por aprendizaje OpenFlow; siguientes `0.052–0.240 ms`).
  - `h2 -> h1`: `4/4` recibidos, `0% packet loss`, RTT promedio `0.081 ms`.
- **Consultas REST verificadas en `http://localhost:8081`:**
  - `GET /stats/switches` -> `[1]`
  - `GET /stats/flow/1` -> flujos instalados (`OUTPUT:CONTROLLER`, `OUTPUT:1`, `OUTPUT:2`, regla LLDP).
  - `GET /stats/port/1` -> estadísticas de `LOCAL`, puerto `1` y puerto `2` (`rx_packets`, `tx_packets`, `rx_bytes`, `tx_bytes`).
  - `GET /v1.0/topology/switches` -> `dpid: "0000000000000001"` con `s1-eth1` y `s1-eth2`.
- **Consumo de recursos medido (`docker stats --no-stream`):**
  - `netcontrol-controller`: `38.43MiB / 256MiB` (`15.01%` RAM, `3.34%` CPU).
  - `netcontrol-switch`: `198.9MiB / 512MiB` (`38.84%` RAM, `0.25%` CPU).
