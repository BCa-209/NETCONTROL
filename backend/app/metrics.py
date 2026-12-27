"""Recolección de métricas reales desde Ryu y API REST en formato Prometheus."""

from datetime import datetime, timezone
from threading import Lock
from typing import Any, Dict, List, Tuple

from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram, generate_latest

from app.anomaly import anomaly_detector
from app.events import event_store
from app.policies import policy_store
from app.ryu_client import ControllerResponseError, ControllerUnavailableError, RyuClient

API_REGISTRY = CollectorRegistry()
API_REQUESTS_TOTAL = Counter(
    "netcontrol_api_requests_total",
    "Total de solicitudes HTTP procesadas por la API NETCONTROL",
    ["method", "path", "status"],
    registry=API_REGISTRY,
)
API_REQUEST_DURATION = Histogram(
    "netcontrol_api_request_duration_seconds",
    "Latencia de solicitudes HTTP en la API NETCONTROL",
    ["method", "path"],
    registry=API_REGISTRY,
)


class MetricsCollector:
    """Consulta estadísticas reales del plano de datos y genera métricas Prometheus."""

    def __init__(self) -> None:
        self._last_controller_up = True
        self._alerts_lock = Lock()
        self._active_alerts: List[Dict[str, Any]] = []

    def record_api_request(self, method: str, path: str, status: int, duration_s: float) -> None:
        API_REQUESTS_TOTAL.labels(method=method, path=path, status=str(status)).inc()
        API_REQUEST_DURATION.labels(method=method, path=path).observe(duration_s)

    def record_alert_webhook(self, alerts: List[Dict[str, Any]]) -> int:
        with self._alerts_lock:
            self._active_alerts = alerts[:50]
        processed = 0
        for alert in alerts:
            status = alert.get("status", "firing")
            labels = alert.get("labels", {})
            annotations = alert.get("annotations", {})
            name = labels.get("alertname", "UnknownAlert")
            severity = labels.get("severity", "warning")
            summary = annotations.get("summary") or annotations.get("description") or name
            level = "INFO" if status == "resolved" else ("ERROR" if severity == "critical" else "WARNING")
            event_store.add(
                level=level,
                source="alertmanager",
                message=f"[{status.upper()}] {name}: {summary}",
                resource=labels.get("instance", "prometheus"),
            )
            processed += 1
        return processed

    def get_recent_alerts(self) -> List[Dict[str, Any]]:
        with self._alerts_lock:
            return list(self._active_alerts)

    async def collect(self, ryu: RyuClient) -> Tuple[bytes, Dict[str, Any]]:
        registry = CollectorRegistry()

        g_ctrl_up = Gauge(
            "netcontrol_controller_up",
            "Disponibilidad del controlador SDN (1=conectado, 0=desconectado)",
            registry=registry,
        )
        g_switches = Gauge(
            "netcontrol_switches_connected",
            "Número de switches OpenFlow conectados",
            registry=registry,
        )
        g_policies = Gauge(
            "netcontrol_policies_active",
            "Número de políticas registradas en NETCONTROL",
            registry=registry,
        )
        g_packet_in = Gauge(
            "netcontrol_controller_packet_in_total",
            "Total de eventos Packet-In procesados por el controlador Ryu",
            ["dpid"],
            registry=registry,
        )
        g_flows = Gauge(
            "netcontrol_switch_flows_count",
            "Flujos OpenFlow instalados por switch",
            ["dpid"],
            registry=registry,
        )
        g_flow_packets = Gauge(
            "netcontrol_flow_packets",
            "Paquetes contabilizados por regla OpenFlow",
            ["dpid", "priority", "cookie"],
            registry=registry,
        )
        g_flow_bytes = Gauge(
            "netcontrol_flow_bytes",
            "Bytes contabilizados por regla OpenFlow",
            ["dpid", "priority", "cookie"],
            registry=registry,
        )
        g_rx_bytes = Gauge(
            "netcontrol_port_rx_bytes",
            "Bytes recibidos por puerto",
            ["dpid", "port"],
            registry=registry,
        )
        g_tx_bytes = Gauge(
            "netcontrol_port_tx_bytes",
            "Bytes transmitidos por puerto",
            ["dpid", "port"],
            registry=registry,
        )
        g_rx_packets = Gauge(
            "netcontrol_port_rx_packets",
            "Paquetes recibidos por puerto",
            ["dpid", "port"],
            registry=registry,
        )
        g_tx_packets = Gauge(
            "netcontrol_port_tx_packets",
            "Paquetes transmitidos por puerto",
            ["dpid", "port"],
            registry=registry,
        )
        g_rx_dropped = Gauge(
            "netcontrol_port_rx_dropped",
            "Paquetes descartados en recepción por puerto",
            ["dpid", "port"],
            registry=registry,
        )
        g_tx_dropped = Gauge(
            "netcontrol_port_tx_dropped",
            "Paquetes descartados en transmisión por puerto",
            ["dpid", "port"],
            registry=registry,
        )
        g_rx_errors = Gauge(
            "netcontrol_port_rx_errors",
            "Errores de recepción por puerto",
            ["dpid", "port"],
            registry=registry,
        )
        g_tx_errors = Gauge(
            "netcontrol_port_tx_errors",
            "Errores de transmisión por puerto",
            ["dpid", "port"],
            registry=registry,
        )

        g_policies.set(len(policy_store.list_all()))
        ports_summary: List[Dict[str, Any]] = []
        flows_summary: Dict[str, int] = {}
        packet_in_summary: Dict[str, int] = {}

        try:
            switches = await ryu.get_switches()
            if not self._last_controller_up:
                event_store.add(
                    level="INFO",
                    source="metrics",
                    message="Conexión con el controlador SDN restablecida",
                    resource="controller",
                )
            self._last_controller_up = True
            g_ctrl_up.set(1)
            g_switches.set(len(switches))

            ctrl_stats = await ryu.get_controller_stats()
            pkt_by_dpid = ctrl_stats.get("packet_in_by_dpid", {})
            for dpid_key, count in pkt_by_dpid.items():
                g_packet_in.labels(dpid=str(dpid_key)).set(float(count))
                packet_in_summary[str(dpid_key)] = int(count)

            for dpid in switches:
                dpid_str = str(dpid)
                flows = await ryu.get_flows(dpid)
                g_flows.labels(dpid=dpid_str).set(len(flows))
                flows_summary[dpid_str] = len(flows)

                for idx, fl in enumerate(flows[:50]):
                    prio_str = str(fl.get("priority", 0))
                    cookie_str = f"{fl.get('cookie', 0)}#{idx}"
                    g_flow_packets.labels(dpid=dpid_str, priority=prio_str, cookie=cookie_str).set(
                        float(fl.get("packet_count", 0))
                    )
                    g_flow_bytes.labels(dpid=dpid_str, priority=prio_str, cookie=cookie_str).set(
                        float(fl.get("byte_count", 0))
                    )

                ports = await ryu.get_ports(dpid)
                total_rx_b = 0.0
                total_rx_p = 0.0
                total_rx_d = 0.0
                for p in ports:
                    port_label = str(p.get("port_no", "unknown"))
                    rx_b = float(p.get("rx_bytes", 0))
                    tx_b = float(p.get("tx_bytes", 0))
                    rx_p = float(p.get("rx_packets", 0))
                    tx_p = float(p.get("tx_packets", 0))
                    rx_d = float(p.get("rx_dropped", 0))
                    tx_d = float(p.get("tx_dropped", 0))
                    rx_e = float(p.get("rx_errors", 0))
                    tx_e = float(p.get("tx_errors", 0))

                    if port_label != "LOCAL":
                        total_rx_b += rx_b
                        total_rx_p += rx_p
                        total_rx_d += rx_d

                    g_rx_bytes.labels(dpid=dpid_str, port=port_label).set(rx_b)
                    g_tx_bytes.labels(dpid=dpid_str, port=port_label).set(tx_b)
                    g_rx_packets.labels(dpid=dpid_str, port=port_label).set(rx_p)
                    g_tx_packets.labels(dpid=dpid_str, port=port_label).set(tx_p)
                    g_rx_dropped.labels(dpid=dpid_str, port=port_label).set(rx_d)
                    g_tx_dropped.labels(dpid=dpid_str, port=port_label).set(tx_d)
                    g_rx_errors.labels(dpid=dpid_str, port=port_label).set(rx_e)
                    g_tx_errors.labels(dpid=dpid_str, port=port_label).set(tx_e)

                    ports_summary.append(
                        {
                            "dpid": dpid_str,
                            "port": port_label,
                            "rx_bytes": int(rx_b),
                            "tx_bytes": int(tx_b),
                            "rx_packets": int(rx_p),
                            "tx_packets": int(tx_p),
                            "rx_errors": int(rx_e),
                            "tx_errors": int(tx_e),
                        }
                    )

                anomaly_detector.ingest(
                    dpid=dpid,
                    rx_bytes=total_rx_b,
                    rx_packets=total_rx_p,
                    rx_dropped=total_rx_d,
                    packet_in_total=float(packet_in_summary.get(dpid_str, 0)),
                )

            summary = {
                "source": ryu.base_url,
                "controller_up": True,
                "switches_connected": len(switches),
                "packet_in_by_dpid": packet_in_summary,
                "flows_by_switch": flows_summary,
                "ports": ports_summary,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        except (ControllerUnavailableError, ControllerResponseError) as exc:
            if self._last_controller_up:
                event_store.add(
                    level="ERROR",
                    source="metrics",
                    message=f"Pérdida de conexión con el controlador durante recolección: {exc}",
                    resource="controller",
                )
            self._last_controller_up = False
            g_ctrl_up.set(0)
            g_switches.set(0)
            summary = {
                "source": ryu.base_url,
                "controller_up": False,
                "switches_connected": 0,
                "packet_in_by_dpid": {},
                "flows_by_switch": {},
                "ports": [],
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        combined = generate_latest(registry) + generate_latest(API_REGISTRY)
        return combined, summary


metrics_collector = MetricsCollector()
