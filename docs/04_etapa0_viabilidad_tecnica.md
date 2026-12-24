# Etapa 0 — Análisis de viabilidad técnica y decisión de arquitectura

**Fecha de validación:** 2026-12-24  
**Estado:** Aprobada (Prueba de salida superada)

## 1. Entorno verificado en el equipo

- **Sistema operativo:** Microsoft Windows 11 Pro (`10.0.26100`)
- **Memoria física total:** ~15.7 GiB (`16494648 KB` reportados por WMI)
- **WSL2:** Activo (distribución `docker-desktop`, versión 2)
- **Kernel WSL2:** `6.6.87.1-microsoft-standard-WSL2` (`x86_64`)
- **Docker:** `28.4.0` (Docker Desktop, asignado con ~7.6 GiB RAM y 16 CPUs lógicos)

## 2. Validación de capacidades de red (Mininet + Open vSwitch)

Se ejecutó una prueba empírica en un contenedor `ubuntu:22.04` con `--privileged` y montaje de módulos del kernel (`-v /lib/modules:/lib/modules:ro`):

1. **Módulo del kernel `openvswitch`:**
   - Verificado en `/lib/modules/6.6.87.1-microsoft-standard-WSL2/kernel/net/openvswitch/openvswitch.ko`.
   - `modprobe openvswitch` ejecutado con éxito dentro del contenedor.
2. **Open vSwitch (`2.17.12`):**
   - `ovsdb-server` y `ovs-vswitchd` iniciaron correctamente (`service openvswitch-switch start`).
3. **Mininet:**
   - Prueba ejecutada: `mn --topo single,2 --switch ovsk,failMode=standalone --controller none --test pingall`.
   - Resultado: `h1 -> h2`, `h2 -> h1`, **`0% dropped (2/2 received)`** en `0.578 seconds`.
   - Observación menor: Mininet muestra el aviso `Error setting resource limits. Mininet's performance may be affected.` dentro del contenedor, sin impedir la creación de namespaces, enlaces `veth` ni el reenvío de paquetes.

## 3. Validación del controlador SDN y OpenFlow

- Se evaluó `os-ken 5.0.0` sobre Python `3.10.12` (`ubuntu:22.04`): aunque instala correctamente, no incluye `os_ken.app.simple_switch_13`.
- Se validó **`Ryu 4.34`** sobre **`python:3.9-slim`** fijando `setuptools==58.2.0` y `eventlet==0.30.2`:
  - `ryu-manager 4.34` operativo.
  - Módulos verificados: `ryu.app.simple_switch_13`, `ryu.app.ofctl_rest` y `ryu.app.rest_topology`.
- **Protocolo seleccionado:** **OpenFlow 1.3** (`OpenFlow13`), compatible con Open vSwitch `2.17.12` y Ryu `4.34`.

## 4. Decisión técnica de arquitectura

1. **Dónde se ejecutarán Mininet y Open vSwitch:**
   - Se ejecutarán **dentro de un contenedor Docker dedicado** (`ubuntu:22.04`) bajo Docker Desktop + WSL2, con `privileged: true` y el volumen `/lib/modules:/lib/modules:ro`.
   - **Alternativa documentada:** Si el proyecto se despliega en otro equipo Windows donde el kernel WSL2 no exponga `/lib/modules` o `openvswitch.ko`, el plano de datos se ejecutará en una VM Linux (Ubuntu 22.04 LTS) o con OVS en modo userspace (`datapath_type=netdev`), manteniendo sin cambios el controlador Ryu y la API FastAPI.
2. **Topología mínima inicial (Etapa 2):**
   - 1 controlador SDN (`ryu-manager 4.34`, puerto OpenFlow `6653/tcp`, API REST interna `8080/tcp`).
   - 1 switch Open vSwitch (`s1`, `protocols=OpenFlow13`).
   - 2 hosts (`h1` `10.0.0.1/24`, `h2` `10.0.0.2/24`).
   - Red Docker aislada para comunicación entre servicios.

## 5. Estimación de recursos y conflictos de puertos locales

### Consumo estimado (Etapas 1–6)

| Componente | Imagen base | RAM estimada |
|---|---|---|
| Switch / Mininet + OVS | `ubuntu:22.04` | ~150–250 MB |
| Controlador SDN (Ryu 4.34) | `python:3.9-slim` | ~80–120 MB |
| Backend API (FastAPI) | `python:3.11-slim` | ~100–150 MB |
| Frontend (React) | `node:20-alpine` / `nginx:alpine` | ~50–100 MB |
| Persistencia inicial | SQLite (archivo local) | 0 MB extra |
| **Total base estimado** | — | **~400–620 MB** |

*(Prometheus y Grafana se incorporarán recién en la Etapa 7, sumando ~300–500 MB adicionales).*

### Puertos ocupados detectados en el host

En la verificación actual del entorno hay otros contenedores activos ocupando los puertos `5432`, `8000` y `8080` del host. Por ello, en la Etapa 1 se configurarán puertos no conflictivos mediante `.env` (por ejemplo, `8001` para FastAPI, `8081` para la API REST de Ryu si se expone al host, y `5173`/`3000` para el frontend).

## 6. Criterio de salida de Etapa 0

- [x] Alcance y funcionalidades obligatorias confirmados.
- [x] Docker Desktop y WSL2 verificados en Windows 11.
- [x] Capacidades de red (`openvswitch.ko`, `veth`, namespaces, `pingall`) comprobadas empíricamente.
- [x] Compatibilidad Mininet + Open vSwitch `2.17.12` + Ryu `4.34` + OpenFlow 1.3 validada.
- [x] Topología mínima, estimación de recursos y alternativa Linux documentadas.
