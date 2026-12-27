"""Pruebas unitarias de creación, validación, verificación y reversión de políticas."""

from fastapi.testclient import TestClient

from app.auth import get_current_user, require_policy_writer
from app.main import app, get_ryu_client
from app.policies import policy_store


def _fake_admin():
    return {"username": "admin", "role": "administrador"}


class StatefulFakeRyuClient:
    """Simula un switch OpenFlow con tabla de flujos en memoria."""

    base_url = "http://fake-controller:8080"

    def __init__(self, drop_adds: bool = False) -> None:
        self.flows = []
        self.drop_adds = drop_adds

    async def get_switches(self):
        return [1]

    async def get_flows(self, dpid: int):
        return list(self.flows) if dpid == 1 else []

    async def add_flow_entry(self, payload: dict):
        if not self.drop_adds:
            self.flows.append(payload)

    async def delete_flow_entries(self, payload: dict):
        cookie = payload.get("cookie")
        self.flows = [f for f in self.flows if f.get("cookie") != cookie]


def test_policy_validation_rejects_invalid_ip_and_same_endpoints():
    policy_store.clear()
    fake = StatefulFakeRyuClient()
    app.dependency_overrides[get_ryu_client] = lambda: fake
    app.dependency_overrides[require_policy_writer] = _fake_admin
    try:
        client = TestClient(app)

        bad_ip = client.post(
            "/api/v1/policies",
            json={
                "name": "bad-ip",
                "dpid": 1,
                "src_ip": "999.0.0.1",
                "dst_ip": "10.0.0.2",
                "action": "deny",
                "priority": 100,
                "protocol": "icmp",
            },
        )
        assert bad_ip.status_code == 422

        same_ip = client.post(
            "/api/v1/policies",
            json={
                "name": "same-ip",
                "dpid": 1,
                "src_ip": "10.0.0.1",
                "dst_ip": "10.0.0.1",
                "action": "deny",
                "priority": 100,
                "protocol": "icmp",
            },
        )
        assert same_ip.status_code == 422
    finally:
        app.dependency_overrides.clear()
        policy_store.clear()


def test_policy_create_list_delete_and_verify():
    policy_store.clear()
    fake = StatefulFakeRyuClient()
    app.dependency_overrides[get_ryu_client] = lambda: fake
    app.dependency_overrides[get_current_user] = _fake_admin
    app.dependency_overrides[require_policy_writer] = _fake_admin
    try:
        client = TestClient(app)

        create_res = client.post(
            "/api/v1/policies",
            json={
                "name": "block-h1-h2-icmp",
                "dpid": 1,
                "src_ip": "10.0.0.1",
                "dst_ip": "10.0.0.2",
                "action": "deny",
                "priority": 200,
                "protocol": "icmp",
            },
        )
        assert create_res.status_code == 201
        created = create_res.json()
        assert created["verified"] is True
        assert created["status"] == "active"

        list_res = client.get("/api/v1/policies")
        assert list_res.status_code == 200
        assert list_res.json()["total"] == 1
        assert list_res.json()["policies"][0]["status"] == "active"

        del_res = client.delete(f"/api/v1/policies/{created['id']}")
        assert del_res.status_code == 200
        assert del_res.json()["verified"] is True

        assert client.get("/api/v1/policies").json()["total"] == 0
    finally:
        app.dependency_overrides.clear()
        policy_store.clear()


def test_policy_unverified_in_switch_returns_502():
    policy_store.clear()
    fake = StatefulFakeRyuClient(drop_adds=True)
    app.dependency_overrides[get_ryu_client] = lambda: fake
    app.dependency_overrides[require_policy_writer] = _fake_admin
    try:
        client = TestClient(app)
        res = client.post(
            "/api/v1/policies",
            json={
                "name": "unverified-rule",
                "dpid": 1,
                "src_ip": "10.0.0.1",
                "dst_ip": "10.0.0.2",
                "action": "deny",
                "priority": 150,
                "protocol": "icmp",
            },
        )
        assert res.status_code == 502
        assert policy_store.list_all() == []
    finally:
        app.dependency_overrides.clear()
        policy_store.clear()


def test_policy_reset_clears_all():
    policy_store.clear()
    fake = StatefulFakeRyuClient()
    app.dependency_overrides[get_ryu_client] = lambda: fake
    app.dependency_overrides[require_policy_writer] = _fake_admin
    try:
        client = TestClient(app)
        client.post(
            "/api/v1/policies",
            json={
                "name": "p1",
                "dpid": 1,
                "src_ip": "10.0.0.1",
                "dst_ip": "10.0.0.2",
                "action": "deny",
                "priority": 100,
                "protocol": "icmp",
            },
        )
        reset_res = client.post("/api/v1/policies/reset")
        assert reset_res.status_code == 200
        assert reset_res.json()["removed_count"] == 1
        assert reset_res.json()["verified"] is True
        assert fake.flows == []
    finally:
        app.dependency_overrides.clear()
        policy_store.clear()
