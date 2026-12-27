# Etapa 12 — Autenticación y roles avanzados

**Fecha de validación:** 2026-12-27  
**Estado:** Aprobada (H11 cumplido)

## 1. Directorio persistente y refresh tokens

- **Persistencia en SQLite ([backend/app/users.py](../backend/app/users.py)):**
  - Tablas `users` y `refresh_tokens` sobre el volumen `netcontrol-data` (`/app/data/netcontrol.db`).
  - Siembra automática de las cuentas iniciales (`admin`, `observer`) desde `.env`.
- **Ciclo de tokens ([backend/app/auth.py](../backend/app/auth.py), [backend/app/main.py](../backend/app/main.py)):**
  - `POST /api/v1/auth/login` emite `access_token` (`HS256`) y `refresh_token` (`jti` único registrado).
  - `POST /api/v1/auth/refresh` rota el `refresh_token`, revoca el anterior y emite nuevos tokens.
  - `POST /api/v1/auth/logout` revoca el `refresh_token` y audita la salida.

## 2. Roles granulares y gestión de usuarios

- **Roles:**
  - `administrador`: acceso total (usuarios, auditoría, políticas y lectura).
  - `operador`: puede consultar topología/métricas y crear/eliminar/revertir políticas, sin acceso a `/api/v1/users` ni `/api/v1/audit` (`403`).
  - `observador`: solo lectura (`403` en modificaciones y administración).
- **CRUD de usuarios:** `GET /api/v1/users`, `POST /api/v1/users`, `PATCH /api/v1/users/{username}` (cambio de rol, activación/deshabilitación y contraseña) y `DELETE /api/v1/users/{username}`, con auditoría completa (`CREATE_USER`, `UPDATE_USER`, `DELETE_USER`).
- **Interfaz React ([frontend/src/App.jsx](../frontend/src/App.jsx), [frontend/src/api.js](../frontend/src/api.js)):** pestaña **Usuarios** para administradores y renovación automática de `access_token` vía `refresh_token`.

## 3. Evidencia de pruebas

- `docker compose exec -T backend pytest -v`: **15/15 passed** en `1.11s`, incluyendo ciclo de vida completo de usuarios, rotación y revocación de `refresh_token`, expiración de `access_token` y permisos del rol `operador`.
- `vite build`: compilado en `492ms`.
