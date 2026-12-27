"""Gestión y traducción de políticas de red a reglas OpenFlow 1.3 en Ryu."""

from datetime import datetime, timezone
from threading import Lock
from typing import Any, Dict, List, Optional

from app.schemas import PolicyCreate, PolicyRecord

COOKIE_BASE = 0x4E430000  # Prefijo 'NC' para identificar reglas gestionadas por NETCONTROL
FULL_COOKIE_MASK = 0xFFFFFFFFFFFFFFFF

PROTOCOL_NUMBERS = {
    "icmp": 1,
    "tcp": 6,
    "udp": 17,
}


def build_ryu_flow_payload(
    policy: PolicyCreate, cookie: int, dpid: Optional[int] = None
) -> Dict[str, Any]:
    """Traduce una política lógica a una regla compatible con ofctl_rest."""
    match: Dict[str, Any] = {
        "dl_type": 2048,
        "nw_src": policy.src_ip,
        "nw_dst": policy.dst_ip,
    }
    if policy.protocol in PROTOCOL_NUMBERS:
        match["nw_proto"] = PROTOCOL_NUMBERS[policy.protocol]

    actions = [] if policy.action == "deny" else [{"type": "OUTPUT", "port": "NORMAL"}]

    return {
        "dpid": dpid if dpid is not None else policy.dpid,
        "cookie": cookie,
        "table_id": 0,
        "priority": policy.priority,
        "match": match,
        "actions": actions,
    }


def build_ryu_delete_payload(dpid: int, cookie: int) -> Dict[str, Any]:
    """Construye la solicitud de eliminación por cookie en ofctl_rest."""
    return {
        "dpid": dpid,
        "table_id": 0,
        "cookie": cookie,
        "cookie_mask": FULL_COOKIE_MASK,
    }


class PolicyStore:
    """Registro en memoria de políticas lógicas con correlación en el plano de datos."""

    def __init__(self) -> None:
        self._policies: Dict[int, PolicyRecord] = {}
        self._counter = 0
        self._lock = Lock()

    def allocate_ids(self) -> tuple[int, int]:
        with self._lock:
            self._counter += 1
            return self._counter, COOKIE_BASE + self._counter

    def save(self, record: PolicyRecord) -> PolicyRecord:
        with self._lock:
            self._policies[record.id] = record
            return record

    def get(self, policy_id: int) -> Optional[PolicyRecord]:
        with self._lock:
            return self._policies.get(policy_id)

    def remove(self, policy_id: int) -> Optional[PolicyRecord]:
        with self._lock:
            return self._policies.pop(policy_id, None)

    def list_all(self) -> List[PolicyRecord]:
        with self._lock:
            return list(self._policies.values())

    def clear(self) -> List[PolicyRecord]:
        with self._lock:
            items = list(self._policies.values())
            self._policies.clear()
            return items

    @staticmethod
    def make_record(
        policy_id: int,
        cookie: int,
        payload: PolicyCreate,
        verified: bool,
        status: str,
        dpids: Optional[List[int]] = None,
    ) -> PolicyRecord:
        target_dpids = dpids or [payload.dpid]
        return PolicyRecord(
            id=policy_id,
            cookie=cookie,
            name=payload.name,
            dpid=target_dpids[0],
            dpids=target_dpids,
            src_ip=payload.src_ip,
            dst_ip=payload.dst_ip,
            action=payload.action,
            priority=payload.priority,
            protocol=payload.protocol,
            verified=verified,
            status=status,
            created_at=datetime.now(timezone.utc),
        )


policy_store = PolicyStore()
