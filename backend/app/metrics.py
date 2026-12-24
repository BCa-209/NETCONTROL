"""Recolección de métricas reales desde Ryu en formato Prometheus."""

from datetime import datetime, timezone
from typing import Any, Dict, List

from prometheus_client import CollectorRegistry, Gauge, generate_latest

from app.events import event_store
from app.policies import policy_store
from app.ryu_client import ControllerResponseError, ControllerUnavailableError, RyuClient


class MetricsCollector:
    """Consulta estadísticas reales del plano de datos y genera métricas Prometheus."""

    def __init__(self) -> None:
        self._last_controller_up = True

    async def collect(self, ryu: RyuClient) -> tuple[bytes, Dict[str, Any]]:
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
        g_flows = Gauge(
            "netcontrol_switch_flows_count",
            "Flujos OpenFlow instalados por switch",
            ["dpid"],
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

            for dpid in switches:
                dpid_str = str(dpid)
                flows = await ryu.get_flows(dpid)
                g_flows.labels(dpid=dpid_str).set(len(flows))
                flows_summary[dpid_str] = len(flows)

                ports = await ryu.get_ports(dpid)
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

            summary = {
                "source": ryu.base_url,
                "controller_up": True,
                "switches_connected": len(switches),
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
                "flows_by_switch": {},
                "ports": [],
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

        return generate_latest(registry), summary


metrics_collector = MetricsCollector()
