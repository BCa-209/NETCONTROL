# Manual de instalación, arquitectura y usuario — NETCONTROL

## 1. Arquitectura física y lógica

```mermaid
flowchart TB
    User["Usuario (Admin / Operador / Observador)"] -->|HTTP :5173| FE["Frontend React + Nginx<br/>(netcontrol-frontend)"]
    FE -->|Proxy /api/| API["Backend FastAPI + JWT/Refresh + SQLite<br/>(netcontrol-backend :8010)"]
    API -->|REST + Failover| CTRL1["Ryu 4.34 MASTER<br/>(netcontrol-controller :8081 / :6653)"]
    API -->|REST + Failover| CTRL2["Ryu 4.34 SLAVE<br/>(netcontrol-controller-2 :8082 / :6654)"]
    CTRL1 <-->|OpenFlow 1.3| SW["Mininet + OVS 2.17.12<br/>s1---s2---s3 (netcontrol-switch)"]
    CTRL2 <-->|OpenFlow 1.3| SW
    PROM["Prometheus :9090<br/>(TSDB persistente)"] -->|Scrape /metrics cada 5s| API
    PROM -->|Alertas| AM["Alertmanager :9093"]
    AM -->|Webhook /api/v1/alerts/webhook| API
    GRAF["Grafana :3000<br/>(Dashboards Tráfico/Salud/SLA)"] -->|PromQL| PROM
```

- **Plano de presentación:** React `18.3.1` + Vite servido por `nginx:alpine`.
- **Plano de aplicación, seguridad y anomalías:** FastAPI `0.11.0` con JWT (`access` + `refresh_token` rotativo), PBKDF2-HMAC-SHA256, RBAC granular (`administrador`, `operador`, `observador`), CRUD de usuarios, auditoría en SQLite (`netcontrol-data`), detector estadístico de anomalías y orquestación atómica multi-switch.
- **Plano de control SDN:** Clúster de 2 controladores Ryu `4.34` (`controller` `MASTER` y `controller-2` `SLAVE`) con negociación `OFPRoleRequest` en OpenFlow 1.3 y conteo `Packet-In`.
- **Plano de datos:** Mininet + Open vSwitch `2.17.12` en contenedor Linux (`ubuntu:22.04`, `privileged: true`, `/lib/modules:/lib/modules:ro`), con perfil distribuido `s1`---`s2`---`s3` (o `minimal` con `s1`).
- **Plano de observabilidad:** Prometheus `v2.55.1` + Alertmanager `v0.27.0` + Grafana `11.3.0` con volúmenes persistentes (`prometheus-data`, `grafana-data`).

---

## 2. Topología distribuida y direccionamiento (`TOPOLOGY_PROFILE=distributed`)

```mermaid
flowchart LR
    C1["Ryu 1 (MASTER) :6653"] -.-> S1["s1 (dpid 1)"]
    C1 -.-> S2["s2 (dpid 2)"]
    C1 -.-> S3["s3 (dpid 3)"]
    C2["Ryu 2 (SLAVE) :6653"] -.-> S1
    C2 -.-> S2
    C2 -.-> S3
    S1 <-->|trunk| S2 <-->|trunk| S3
    H1["h1 (10.0.0.1/24)"] <--> S1
    H2["h2 (10.0.0.2/24)"] <--> S2
    H3["h3 (10.0.0.3/24)"] <--> S3
```

| Elemento | Identificador / Interfaz | Dirección IP / MAC | Conexión |
|---|---|---|---|
| Controlador 1 | `netcontrol-controller` (`MASTER`) | Red `netcontrol-net` | `6653/tcp` (OF), `8081->8080/tcp` |
| Controlador 2 | `netcontrol-controller-2` (`SLAVE`) | Red `netcontrol-net` | `6654->6653/tcp`, `8082->8080/tcp` |
| Switches OVS | `s1`, `s2`, `s3` (`dpid` `1`, `2`, `3`) | `OpenFlow13`, modo `secure` | `s1---s2---s3` |
| Host `h1` | `h1-eth0` | `10.0.0.1/24` / `00:00:00:00:00:01` | Conectado a `s1` |
| Host `h2` | `h2-eth0` | `10.0.0.2/24` / `00:00:00:00:00:02` | Conectado a `s2` |
| Host `h3` | `h3-eth0` | `10.0.0.3/24` / `00:00:00:00:00:03` | Conectado a `s3` |

---

## 3. Instalación y despliegue reproducible

1. Clonar el repositorio:
   ```powershell
   git clone https://github.com/BCa-209/NETCONTROL.git
   cd NETCONTROL
   ```
2. Crear `.env` desde la plantilla:
   ```powershell
   Copy-Item .env.example .env
   ```
3. Construir e iniciar los 8 servicios:
   ```powershell
   docker compose up -d --build
   ```
4. Verificar servicios, conectividad multi-switch y pruebas unitarias (**19/19**):
   ```powershell
   docker compose ps
   docker compose exec -T switch /app/verify_lab.sh
   docker compose exec -T backend pytest -v
   ```

---

## 4. Variables de entorno (`.env.example`)

| Variable | Valor por defecto | Descripción |
|---|---|---|
| `BACKEND_PORT` / `FRONTEND_PORT` | `8010` / `5173` | Puertos expuestos de API y panel React |
| `RYU_REST_PORT` / `RYU_OF_PORT` | `8081` / `6653` | Controlador primario |
| `RYU_REST_PORT_2` / `RYU_OF_PORT_2` | `8082` / `6654` | Controlador secundario |
| `PROMETHEUS_PORT` / `ALERTMANAGER_PORT` / `GRAFANA_PORT` | `9090` / `9093` / `3000` | Pila de observabilidad |
| `TOPOLOGY_PROFILE` / `TOPOLOGY_MODE` | `distributed` / `controller` | Perfil `distributed` (`s1-s2-s3`) o `minimal` (`s1`) |
| `CONTROLLER_HOSTS` / `CONTROLLER_REST_URLS` | `controller,controller-2` | Clúster multi-controlador y failover |
| `JWT_SECRET` / `JWT_EXPIRE_MINUTES` | — / `60` | Firma JWT (`HS256`) y vigencia |
| `ADMIN_USERNAME` / `OBSERVER_USERNAME` | `admin` / `observer` | Cuentas iniciales sembradas en SQLite |

---

## 5. Referencia de endpoints REST (`http://localhost:8010/docs`)

| Método | Ruta | Rol mínimo | Descripción |
|---|---|---|---|
| `GET` | `/api/v1/health` · `/metrics` | Público | Salud del backend y métricas Prometheus |
| `POST` | `/api/v1/alerts/webhook` | Público (interno) | Receptor de alertas desde Alertmanager |
| `POST` | `/api/v1/auth/login` · `/refresh` | Público | Login y rotación de `refresh_token` |
| `POST` | `/api/v1/auth/logout` · `GET /auth/me` | Autenticado | Cierre de sesión y perfil actual |
| `GET` | `/api/v1/controller/status` | Observador | Estado del clúster (`MASTER`/`SLAVE`) |
| `GET` | `/api/v1/topology` · `/nodes` · `/flows` | Observador | Topología multi-switch, enlaces y flujos |
| `GET` | `/api/v1/events` · `/alerts` · `/metrics/summary` | Observador | Eventos, alertas y resumen de métricas |
| `GET` | `/api/v1/anomalies` · `POST /anomalies/scan` | Observador | Anomalías detectadas y análisis bajo demanda |
| `POST` | `/api/v1/anomalies/{id}/approve` · `/dismiss` | Operador | Aprueba mitigación asistida o descarta alerta |
| `GET` | `/api/v1/policies` | Observador | Lista de políticas y verificación multi-switch |
| `POST` / `DELETE` | `/api/v1/policies` · `/policies/reset` | Operador | Orquestación atómica multi-switch con rollback |
| `GET` | `/api/v1/audit` | Administrador | Historial persistente de auditoría |
| `GET/POST/PATCH/DELETE` | `/api/v1/users` | Administrador | Gestión CRUD de cuentas y roles |

---

## 6. Manual de usuario

1. Abrir `http://localhost:5173` e iniciar sesión (`admin` acceso total, `operador` gestión de políticas/anomalías, `observador` solo lectura).
2. En **Topología e Inventario**, visualizar los 3 switches (`s1`, `s2`, `s3`), enlaces inter-switch y hosts.
3. En **Políticas**, marcar **Orquestar en todos los switches (distribuida)** para instalar y verificar reglas transversalmente en `s1`, `s2` y `s3` de forma atómica.
4. En **Anomalías**, revisar ráfagas estadísticas detectadas y usar **Aprobar** para aplicar la mitigación sugerida o **Descartar**.
5. En **Usuarios** y **Auditoría** (solo `administrador`), crear/deshabilitar cuentas, cambiar roles y auditar todas las operaciones.
6. En Grafana (`http://localhost:3000`, `admin`/`admin`), consultar los 3 dashboards: *Tráfico de Red SDN*, *Disponibilidad y Salud SDN* y *SLA, Latencia API y Packet-In*.

---

## 7. Índice de evidencias por etapa

- Etapas 0–9: [04_etapa0](04_etapa0_viabilidad_tecnica.md) a [12_etapa9_experimentos.md](12_etapa9_experimentos.md) y [results.json](../experiments/results.json)
- Etapa 11 (Observabilidad avanzada): [13_etapa11_observabilidad_avanzada.md](13_etapa11_observabilidad_avanzada.md)
- Etapa 12 (Autenticación y roles avanzados): [14_etapa12_autenticacion_avanzada.md](14_etapa12_autenticacion_avanzada.md)
- Etapa 13 (Detección de anomalías): [15_etapa13_deteccion_anomalias.md](15_etapa13_deteccion_anomalias.md)
- Etapa 14 (Múltiples controladores): [16_etapa14_multiples_controladores.md](16_etapa14_multiples_controladores.md)
- Etapa 15 (Gestión distribuida): [17_etapa15_gestion_distribuida.md](17_etapa15_gestion_distribuida.md)
