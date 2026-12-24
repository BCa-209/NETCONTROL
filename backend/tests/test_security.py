"""Pruebas de autenticación JWT, autorización por roles (RBAC) y auditoría."""

from fastapi.testclient import TestClient

from app.config import settings
from app.main import app, get_ryu_client
from app.policies import policy_store
from tests.test_policies import StatefulFakeRyuClient


def _login(client: TestClient, username: str, password: str) -> str:
    res = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
    )
    assert res.status_code == 200
    return res.json()["access_token"]


def test_unauthenticated_requests_are_rejected_with_401():
    client = TestClient(app)
    assert client.get("/api/v1/controller/status").status_code == 401
    assert client.get("/api/v1/topology").status_code == 401
    assert client.get("/api/v1/policies").status_code == 401
    assert client.get("/api/v1/audit").status_code == 401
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
