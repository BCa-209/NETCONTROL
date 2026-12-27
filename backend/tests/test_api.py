"""Pruebas unitarias para los endpoints de NETCONTROL API."""

from fastapi.testclient import TestClient

from app.auth import get_current_user
from app.main import app, get_ryu_client
from app.ryu_client import ControllerResponseError, ControllerUnavailableError


def _fake_admin():
    return {"username": "admin", "role": "administrador"}


class FakeRyuClient:
    """Mock del cliente Ryu para pruebas unitarias aisladas."""

    base_url = "http://fake-controller:8080"

    async def get_switches(self):
        return [1]

    async def get_flows(self, dpid: int):
        return [{"priority": 1, "cookie": 0, "packet_count": 10, "byte_count": 900, "match": {"in_port": 1}, "actions": ["OUTPUT:2"]}]

    async def get_controller_stats(self):
        return {"packet_in_total": 5, "packet_in_by_dpid": {"1": 5}}

    async def get_ports(self, dpid: int):
        return [{"port_no": 1, "rx_bytes": 1200, "tx_bytes": 800, "rx_packets": 12, "tx_packets": 8, "rx_dropped": 0, "tx_dropped": 0, "rx_errors": 0, "tx_errors": 0}]

    async def get_topology_switches(self):
        return [{"dpid": "0000000000000001", "ports": [{"port_no": "00000001", "name": "s1-eth1"}]}]

    async def get_topology_links(self):
        return []

    async def get_topology_hosts(self):
        return [{"mac": "00:00:00:00:00:01", "ipv4": ["10.0.0.1"], "port": {"dpid": "0000000000000001", "port_no": "00000001"}}]


class UnavailableRyuClient:
    """Simula indisponibilidad total del controlador SDN."""

    base_url = "http://unreachable:8080"

    async def get_switches(self):
        raise ControllerUnavailableError("Controlador inaccesible")

    async def get_topology_switches(self):
        raise ControllerUnavailableError("Controlador inaccesible")


class BadResponseRyuClient:
    """Simula respuesta HTTP inválida del controlador SDN."""

    base_url = "http://bad-controller:8080"

    async def get_switches(self):
        raise ControllerResponseError("HTTP 500 desde Ryu")


def test_health():
    client = TestClient(app)
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["app_name"] == "NETCONTROL"


def test_controller_status_connected():
    app.dependency_overrides[get_ryu_client] = lambda: FakeRyuClient()
    app.dependency_overrides[get_current_user] = _fake_admin
    try:
        client = TestClient(app)
        res = client.get("/api/v1/controller/status")
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "connected"
        assert body["switches_count"] == 1
        assert body["switch_ids"] == [1]
    finally:
        app.dependency_overrides.clear()


def test_controller_status_unavailable_returns_503_and_logs_event():
    app.dependency_overrides[get_ryu_client] = lambda: UnavailableRyuClient()
    app.dependency_overrides[get_current_user] = _fake_admin
    try:
        client = TestClient(app)
        res = client.get("/api/v1/controller/status")
        assert res.status_code == 503
        body = res.json()
        assert body["code"] == "CONTROLLER_UNAVAILABLE"

        events_res = client.get("/api/v1/events")
        assert events_res.status_code == 200
        events_body = events_res.json()
        assert events_body["total"] >= 1
        assert events_body["events"][0]["level"] == "ERROR"
    finally:
        app.dependency_overrides.clear()


def test_controller_bad_response_returns_502():
    app.dependency_overrides[get_ryu_client] = lambda: BadResponseRyuClient()
    app.dependency_overrides[get_current_user] = _fake_admin
    try:
        client = TestClient(app)
        res = client.get("/api/v1/controller/status")
        assert res.status_code == 502
        assert res.json()["code"] == "CONTROLLER_BAD_RESPONSE"
    finally:
        app.dependency_overrides.clear()


def test_topology_and_nodes_and_flows():
    app.dependency_overrides[get_ryu_client] = lambda: FakeRyuClient()
    app.dependency_overrides[get_current_user] = _fake_admin
    try:
        client = TestClient(app)

        topo = client.get("/api/v1/topology")
        assert topo.status_code == 200
        assert len(topo.json()["switches"]) == 1
        assert len(topo.json()["hosts"]) == 1

        nodes = client.get("/api/v1/nodes")
        assert nodes.status_code == 200
        assert nodes.json()["total_switches"] == 1
        assert nodes.json()["total_hosts"] == 1

        flows = client.get("/api/v1/flows")
        assert flows.status_code == 200
        assert flows.json()["total_flows"] == 1
        assert "1" in flows.json()["flows_by_switch"]

        metrics = client.get("/metrics")
        assert metrics.status_code == 200
        assert "netcontrol_controller_up 1.0" in metrics.text
        assert 'netcontrol_port_rx_bytes{dpid="1",port="1"} 1200.0' in metrics.text
        assert 'netcontrol_controller_packet_in_total{dpid="1"} 5.0' in metrics.text
        assert "netcontrol_api_requests_total" in metrics.text

        summary = client.get("/api/v1/metrics/summary")
        assert summary.status_code == 200
        assert summary.json()["controller_up"] is True
        assert len(summary.json()["ports"]) == 1
        assert summary.json()["packet_in_by_dpid"]["1"] == 5

        wh = client.post(
            "/api/v1/alerts/webhook",
            json={
                "alerts": [
                    {
                        "status": "firing",
                        "labels": {"alertname": "NetcontrolControllerDown", "severity": "critical"},
                        "annotations": {"summary": "Controlador caído"},
                    }
                ]
            },
        )
        assert wh.status_code == 200
        assert wh.json()["processed"] == 1
        alerts_res = client.get("/api/v1/alerts")
        assert alerts_res.status_code == 200
        assert alerts_res.json()["total"] == 1
    finally:
        app.dependency_overrides.clear()
