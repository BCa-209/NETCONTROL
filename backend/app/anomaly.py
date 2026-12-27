"""Detector estadístico de anomalías de tráfico en ventanas deslizantes."""

import math
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from threading import Lock
from typing import Any, Deque, Dict, List, Optional

from app.events import event_store


@dataclass
class TrafficSample:
    ts: float
    rx_bytes: float
    rx_packets: float
    rx_dropped: float
    packet_in_total: float


class AnomalyDetector:
    """Analiza tasas de tráfico y Packet-In con media móvil y z-score."""

    def __init__(
        self,
        window_size: int = 20,
        z_threshold: float = 2.5,
        pkt_rate_threshold: float = 500.0,
        packet_in_rate_threshold: float = 20.0,
    ) -> None:
        self.window_size = window_size
        self.z_threshold = z_threshold
        self.pkt_rate_threshold = pkt_rate_threshold
        self.packet_in_rate_threshold = packet_in_rate_threshold

        self._lock = Lock()
        self._last_sample: Dict[int, TrafficSample] = {}
        self._pkt_rate_window: Dict[int, Deque[float]] = {}
        self._anomalies: Dict[int, Dict[str, Any]] = {}
        self._counter = 0

    def reset(self) -> None:
        with self._lock:
            self._last_sample.clear()
            self._pkt_rate_window.clear()
            self._anomalies.clear()
            self._counter = 0

    def ingest(
        self,
        dpid: int,
        rx_bytes: float,
        rx_packets: float,
        rx_dropped: float,
        packet_in_total: float,
        ts: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        now = ts if ts is not None else time.monotonic()
        detected: List[Dict[str, Any]] = []

        with self._lock:
            prev = self._last_sample.get(dpid)
            self._last_sample[dpid] = TrafficSample(
                ts=now,
                rx_bytes=rx_bytes,
                rx_packets=rx_packets,
                rx_dropped=rx_dropped,
                packet_in_total=packet_in_total,
            )
            if prev is None:
                return []

            dt = max(now - prev.ts, 0.001)
            pkt_rate = max(0.0, (rx_packets - prev.rx_packets) / dt)
            byte_rate = max(0.0, (rx_bytes - prev.rx_bytes) / dt)
            pkt_in_rate = max(0.0, (packet_in_total - prev.packet_in_total) / dt)
            drops_delta = max(0.0, rx_dropped - prev.rx_dropped)

            win = self._pkt_rate_window.setdefault(dpid, deque(maxlen=self.window_size))
            mean = sum(win) / len(win) if win else 0.0
            std = (
                math.sqrt(sum((x - mean) ** 2 for x in win) / len(win))
                if len(win) >= 2
                else 0.0
            )
            z_score = ((pkt_rate - mean) / std) if std > 1e-6 else 0.0

            reason = None
            severity = "warning"
            metric_name = "rx_packets_per_sec"
            observed = round(pkt_rate, 2)

            if len(win) >= 4 and z_score >= self.z_threshold and pkt_rate >= 50.0:
                reason = (
                    f"Ráfaga estadística detectada en dpid={dpid}: "
                    f"{pkt_rate:.1f} pkt/s (media={mean:.1f}, z={z_score:.2f})"
                )
                severity = "critical" if z_score >= 4.0 else "warning"
            elif pkt_rate >= self.pkt_rate_threshold:
                reason = (
                    f"Tasa de paquetes elevada en dpid={dpid}: "
                    f"{pkt_rate:.1f} pkt/s ({byte_rate/1024:.1f} KB/s)"
                )
                severity = "critical"
            elif pkt_in_rate >= self.packet_in_rate_threshold:
                metric_name = "packet_in_per_sec"
                observed = round(pkt_in_rate, 2)
                reason = f"Ráfaga de Packet-In en dpid={dpid}: {pkt_in_rate:.1f} eventos/s"
                severity = "critical"
            elif drops_delta > 0:
                metric_name = "rx_dropped_delta"
                observed = round(drops_delta, 2)
                reason = f"Incremento de descartes en dpid={dpid}: +{int(drops_delta)} paquetes"
                severity = "warning"

            win.append(pkt_rate)

            if reason:
                self._counter += 1
                aid = self._counter
                item = {
                    "id": aid,
                    "dpid": dpid,
                    "metric": metric_name,
                    "severity": severity,
                    "observed_value": observed,
                    "baseline_mean": round(mean, 2),
                    "z_score": round(z_score, 2),
                    "reason": reason,
                    "status": "pending_approval",
                    "approved_policy_id": None,
                    "suggested_policy": {
                        "name": f"mitigar-anomalia-{aid}",
                        "dpid": dpid,
                        "src_ip": "10.0.0.1",
                        "dst_ip": "10.0.0.2",
                        "action": "deny",
                        "priority": 300,
                        "protocol": "any",
                    },
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                self._anomalies[aid] = item
                detected.append(item)

        for item in detected:
            event_store.add(
                level="ERROR" if item["severity"] == "critical" else "WARNING",
                source="anomaly_detector",
                message=f"[ANOMALÍA #{item['id']}] {item['reason']}",
                resource=f"switch:{item['dpid']}",
            )
        return detected

    def list_anomalies(self) -> List[Dict[str, Any]]:
        with self._lock:
            return list(reversed(list(self._anomalies.values())))

    def get_anomaly(self, anomaly_id: int) -> Optional[Dict[str, Any]]:
        with self._lock:
            item = self._anomalies.get(anomaly_id)
            return dict(item) if item else None

    def mark_approved(self, anomaly_id: int, policy_id: int) -> Optional[Dict[str, Any]]:
        with self._lock:
            item = self._anomalies.get(anomaly_id)
            if item is None:
                return None
            item["status"] = "approved"
            item["approved_policy_id"] = policy_id
            return dict(item)

    def dismiss(self, anomaly_id: int) -> Optional[Dict[str, Any]]:
        with self._lock:
            item = self._anomalies.get(anomaly_id)
            if item is None:
                return None
            item["status"] = "dismissed"
            return dict(item)

    def window_stats(self) -> Dict[str, int]:
        with self._lock:
            return {str(k): len(v) for k, v in self._pkt_rate_window.items()}


anomaly_detector = AnomalyDetector()
