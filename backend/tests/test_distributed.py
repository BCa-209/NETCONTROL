"""Pruebas unitarias de orquestación distribuida y rollback atómico multi-switch."""

from fastapi.testclient import TestClient

from app.auth import get_current_user, require_policy_writer
from app.main import app, get_ryu_client
from app.policies import policy_store


def _fake_admin():
    return {"username": "admin", "role": "administrador"}


class MultiSwitchFakeRyuClient:
    """Simula 3 switches OpenFlow (dpids 1, 2, 3) con fallo opcional en un switch."""

    base_url = "http://fake-cluster:8080"

    def __init__(self, fail_dpid: int = 0) -> None:
        self.flows = {1: [], 2: [], 3: []}
        self.fail_dpid = fail_dpid

    async def get_switches(self):
        return [1, 2, 3]

    async def get_flows(self, dpid: int):
        return list(self.flows.get(dpid, []))

    async def add_flow_entry(self, payload: dict):
        dpid = payload["dpid"]
        if dpid != self.fail_dpid:
            self.flows[dpid].append(payload)

    async def delete_flow_entries(self, payload: dict):
        dpid = payload["dpid"]
        cookie = payload["cookie"]
        self.flows[dpid] = [f for f in self.flows[dpid] if f.get("cookie") != cookie]


def test_distributed_policy_installs_and_deletes_across_all_switches():
    policy_store.clear()
    fake = MultiSwitchFakeRyuClient()
    app.dependency_overrides[get_ryu_client] = lambda: fake
    app.dependency_overrides[get_current_user] = _fake_admin
    app.dependency_overrides[require_policy_writer] = _fake_admin
    try:
        client = TestClient(app)
        res = client.post(
            "/api/v1/policies",
            json={
                "name": "dist-block-h1-h3",
                "apply_all_switches": True,
                "src_ip": "10.0.0.1",
                "dst_ip": "10.0.0.3",
                "action": "deny",
                "priority": 200,
                "protocol": "icmp",
            },
        )
        assert res.status_code == 201
        created = res.json()
        assert created["dpids"] == [1, 2, 3]
        assert created["verified"] is True
        assert all(len(fake.flows[d]) == 1 for d in (1, 2, 3))

        del_res = client.delete(f"/api/v1/policies/{created['id']}")
        assert del_res.status_code == 200
        assert all(len(fake.flows[d]) == 0 for d in (1, 2, 3))
    finally:
        app.dependency_overrides.clear()
        policy_store.clear()


def test_distributed_policy_rolls_back_atomically_if_one_switch_fails():
    policy_store.clear()
    fake = MultiSwitchFakeRyuClient(fail_dpid=2)
    app.dependency_overrides[get_ryu_client] = lambda: fake
    app.dependency_overrides[require_policy_writer] = _fake_admin
    try:
        client = TestClient(app)
        res = client.post(
            "/api/v1/policies",
            json={
                "name": "dist-rollback",
                "apply_all_switches": True,
                "src_ip": "10.0.0.1",
                "dst_ip": "10.0.0.3",
                "action": "deny",
                "priority": 200,
                "protocol": "icmp",
            },
        )
        assert res.status_code == 502
        # Rollback atómico: ninguno de los 3 switches debe conservar la regla
        assert all(len(fake.flows[d]) == 0 for d in (1, 2, 3))
        assert policy_store.list_all() == []
    finally:
        app.dependency_overrides.clear()
        policy_store.clear()
