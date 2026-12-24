# NETCONTROL

Plataforma académica de administración, monitorización y automatización de redes mediante APIs REST y SDN (OpenFlow 1.3, Open vSwitch, Mininet, Ryu, FastAPI y React).

## Estructura del repositorio

```text
NETCONTROL/
├── backend/            # API REST con FastAPI (Etapa 4+)
├── client/             # Scripts auxiliares de cliente / pruebas de host
├── controller/         # Controlador SDN Ryu 4.34 / OpenFlow 1.3 (Etapa 3+)
├── docs/               # Documentación, casos de uso, roadmap y evidencias
├── frontend/           # Panel web React (Etapa 6+)
├── server/             # Scripts auxiliares de servidor / pruebas de tráfico
├── switch/             # Topología Mininet y Open vSwitch (Etapa 2+)
├── .env.example        # Plantilla de variables de entorno
├── .gitignore          # Exclusiones de Git (incluye .env y datos locales)
└── docker-compose.yml  # Orquestación de servicios y límites de recursos
```

## Requisitos previos

- Windows 11 con WSL2 habilitado (`docker-desktop`).
- Docker Desktop (`>= 28.x`) con backend WSL2.
- Git (`>= 2.x`).

## Configuración inicial

1. Copiar la plantilla de variables de entorno (si aún no existe `.env`):
   ```powershell
   Copy-Item .env.example .env
   ```
2. Ajustar puertos en `.env` si hubiera conflictos en el host (por defecto: `BACKEND_PORT=8010`, `FRONTEND_PORT=5173`, `RYU_REST_PORT=8081`, `RYU_OF_PORT=6653`).

## Comandos de inicio y apagado

- **Iniciar servicios en segundo plano:**
  ```powershell
  docker compose up -d
  ```
- **Verificar estado y consumo de recursos:**
  ```powershell
  docker compose ps
  docker stats --no-stream
  ```
- **Ver logs:**
  ```powershell
  docker compose logs -f
  ```
- **Verificar el laboratorio de red (OVS + Mininet + ping h1 <-> h2):**
  ```powershell
  docker compose exec switch /app/verify_lab.sh
  ```
- **Reconstruir la topología del laboratorio:**
  ```powershell
  docker compose restart switch
  ```
- **Detener y limpiar contenedores/red:**
  ```powershell
  docker compose down
  ```

## Límites de recursos configurados

Para mantener el consumo de Docker/WSL2 controlado (por debajo del límite recomendado de 4 GB de RAM):

| Servicio | Límite RAM (`mem_limit`) | Límite CPU (`cpus`) | Etapa |
|---|---|---|---|
| `smoke-api` (servicio inicial) | `128m` | `0.5` | Etapa 1 |
| `switch` (Mininet + OVS) | `512m` (planificado) | `1.0` (planificado) | Etapa 2 |
| `controller` (Ryu 4.34) | `256m` (planificado) | `0.5` (planificado) | Etapa 3 |
| `backend` (FastAPI) | `256m` (planificado) | `0.5` (planificado) | Etapa 4 |
| `frontend` (React) | `128m` (planificado) | `0.5` (planificado) | Etapa 6 |

La documentación completa se encuentra en [`docs/`](docs/README.md).
