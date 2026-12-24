"""Punto de entrada de la API REST de NETCONTROL (FastAPI)."""

from datetime import datetime, timezone
from typing import Dict, List

from fastapi import Depends, FastAPI, Query, Request
from fastapi.responses import JSONResponse

from app.config import settings
from app.events import event_store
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
