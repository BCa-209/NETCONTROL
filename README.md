# NETCONTROL

Plataforma académica de administración, monitorización y automatización de redes mediante APIs REST y SDN (OpenFlow 1.3, Open vSwitch, Mininet, Ryu, FastAPI, React, Prometheus y Grafana).

## Estructura del repositorio

```text
NETCONTROL/
├── backend/            # API REST FastAPI, JWT/RBAC, SQLite audit y /metrics
├── client/             # Directorio reservado para scripts de cliente
├── controller/         # Controlador SDN Ryu 4.34 (OpenFlow 1.3)
├── docs/               # Documentación, manuales, casos de uso y evidencias
├── experiments/        # Scripts y resultados de experimentos comparativos
├── frontend/           # Panel web React + Nginx proxy
├── monitoring/         # Configuración de Prometheus, alertas y dashboards Grafana
├── server/             # Directorio reservado para scripts de servidor
├── switch/             # Topología Mininet + Open vSwitch 2.17.12
├── .env.example        # Plantilla de variables de entorno
├── .gitignore          # Exclusiones de Git (incluye .env y datos locales)
└── docker-compose.yml  # Orquestación completa de los 6 servicios
```

## Requisitos previos

- Windows 11 con WSL2 habilitado (`docker-desktop`) o host Linux con Docker + módulo `openvswitch`.
- Docker Desktop `>= 28.x` y Git `>= 2.x`.

## Inicio rápido

1. Crear `.env` desde la plantilla:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Construir e iniciar toda la plataforma:
   ```powershell
   docker compose up -d --build
   ```
3. Verificar estado, laboratorio y pruebas unitarias:
   ```powershell
   docker compose ps
   docker compose exec -T switch /app/verify_lab.sh
   docker compose exec -T backend pytest -v
   ```

## Accesos de la plataforma

| Servicio | URL | Credenciales por defecto (`.env`) |
|---|---|---|
| Panel Web (React) | `http://localhost:5173` | `admin` / `admin123` · `observer` / `observer123` |
| API REST (Swagger) | `http://localhost:8010/docs` | Token Bearer (`/api/v1/auth/login`) |
| Controlador Ryu REST | `http://localhost:8081/stats/switches` | — |
| Prometheus | `http://localhost:9090` | — |
| Grafana | `http://localhost:3000` | `admin` / `admin` |

## Comandos de operación

- **Apagar servicios (conservando volumen de auditoría):** `docker compose down`
- **Reconstruir topología Mininet/OVS:** `docker compose restart switch`
- **Ejecutar experimentos comparativos:** `powershell -ExecutionPolicy Bypass -File experiments\run_experiments.ps1`

Para la guía completa de arquitectura, endpoints y usuario, consultar [Manual de instalación y usuario](docs/13_manual_usuario_y_despliegue.md).
