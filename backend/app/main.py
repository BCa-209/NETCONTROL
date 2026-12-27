"""Punto de entrada de la API REST de NETCONTROL (FastAPI)."""

import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse, PlainTextResponse

from app.audit import audit_store
from app.auth import (
    authenticate_user,
    create_access_token,
    get_current_user,
    require_admin,
)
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
    AuditResponse,
    ControllerStatusResponse,
    ErrorResponse,
    EventsResponse,
    FlowsResponse,
    HealthResponse,
    HostNode,
    LoginRequest,
    NodesResponse,
    PoliciesResponse,
    PolicyCreate,
    PolicyRecord,
    PolicyResetResponse,
    SwitchNode,
    TokenResponse,
    TopologyLink,
    TopologyResponse,
    UserInfo,
)

app = FastAPI(
    title="NETCONTROL API",
    description="API REST para administración, monitorización y automatización de redes SDN.",
    version="0.11.0",
)


@app.middleware("http")
async def track_api_metrics(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    if request.url.path != "/metrics":
        metrics_collector.record_api_request(
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            duration_s=time.perf_counter() - start,
        )
    return response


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


@app.post("/api/v1/auth/login", response_model=TokenResponse, tags=["Autenticación"])
async def login(payload: LoginRequest) -> TokenResponse:
    """Autentica usuario y emite un token JWT con su rol."""
    account = authenticate_user(payload.username, payload.password)
    if account is None:
        audit_store.record(
            username=payload.username,
            role="unknown",
            operation="LOGIN",
            resource="auth",
            result="DENIED",
            detail="Credenciales inválidas",
        )
        raise HTTPException(status_code=401, detail="Credenciales inválidas")

    token = create_access_token(account.username, account.role)
    audit_store.record(
        username=account.username,
        role=account.role,
        operation="LOGIN",
        resource="auth",
        result="SUCCESS",
        detail="Sesión iniciada",
    )
    return TokenResponse(
        access_token=token,
        user=UserInfo(username=account.username, role=account.role),
    )


@app.get("/api/v1/auth/me", response_model=UserInfo, tags=["Autenticación"])
async def get_me(user: Dict[str, str] = Depends(get_current_user)) -> UserInfo:
    """Devuelve el usuario autenticado y su rol."""
    return UserInfo(username=user["username"], role=user["role"])


@app.get(
    "/api/v1/controller/status",
    response_model=ControllerStatusResponse,
    tags=["Controlador SDN"],
)
async def controller_status(
    _user: Dict[str, str] = Depends(get_current_user),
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
    _user: Dict[str, str] = Depends(get_current_user),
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
    _user: Dict[str, str] = Depends(get_current_user),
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
    _user: Dict[str, str] = Depends(get_current_user),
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
    _user: Dict[str, str] = Depends(get_current_user),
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
    user: Dict[str, str] = Depends(require_admin),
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
        audit_store.record(
            username=user["username"],
            role=user["role"],
            operation="CREATE_POLICY",
            resource=f"switch:{payload.dpid}",
            result="FAILED",
            detail=f"Switch dpid={payload.dpid} no conectado",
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
        audit_store.record(
            username=user["username"],
            role=user["role"],
            operation="CREATE_POLICY",
            resource=f"policy:{policy_id}",
            result="FAILED",
            detail="Regla no verificada en el plano de datos",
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
    detail_msg = (
        f"Política '{record.name}' ({record.action} {record.src_ip}->{record.dst_ip} "
        f"proto={record.protocol} prio={record.priority}) verificada en dpid={record.dpid}"
    )
    event_store.add(
        level="INFO",
        source="policies",
        message=detail_msg,
        resource=f"policy:{record.id}",
    )
    audit_store.record(
        username=user["username"],
        role=user["role"],
        operation="CREATE_POLICY",
        resource=f"policy:{record.id}",
        result="SUCCESS",
        detail=detail_msg,
    )
    return record


@app.get("/api/v1/policies", response_model=PoliciesResponse, tags=["Políticas"])
async def list_policies(
    _user: Dict[str, str] = Depends(get_current_user),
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
    user: Dict[str, str] = Depends(require_admin),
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
        audit_store.record(
            username=user["username"],
            role=user["role"],
            operation="DELETE_POLICY",
            resource=f"policy:{policy_id}",
            result="FAILED",
            detail="Regla aún presente tras eliminación",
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
    audit_store.record(
        username=user["username"],
        role=user["role"],
        operation="DELETE_POLICY",
        resource=f"policy:{policy_id}",
        result="SUCCESS",
        detail=f"Política '{record.name}' eliminada de dpid={record.dpid}",
    )
    return {"detail": "Política eliminada y verificada", "id": policy_id, "verified": True}


@app.post(
    "/api/v1/policies/reset",
    response_model=PolicyResetResponse,
    tags=["Políticas"],
)
async def reset_policies(
    user: Dict[str, str] = Depends(require_admin),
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
        audit_store.record(
            username=user["username"],
            role=user["role"],
            operation="RESET_POLICIES",
            resource="policies:reset",
            result="FAILED",
            detail="Reglas residuales detectadas",
        )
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
    audit_store.record(
        username=user["username"],
        role=user["role"],
        operation="RESET_POLICIES",
        resource="policies:reset",
        result="SUCCESS",
        detail=f"{removed} políticas eliminadas",
    )
    return PolicyResetResponse(
        removed_count=removed,
        verified=True,
        timestamp=datetime.now(timezone.utc),
    )


@app.get("/api/v1/audit", response_model=AuditResponse, tags=["Auditoría"])
async def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    username: Optional[str] = Query(default=None),
    operation: Optional[str] = Query(default=None),
    _admin: Dict[str, str] = Depends(require_admin),
) -> AuditResponse:
    """Consulta el historial persistente de auditoría administrativa (solo administrador)."""
    logs = audit_store.list_logs(limit=limit, username=username, operation=operation)
    return AuditResponse(logs=logs, total=len(logs))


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
    _user: Dict[str, str] = Depends(get_current_user),
    ryu: RyuClient = Depends(get_ryu_client),
) -> dict:
    """Resumen JSON de métricas reales recolectadas desde el plano de datos."""
    _, summary = await metrics_collector.collect(ryu)
    return summary


@app.post("/api/v1/alerts/webhook", tags=["Observabilidad"])
async def alertmanager_webhook(payload: Dict[str, Any]) -> dict:
    """Recibe notificaciones webhook desde Alertmanager y las registra en eventos."""
    alerts = payload.get("alerts", [])
    if not isinstance(alerts, list):
        raise HTTPException(status_code=400, detail="Formato de alertas inválido")
    count = metrics_collector.record_alert_webhook(alerts)
    return {"status": "received", "processed": count}


@app.get("/api/v1/alerts", tags=["Observabilidad"])
async def list_alerts(
    _user: Dict[str, str] = Depends(get_current_user),
) -> dict:
    """Lista las alertas recientes recibidas desde Alertmanager."""
    alerts = metrics_collector.get_recent_alerts()
    return {"alerts": alerts, "total": len(alerts)}
