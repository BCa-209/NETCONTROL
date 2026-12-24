# Etapa 6 — Frontend (Panel React)

**Fecha de validación:** 2026-12-24  
**Estado:** Aprobada (H6 cumplido)

## 1. Implementación del panel web

Construido en [frontend/](../frontend/) con React `18.3.1`, Vite `5.4.11` y servido con `nginx:alpine` + proxy inverso `/api/` hacia `http://backend:8001`:

- [frontend/src/App.jsx](../frontend/src/App.jsx):
  - Pantalla de inicio de sesión visual por rol (`administrador` / `observador`).
  - Barra superior con estado del controlador en vivo, selector de refresco automático cada `5s` y refresco manual.
  - Vistas: **Resumen**, **Topología e Inventario**, **Políticas** (crear, verificar, eliminar y restaurar estado inicial) y **Eventos**.
- [frontend/src/components/TopologyView.jsx](../frontend/src/components/TopologyView.jsx): diagrama SVG interactivo con controlador Ryu, switches OVS, puertos/hosts y panel de detalle al seleccionar elementos.
- [frontend/src/api.js](../frontend/src/api.js): cliente `fetch` con manejo uniforme de errores de la API.
- [frontend/nginx.conf](../frontend/nginx.conf) y [frontend/Dockerfile](../frontend/Dockerfile): build multi-stage (`node:20-alpine` -> `nginx:alpine`).

## 2. Evidencia de verificación

- **Build de producción:** `vite build` completado en `462ms`.
- **Acceso web (`http://localhost:5173/`):** HTTP `200`.
- **Proxy inverso (`http://localhost:5173/api/v1/controller/status`):** HTTP `200` con `status: "connected"`, `switches_count: 1`, `switch_ids: [1]`.
- **Consumo de recursos medido (`docker stats --no-stream`):**
  - `netcontrol-controller`: `38.12MiB / 256MiB`
  - `netcontrol-switch`: `196.6MiB / 512MiB`
  - `netcontrol-backend`: `39.4MiB / 256MiB`
  - `netcontrol-frontend`: `13.66MiB / 128MiB`
  - **Total de la plataforma:** ~288 MiB.
