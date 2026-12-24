# Manual de instalación, arquitectura y usuario — NETCONTROL

## 1. Arquitectura física y lógica

```mermaid
flowchart TB
    User["Usuario (Administrador / Observador)"] -->|HTTP :5173| FE["Frontend React + Nginx<br/>(netcontrol-frontend)"]
    FE -->|Proxy /api/| API["Backend FastAPI + JWT + SQLite<br/>(netcontrol-backend :8010)"]
    API -->|REST :8080| CTRL["Controlador SDN Ryu 4.34<br/>(netcontrol-controller :8081 / :6653)"]
    CTRL <-->|OpenFlow 1.3 :6653| SW["Open vSwitch 2.17.12 + Mininet<br/>(netcontrol-switch)"]
    PROM["Prometheus :9090"] -->|Scrape /metrics cada 5s| API
    GRAF["Grafana :3000"] -->|PromQL| PROM
```

- **Plano de presentación:** React `18.3.1` + Vite servido por `nginx:alpine`.
- **Plano de aplicación y seguridad:** FastAPI `0.115.6` con autenticación JWT (`HS256`), contraseñas PBKDF2-HMAC-SHA256, RBAC (`administrador` / `observador`) y auditoría persistente en SQLite (`/app/data/netcontrol.db`).
- **Plano de control SDN:** Ryu `4.34` (`simple_switch_13`, `ofctl_rest`, `rest_topology`, `NetcontrolMonitorApp`).
- **Plano de datos:** Mininet + Open vSwitch `2.17.12` en contenedor Linux (`ubuntu:22.04`, `privileged: true`, `/lib/modules:/lib/modules:ro`).
- **Plano de observabilidad:** Prometheus `v2.55.1` + Grafana `11.3.0`.

---

## 2. Topología y direccionamiento

```mermaid
flowchart LR
    CTRL["Ryu 4.34<br/>172.19.x.x:6653"] -.->|OpenFlow 1.3| S1["Switch OVS s1<br/>dpid: 0000000000000001"]
    H1["Host h1<br/>10.0.0.1/24<br/>00:00:00:00:00:01"] <-->|s1-eth1| S1
    H2["Host h2<br/>10.0.0.2/24<br/>00:00:00:00:00:02"] <-->|s1-eth2| S1
```

| Elemento | Identificador / Interfaz | Dirección IP / MAC | Puerto |
|---|---|---|---|
| Controlador Ryu | `netcontrol-controller` | Red `netcontrol-net` | `6653/tcp` (OF), `8081->8080/tcp` (REST) |
| Switch OVS | `s1` (`0000000000000001`) | `OpenFlow13`, modo `secure` | `s1-eth1`, `s1-eth2` |
| Host `h1` | `h1-eth0` | `10.0.0.1/24` / `00:00:00:00:00:01` | Conectado a `s1-eth1` |
| Host `h2` | `h2-eth0` | `10.0.0.2/24` / `00:00:00:00:00:02` | Conectado a `s1-eth2` |

---

## 3. Instalación y despliegue reproducible

### Requisitos previos

- Windows 11 con WSL2 habilitado (`docker-desktop`) o host Linux con Docker Engine + módulo `openvswitch`.
- Docker Desktop `>= 28.x` y Docker Compose v2.
- Git `>= 2.x`.

### Pasos de instalación

1. Clonar el repositorio:
   ```powershell
   git clone https://github.com/BCa-209/NETCONTROL.git
   cd NETCONTROL
   ```
2. Crear el archivo `.env` a partir de la plantilla:
   ```powershell
   Copy-Item .env.example .env
   ```
   Editar `ADMIN_PASSWORD`, `OBSERVER_PASSWORD` y `JWT_SECRET` si se desea personalizar credenciales.
3. Construir e iniciar toda la plataforma:
   ```powershell
   docker compose up -d --build
   ```
4. Verificar que los 6 servicios estén activos y saludables:
   ```powershell
   docker compose ps
   docker compose exec -T switch /app/verify_lab.sh
   docker compose exec -T backend pytest -v
   ```

---

## 4. Variables de entorno (`.env.example`)

| Variable | Valor por defecto | Descripción |
|---|---|---|
| `APP_NAME` | `NETCONTROL` | Nombre de la aplicación |
| `APP_ENV` | `development` | Entorno de ejecución |
| `BACKEND_PORT` | `8010` | Puerto expuesto para FastAPI |
| `FRONTEND_PORT` | `5173` | Puerto expuesto para el panel React |
| `RYU_REST_PORT` | `8081` | Puerto expuesto para la API REST de Ryu |
| `RYU_OF_PORT` | `6653` | Puerto OpenFlow 1.3 |
| `PROMETHEUS_PORT` | `9090` | Puerto de Prometheus |
| `GRAFANA_PORT` | `3000` | Puerto de Grafana |
| `TOPOLOGY_MODE` | `controller` | `controller` (SDN) o `standalone` |
| `OPENFLOW_VERSION` | `OpenFlow13` | Versión de protocolo OpenFlow |
| `JWT_SECRET` | `change-me-in-local-env` | Clave de firma JWT (`HS256`) |
| `JWT_EXPIRE_MINUTES` | `60` | Duración del token JWT en minutos |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | `admin` / — | Credenciales de rol `administrador` |
| `OBSERVER_USERNAME` / `OBSERVER_PASSWORD` | `observer` / — | Credenciales de rol `observador` |

---

## 5. Referencia de endpoints REST (`http://localhost:8010`)

Documentación interactiva disponible en `http://localhost:8010/docs` (OpenAPI/Swagger).

| Método | Ruta | Rol mínimo | Descripción |
|---|---|---|---|
| `GET` | `/api/v1/health` | Público | Estado del backend |
| `GET` | `/metrics` | Público | Métricas en formato Prometheus |
| `POST` | `/api/v1/auth/login` | Público | Autenticación y emisión de JWT |
| `GET` | `/api/v1/auth/me` | Autenticado | Perfil y rol del usuario actual |
| `GET` | `/api/v1/controller/status` | Observador | Estado del controlador Ryu |
| `GET` | `/api/v1/topology` | Observador | Topología normalizada (switches, hosts, enlaces) |
| `GET` | `/api/v1/nodes` | Observador | Inventario de dispositivos |
| `GET` | `/api/v1/flows` | Observador | Reglas OpenFlow por switch |
| `GET` | `/api/v1/events` | Observador | Eventos operativos recientes |
| `GET` | `/api/v1/metrics/summary` | Observador | Resumen JSON de métricas reales |
| `GET` | `/api/v1/policies` | Observador | Lista de políticas y verificación |
| `POST` | `/api/v1/policies` | Administrador | Crea, instala y verifica una política |
| `DELETE` | `/api/v1/policies/{id}` | Administrador | Elimina y verifica la retirada |
| `POST` | `/api/v1/policies/reset` | Administrador | Restaura el estado inicial |
| `GET` | `/api/v1/audit` | Administrador | Historial persistente de auditoría |

---

## 6. Manual de usuario

1. Abrir el panel web en `http://localhost:5173`.
2. Iniciar sesión con usuario `admin` (acceso total) o `observer` (solo lectura).
3. En **Resumen**, comprobar el estado del controlador (`Conectado`), switches activos, flujos OpenFlow y políticas.
4. En **Topología e Inventario**, hacer clic sobre los nodos del diagrama SVG para inspeccionar DPID, puertos y direcciones MAC.
5. En **Políticas** (solo `administrador`):
   - Completar nombre, IP origen (`10.0.0.1`), IP destino (`10.0.0.2`), acción (`deny` / `allow`), protocolo y prioridad.
   - Pulsar **Instalar y verificar**: el sistema confirma solo tras verificar la regla en el switch.
   - Para revertir, usar **Eliminar** en la fila o **Restaurar estado inicial**.
6. En **Auditoría** (solo `administrador`), revisar quién ejecutó cada operación, sobre qué recurso y su resultado.
7. Para dashboards históricos, abrir Grafana en `http://localhost:3000` (`admin` / `admin`) -> carpeta **NETCONTROL**.

---

## 7. Índice de evidencias por etapa

- Etapa 0 (Viabilidad): [04_etapa0_viabilidad_tecnica.md](04_etapa0_viabilidad_tecnica.md)
- Etapa 2 (Laboratorio): [05_etapa2_laboratorio_red.md](05_etapa2_laboratorio_red.md)
- Etapa 3 (Controlador SDN): [06_etapa3_controlador_sdn.md](06_etapa3_controlador_sdn.md)
- Etapa 4 (Backend API): [07_etapa4_backend_api.md](07_etapa4_backend_api.md)
- Etapa 5 (Políticas): [08_etapa5_gestion_politicas.md](08_etapa5_gestion_politicas.md)
- Etapa 6 (Frontend): [09_etapa6_frontend.md](09_etapa6_frontend.md)
- Etapa 7 (Observabilidad): [10_etapa7_observabilidad.md](10_etapa7_observabilidad.md)
- Etapa 8 (Seguridad y auditoría): [11_etapa8_seguridad_auditoria.md](11_etapa8_seguridad_auditoria.md)
- Etapa 9 (Experimentos): [12_etapa9_experimentos.md](12_etapa9_experimentos.md) y [results.json](../experiments/results.json)
