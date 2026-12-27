"""Pruebas unitarias para el detector de anomalías y mitigación asistida."""

from fastapi.testclient import TestClient

from app.anomaly import AnomalyDetector, anomaly_detector
from app.auth import get_current_user, require_policy_writer
from app.main import app, get_ryu_client
from app.policies import policy_store
from tests.test_policies import StatefulFakeRyuClient


def _fake_admin():
    return {"username": "admin", "role": "administrador"}


def test_anomaly_detector_flags_statistical_burst_and_allows_approval():
    detector = AnomalyDetector(window_size=10, z_threshold=2.5, pkt_rate_threshold=500.0)
    # Línea base estable: ~10 pkt/s (10, 20, 30, 40, 50, 60)
    ts = 100.0
    assert detector.ingest(1, rx_bytes=1000, rx_packets=10, rx_dropped=0, packet_in_total=1, ts=ts) == []
    for step in range(1, 6):
        res = detector.ingest(
            1,
            rx_bytes=1000 + step * 1000,
            rx_packets=10 + step * 10,
            rx_dropped=0,
            packet_in_total=1,
            ts=ts + step,
        )
        assert res == []

    # Ráfaga anómala: +800 paquetes en 1 segundo
    burst = detector.ingest(
        1,
        rx_bytes=100000,
        rx_packets=860,
        rx_dropped=0,
        packet_in_total=2,
        ts=ts + 6,
    )
    assert len(burst) == 1
    assert burst[0]["status"] == "pending_approval"
    assert burst[0]["suggested_policy"]["action"] == "deny"


def test_anomaly_approval_installs_verified_policy():
    anomaly_detector.reset()
    policy_store.clear()
    fake = StatefulFakeRyuClient()
    app.dependency_overrides[get_ryu_client] = lambda: fake
    app.dependency_overrides[get_current_user] = _fake_admin
    app.dependency_overrides[require_policy_writer] = _fake_admin
    try:
        # Inyectar una anomalía en el detector global
        anomaly_detector.ingest(1, rx_bytes=1000, rx_packets=10, rx_dropped=0, packet_in_total=1, ts=10.0)
        detected = anomaly_detector.ingest(
            1, rx_bytes=100000, rx_packets=1200, rx_dropped=0, packet_in_total=5, ts=11.0
        )
        assert len(detected) == 1
        aid = detected[0]["id"]

        client = TestClient(app)
        list_res = client.get("/api/v1/anomalies")
        assert list_res.status_code == 200
        assert list_res.json()["total"] == 1

        # Aprobar mitigación instala la regla en el switch
        approve_res = client.post(f"/api/v1/anomalies/{aid}/approve")
        assert approve_res.status_code == 200
        assert approve_res.json()["anomaly"]["status"] == "approved"
        assert approve_res.json()["policy"]["verified"] is True
        assert len(fake.flows) == 1
    finally:
        app.dependency_overrides.clear()
        anomaly_detector.reset()
        policy_store.clear()
