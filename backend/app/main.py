"""Punto de entrada de la API REST de NETCONTROL (FastAPI)."""

from datetime import datetime, timezone
from typing import Dict, List

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse, PlainTextResponse

from app.config import settings
from app.events import event_store
from app.metrics import metrics_collector
from app.policies import (
    build_ryu_delete_payload,
    build_ryu_flow_payload,
    policy_store,
)
from app.ryu_client import (
    ControllerResponseError,
    ControllerUnavailableError,
    RyuClient,
)
from app.schemas import (
    ControllerStatusResponse,
    ErrorResponse,
    EventsResponse,
    FlowsResponse,
    HealthResponse,
    HostNode,
    NodesResponse,
    PoliciesResponse,
    PolicyCreate,
    PolicyRecord,
    PolicyResetResponse,
    SwitchNode,
    TopologyLink,
    TopologyResponse,
)

app = FastAPI(
    title="NETCONTROL API",
    description="API REST para administración, monitorización y automatización de redes SDN.",
    version="0.4.0",
)


def get_ryu_client() -> RyuClient:
    """Proveedor de dependencia para el cliente del controlador Ryu."""
    return RyuClient(
        base_url=settings.controller_rest_url,
        timeout=settings.controller_timeout_seconds,
    )


def _error_payload(detail: str, code: str) -> dict:
    return ErrorResponse(
        detail=detail,
        code=code,
        timestamp=datetime.now(timezone.utc),
    ).model_dump(mode="json")


@app.exception_handler(ControllerUnavailableError)
async def controller_unavailable_handler(
    request: Request, exc: ControllerUnavailableError
) -> JSONResponse:
    event_store.add(
        level="ERROR",
        source="controller",
        message=str(exc),
        resource=request.url.path,
    )
    return JSONResponse(
        status_code=503,
        content=_error_payload(str(exc), "CONTROLLER_UNAVAILABLE"),
    )


@app.exception_handler(ControllerResponseError)
async def controller_response_handler(
    request: Request, exc: ControllerResponseError
) -> JSONResponse:
    event_store.add(
        level="ERROR",
        source="controller",
        message=str(exc),
        resource=request.url.path,
    )
    return JSONResponse(
        status_code=502,
        content=_error_payload(str(exc), "CONTROLLER_BAD_RESPONSE"),
    )


@app.get("/api/v1/health", response_model=HealthResponse, tags=["Sistema"])
async def health_check() -> HealthResponse:
    """Verifica que el backend FastAPI está operativo."""
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        environment=settings.app_env,
        timestamp=datetime.now(timezone.utc),
    )


@app.get(
    "/api/v1/controller/status",
    response_model=ControllerStatusResponse,
    tags=["Controlador SDN"],
)
async def controller_status(
    ryu: RyuClient = Depends(get_ryu_client),
) -> ControllerStatusResponse:
    """Consulta la disponibilidad del controlador SDN y los switches conectados."""
    switches = await ryu.get_switches()
    return ControllerStatusResponse(
        status="connected",
        controller_url=ryu.base_url,
        switches_count=len(switches),
        switch_ids=switches,
        timestamp=datetime.now(timezone.utc),
    )


@app.get("/api/v1/topology", response_model=TopologyResponse, tags=["Topología"])
async def get_topology(
    ryu: RyuClient = Depends(get_ryu_client),
) -> TopologyResponse:
    """Obtiene la topología real (switches, hosts y enlaces) desde Ryu."""
    raw_switches = await ryu.get_topology_switches()
    raw_links = await ryu.get_topology_links()
    raw_hosts = await ryu.get_topology_hosts()

    switches = [
        SwitchNode(dpid=sw.get("dpid", ""), ports=sw.get("ports", []))
        for sw in raw_switches
    ]
    hosts = [
        HostNode(
            mac=h.get("mac", ""),
            ipv4=h.get("ipv4", []),
            port=h.get("port", {}),
        )
        for h in raw_hosts
    ]
    links = [
        TopologyLink(src=lk.get("src", {}), dst=lk.get("dst", {}))
        for lk in raw_links
    ]

    return TopologyResponse(
        switches=switches,
        hosts=hosts,
        links=links,
        timestamp=datetime.now(timezone.utc),
    )


@app.get("/api/v1/nodes", response_model=NodesResponse, tags=["Topología"])
async def get_nodes(
    ryu: RyuClient = Depends(get_ryu_client),
) -> NodesResponse:
    """Lista los dispositivos conocidos (switches y hosts) en el plano de datos."""
    raw_switches = await ryu.get_topology_switches()
    raw_hosts = await ryu.get_topology_hosts()

    switches = [
        SwitchNode(dpid=sw.get("dpid", ""), ports=sw.get("ports", []))
        for sw in raw_switches
    ]
    hosts = [
        HostNode(
            mac=h.get("mac", ""),
            ipv4=h.get("ipv4", []),
            port=h.get("port", {}),
        )
        for h in raw_hosts
    ]

    return NodesResponse(
        switches=switches,
        hosts=hosts,
        total_switches=len(switches),
        total_hosts=len(hosts),
        timestamp=datetime.now(timezone.utc),
    )


@app.get("/api/v1/flows", response_model=FlowsResponse, tags=["OpenFlow"])
async def get_flows(
    ryu: RyuClient = Depends(get_ryu_client),
) -> FlowsResponse:
    """Consulta las reglas OpenFlow instaladas en cada switch conectado."""
    switch_ids = await ryu.get_switches()
    flows_by_switch: Dict[str, List[dict]] = {}
    total = 0

    for dpid in switch_ids:
        flows = await ryu.get_flows(dpid)
        flows_by_switch[str(dpid)] = flows
        total += len(flows)

    return FlowsResponse(
        flows_by_switch=flows_by_switch,
        total_flows=total,
        timestamp=datetime.now(timezone.utc),
    )


@app.get("/api/v1/events", response_model=EventsResponse, tags=["Eventos"])
async def get_events(
    limit: int = Query(default=50, ge=1, le=200),
) -> EventsResponse:
    """Devuelve los eventos operativos registrados por el backend."""
    items = event_store.list_events(limit=limit)
    return EventsResponse(events=items, total=len(items))


@app.post(
    "/api/v1/policies",
    response_model=PolicyRecord,
    status_code=201,
    tags=["Políticas"],
)
async def create_policy(
    payload: PolicyCreate,
    ryu: RyuClient = Depends(get_ryu_client),
) -> PolicyRecord:
    """Crea, instala en OpenFlow y verifica en el switch una política de comunicación."""
    switches = await ryu.get_switches()
    if payload.dpid not in switches:
        event_store.add(
            level="ERROR",
            source="policies",
            message=f"Switch dpid={payload.dpid} no conectado al intentar crear '{payload.name}'",
            resource=f"switch:{payload.dpid}",
        )
        raise HTTPException(
            status_code=404,
            detail=f"El switch dpid={payload.dpid} no está conectado al controlador",
        )

    policy_id, cookie = policy_store.allocate_ids()
    flow_payload = build_ryu_flow_payload(payload, cookie)
    await ryu.add_flow_entry(flow_payload)

    flows = await ryu.get_flows(payload.dpid)
    verified = any(flow.get("cookie") == cookie for flow in flows)
    if not verified:
        event_store.add(
            level="ERROR",
            source="policies",
            message=f"Política '{payload.name}' enviada pero no verificada en dpid={payload.dpid}",
            resource=f"policy:{policy_id}",
        )
        raise HTTPException(
            status_code=502,
            detail="La regla fue enviada al controlador pero no pudo verificarse en el switch",
        )

    record = policy_store.make_record(
        policy_id=policy_id,
        cookie=cookie,
        payload=payload,
        verified=True,
        status="active",
    )
    policy_store.save(record)
    event_store.add(
        level="INFO",
        source="policies",
        message=(
            f"Política '{record.name}' ({record.action} {record.src_ip}->{record.dst_ip} "
            f"proto={record.protocol} prio={record.priority}) verificada en dpid={record.dpid}"
        ),
        resource=f"policy:{record.id}",
    )
    return record


@app.get("/api/v1/policies", response_model=PoliciesResponse, tags=["Políticas"])
async def list_policies(
    ryu: RyuClient = Depends(get_ryu_client),
) -> PoliciesResponse:
    """Lista las políticas registradas y correlaciona su presencia en el plano de datos."""
    stored = policy_store.list_all()
    if not stored:
        return PoliciesResponse(policies=[], total=0)

    flows_cache: Dict[int, set] = {}
    updated: List[PolicyRecord] = []
    for record in stored:
        if record.dpid not in flows_cache:
            flows = await ryu.get_flows(record.dpid)
            flows_cache[record.dpid] = {f.get("cookie") for f in flows}
        is_present = record.cookie in flows_cache[record.dpid]
        updated.append(
            record.model_copy(
                update={
                    "verified": is_present,
                    "status": "active" if is_present else "missing_in_switch",
                }
            )
        )

    return PoliciesResponse(policies=updated, total=len(updated))


@app.delete("/api/v1/policies/{policy_id}", tags=["Políticas"])
async def delete_policy(
    policy_id: int,
    ryu: RyuClient = Depends(get_ryu_client),
) -> dict:
    """Elimina una política del switch y verifica su retirada del plano de datos."""
    record = policy_store.get(policy_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Política {policy_id} no encontrada")

    await ryu.delete_flow_entries(build_ryu_delete_payload(record.dpid, record.cookie))

    flows = await ryu.get_flows(record.dpid)
    still_present = any(flow.get("cookie") == record.cookie for flow in flows)
    if still_present:
        event_store.add(
            level="ERROR",
            source="policies",
            message=f"No se pudo verificar la eliminación de la política '{record.name}'",
            resource=f"policy:{policy_id}",
        )
        raise HTTPException(
            status_code=502,
            detail="La regla sigue presente en el switch tras solicitar su eliminación",
        )

    policy_store.remove(policy_id)
    event_store.add(
        level="INFO",
        source="policies",
        message=f"Política '{record.name}' eliminada y verificada en dpid={record.dpid}",
        resource=f"policy:{policy_id}",
    )
    return {"detail": "Política eliminada y verificada", "id": policy_id, "verified": True}


@app.post(
    "/api/v1/policies/reset",
    response_model=PolicyResetResponse,
    tags=["Políticas"],
)
async def reset_policies(
    ryu: RyuClient = Depends(get_ryu_client),
) -> PolicyResetResponse:
    """Revierte todas las políticas gestionadas por NETCONTROL y verifica el estado limpio."""
    current = policy_store.list_all()
    if not current:
        return PolicyResetResponse(
            removed_count=0,
            verified=True,
            timestamp=datetime.now(timezone.utc),
        )

    for record in current:
        await ryu.delete_flow_entries(build_ryu_delete_payload(record.dpid, record.cookie))

    dpids = {record.dpid for record in current}
    cookies = {record.cookie for record in current}
    all_clean = True
    for dpid in dpids:
        flows = await ryu.get_flows(dpid)
        if any(flow.get("cookie") in cookies for flow in flows):
            all_clean = False

    if not all_clean:
        raise HTTPException(
            status_code=502,
            detail="Algunas reglas permanecieron en el switch tras la reversión",
        )

    removed = len(policy_store.clear())
    event_store.add(
        level="INFO",
        source="policies",
        message=f"Reversión completada: {removed} políticas eliminadas",
        resource="policies:reset",
    )
    return PolicyResetResponse(
        removed_count=removed,
        verified=True,
        timestamp=datetime.now(timezone.utc),
    )


@app.get("/metrics", include_in_schema=False)
async def prometheus_metrics(
    ryu: RyuClient = Depends(get_ryu_client),
) -> PlainTextResponse:
    """Endpoint de métricas en formato Prometheus para scraping."""
    payload, _ = await metrics_collector.collect(ryu)
    return PlainTextResponse(
        content=payload.decode("utf-8"),
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )


@app.get("/api/v1/metrics/summary", tags=["Observabilidad"])
async def metrics_summary(
    ryu: RyuClient = Depends(get_ryu_client),
) -> dict:
    """Resumen JSON de métricas reales recolectadas desde el plano de datos."""
    _, summary = await metrics_collector.collect(ryu)
    return summary
