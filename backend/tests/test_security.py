"""Pruebas de autenticación JWT (access/refresh), RBAC granular, ciclo de vida de usuarios y auditoría."""

from datetime import datetime, timedelta, timezone

import jwt
from fastapi.testclient import TestClient

from app.auth import ALGORITHM
from app.config import settings
from app.main import app, get_ryu_client
from app.policies import policy_store
from app.users import user_store
from tests.test_policies import StatefulFakeRyuClient


def _login_full(client: TestClient, username: str, password: str) -> dict:
    res = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
    )
    assert res.status_code == 200
    return res.json()


def _login(client: TestClient, username: str, password: str) -> str:
    return _login_full(client, username, password)["access_token"]


def test_unauthenticated_requests_are_rejected_with_401():
    client = TestClient(app)
    assert client.get("/api/v1/controller/status").status_code == 401
    assert client.get("/api/v1/topology").status_code == 401
    assert client.get("/api/v1/policies").status_code == 401
    assert client.get("/api/v1/audit").status_code == 401
    assert client.get("/api/v1/users").status_code == 401
    assert (
        client.post(
            "/api/v1/policies",
            json={
                "name": "unauth",
                "dpid": 1,
                "src_ip": "10.0.0.1",
                "dst_ip": "10.0.0.2",
                "action": "deny",
                "priority": 100,
                "protocol": "icmp",
            },
        ).status_code
        == 401
    )


def test_invalid_credentials_return_401():
    client = TestClient(app)
    res = client.post(
        "/api/v1/auth/login",
        json={"username": settings.admin_username, "password": "wrong-password"},
    )
    assert res.status_code == 401


def test_expired_access_token_returns_401():
    client = TestClient(app)
    expired = jwt.encode(
        {
            "sub": settings.admin_username,
            "role": "administrador",
            "type": "access",
            "exp": int((datetime.now(timezone.utc) - timedelta(minutes=5)).timestamp()),
        },
        settings.jwt_secret,
        algorithm=ALGORITHM,
    )
    res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert res.status_code == 401


def test_observer_can_read_but_cannot_modify_or_view_audit():
    fake = StatefulFakeRyuClient()
    app.dependency_overrides[get_ryu_client] = lambda: fake
    try:
        client = TestClient(app)
        obs_token = _login(client, settings.observer_username, settings.observer_password)
        headers = {"Authorization": f"Bearer {obs_token}"}

        assert client.get("/api/v1/controller/status", headers=headers).status_code == 200
        assert client.get("/api/v1/policies", headers=headers).status_code == 200
        assert client.get("/api/v1/events", headers=headers).status_code == 200

        create_res = client.post(
            "/api/v1/policies",
            headers=headers,
            json={
                "name": "obs-forbidden",
                "dpid": 1,
                "src_ip": "10.0.0.1",
                "dst_ip": "10.0.0.2",
                "action": "deny",
                "priority": 100,
                "protocol": "icmp",
            },
        )
        assert create_res.status_code == 403
        assert client.delete("/api/v1/policies/1", headers=headers).status_code == 403
        assert client.post("/api/v1/policies/reset", headers=headers).status_code == 403
        assert client.get("/api/v1/audit", headers=headers).status_code == 403
        assert client.get("/api/v1/users", headers=headers).status_code == 403
    finally:
        app.dependency_overrides.clear()


def test_admin_operations_succeed_and_are_audited():
    policy_store.clear()
    fake = StatefulFakeRyuClient()
    app.dependency_overrides[get_ryu_client] = lambda: fake
    try:
        client = TestClient(app)
        admin_token = _login(client, settings.admin_username, settings.admin_password)
        headers = {"Authorization": f"Bearer {admin_token}"}

        create_res = client.post(
            "/api/v1/policies",
            headers=headers,
            json={
                "name": "audit-test-rule",
                "dpid": 1,
                "src_ip": "10.0.0.1",
                "dst_ip": "10.0.0.2",
                "action": "deny",
                "priority": 200,
                "protocol": "icmp",
            },
        )
        assert create_res.status_code == 201
        pid = create_res.json()["id"]

        assert client.delete(f"/api/v1/policies/{pid}", headers=headers).status_code == 200

        audit_res = client.get("/api/v1/audit", headers=headers)
        assert audit_res.status_code == 200
        logs = audit_res.json()["logs"]
        ops = [item["operation"] for item in logs]
        assert "CREATE_POLICY" in ops
        assert "DELETE_POLICY" in ops
        assert any(item["username"] == settings.admin_username and item["result"] == "SUCCESS" for item in logs)
    finally:
        app.dependency_overrides.clear()
        policy_store.clear()


def test_user_lifecycle_operator_role_and_refresh_revocation():
    policy_store.clear()
    fake = StatefulFakeRyuClient()
    app.dependency_overrides[get_ryu_client] = lambda: fake
    test_username = "op_test_user"
    user_store.delete_user(test_username)
    try:
        client = TestClient(app)
        admin_token = _login(client, settings.admin_username, settings.admin_password)
        admin_headers = {"Authorization": f"Bearer {admin_token}"}

        # 1. Crear usuario con rol operador
        create_u = client.post(
            "/api/v1/users",
            headers=admin_headers,
            json={"username": test_username, "password": "opPassword1", "role": "operador"},
        )
        assert create_u.status_code == 201
        assert create_u.json()["role"] == "operador"

        # 2. Operador puede crear políticas pero no ver usuarios ni auditoría
        op_tokens = _login_full(client, test_username, "opPassword1")
        op_headers = {"Authorization": f"Bearer {op_tokens['access_token']}"}
        assert client.get("/api/v1/users", headers=op_headers).status_code == 403
        assert client.get("/api/v1/audit", headers=op_headers).status_code == 403

        pol_res = client.post(
            "/api/v1/policies",
            headers=op_headers,
            json={
                "name": "op-rule",
                "dpid": 1,
                "src_ip": "10.0.0.1",
                "dst_ip": "10.0.0.2",
                "action": "deny",
                "priority": 180,
                "protocol": "icmp",
            },
        )
        assert pol_res.status_code == 201
        client.delete(f"/api/v1/policies/{pol_res.json()['id']}", headers=op_headers)

        # 3. Refresh token rotation: el token viejo queda revocado
        ref_res = client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": op_tokens["refresh_token"]},
        )
        assert ref_res.status_code == 200
        rotated = ref_res.json()
        assert client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": op_tokens["refresh_token"]},
        ).status_code == 401

        # 4. Logout revoca el refresh token actual
        assert (
            client.post(
                "/api/v1/auth/logout",
                headers={"Authorization": f"Bearer {rotated['access_token']}"},
                json={"refresh_token": rotated["refresh_token"]},
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": rotated["refresh_token"]},
            ).status_code
            == 401
        )

        # 5. Deshabilitar usuario bloquea acceso inmediato y login
        patch_u = client.patch(
            f"/api/v1/users/{test_username}",
            headers=admin_headers,
            json={"active": False},
        )
        assert patch_u.status_code == 200
        assert patch_u.json()["active"] is False
        assert client.get("/api/v1/auth/me", headers=op_headers).status_code == 401
        assert (
            client.post(
                "/api/v1/auth/login",
                json={"username": test_username, "password": "opPassword1"},
            ).status_code
            == 401
        )

        # 6. Eliminar usuario
        assert client.delete(f"/api/v1/users/{test_username}", headers=admin_headers).status_code == 200
    finally:
        user_store.delete_user(test_username)
        app.dependency_overrides.clear()
        policy_store.clear()
