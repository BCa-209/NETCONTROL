# Etapa 2 — Laboratorio de red (Mininet + Open vSwitch)

**Fecha de validación:** 2026-12-24  
**Estado:** Aprobada (H2 cumplido)

## 1. Topología implementada

Definida de forma reproducible en [switch/topology.py](../switch/topology.py):

- **Switch:** `s1` (Open vSwitch `2.17.12`, `dpid: 0000000000000001`, protocolo `OpenFlow13`, modo `standalone` para Etapa 2).
- **Hosts:**
  - `h1`: IP `10.0.0.1/24`, MAC `00:00:00:00:00:01`
  - `h2`: IP `10.0.0.2/24`, MAC `00:00:00:00:00:02`
- **Enlaces de datos:** `(h1, s1)` en `s1-eth1` y `(h2, s1)` en `s1-eth2`.
- **Red de control:** red Docker aislada `netcontrol-net`.

## 2. Evidencia de verificación

Ejecutado mediante `docker compose exec -T switch /app/verify_lab.sh`:

- **Módulo kernel:** `openvswitch` cargado vía `modprobe openvswitch`.
- **Puertos OpenFlow 1.3 (`ovs-ofctl -O OpenFlow13 show s1`):**
  - `1(s1-eth1)`: `LIVE`, `10GB-FD COPPER`
  - `2(s1-eth2)`: `LIVE`, `10GB-FD COPPER`
- **Conectividad ICMP:**
  - `h1 -> h2` (`10.0.0.2`): `4 packets transmitted, 4 received, 0% packet loss`, RTT promedio `0.191 ms`.
  - `h2 -> h1` (`10.0.0.1`): `4 packets transmitted, 4 received, 0% packet loss`, RTT promedio `0.058 ms`.
- **Consumo del contenedor (`netcontrol-switch`):** `194.7MiB / 512MiB` (`38.04%` RAM, `0.28%` CPU).

## 3. Procedimiento para reconstruir y verificar el laboratorio

- **Verificar estado actual del laboratorio:**
  ```powershell
  docker compose exec switch /app/verify_lab.sh
  ```
- **Reiniciar y reconstruir la topología desde cero (manteniendo la imagen):**
  ```powershell
  docker compose restart switch
  ```
- **Reconstrucción completa del contenedor e imagen:**
  ```powershell
  docker compose down
  docker compose up -d --build switch
  docker compose exec switch /app/verify_lab.sh
  ```
