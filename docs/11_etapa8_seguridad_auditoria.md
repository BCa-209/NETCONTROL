# Etapa 8 — Seguridad y auditoría

**Fecha de validación:** 2026-12-24  
**Estado:** Aprobada (RBAC y trazabilidad verificados)

## 1. Autenticación y control de acceso (RBAC)

- **Autenticación ([backend/app/auth.py](../backend/app/auth.py)):**
  - Contraseñas derivadas con **PBKDF2-HMAC-SHA256** (`100,000` iteraciones) y verificación en tiempo constante (`hmac.compare_digest`).
  - Tokens **JWT (`HS256`)** emitidos en `POST /api/v1/auth/login` con expiración configurable (`JWT_EXPIRE_MINUTES`).
  - Secretos y credenciales inyectados exclusivamente vía variables de entorno (`.env`, excluido de Git).
- **Roles y permisos:**
  - `administrador`: lectura completa, creación/eliminación/reversión de políticas y consulta de auditoría (`GET /api/v1/audit`).
  - `observador`: lectura de controlador, topología, nodos, flujos, políticas, eventos y métricas; rechazado con `HTTP 403` en operaciones de modificación y auditoría.
  - Solicitudes sin token válido: rechazadas con `HTTP 401`.

## 2. Auditoría persistente en SQLite

- Implementada en [backend/app/audit.py](../backend/app/audit.py) sobre volumen persistente `netcontrol-data` (`/app/data/netcontrol.db`).
- Registra `username`, `role`, `operation` (`LOGIN`, `CREATE_POLICY`, `DELETE_POLICY`, `RESET_POLICIES`), `resource`, `result` (`SUCCESS`/`FAILED`/`DENIED`), `detail` y `timestamp`.
- Integrada en el panel React ([frontend/src/App.jsx](../frontend/src/App.jsx)) con login real JWT y pestaña **Auditoría** para administradores.

## 3. Evidencia de pruebas

- **Suite unitaria (`pytest -v`):** **13/13 passed** (`test_api.py`, `test_policies.py`, `test_security.py`).
- **Verificación RBAC en vivo (`http://localhost:8010`):**
  - Sin token `GET /api/v1/policies` -> `401`.
  - Rol `observador` `POST /api/v1/policies` -> `403`.
  - Rol `administrador` `POST /api/v1/policies` -> `201` (`verified=True`), `DELETE /api/v1/policies/1` -> `200`, `GET /api/v1/audit` -> registros `DELETE_POLICY:SUCCESS`, `CREATE_POLICY:SUCCESS`, `LOGIN:SUCCESS`.
