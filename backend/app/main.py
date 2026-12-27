"""Punto de entrada de la API REST de NETCONTROL (FastAPI)."""

import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse, PlainTextResponse

from app.anomaly import anomaly_detector
from app.audit import audit_store
from app.auth import (
    authenticate_user,
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    get_current_user,
    require_admin,
    require_policy_writer,
)
from app.users import user_store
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
    LogoutRequest,
    NodesResponse,
    PoliciesResponse,
    PolicyCreate,
    PolicyRecord,
    PolicyResetResponse,
    RefreshRequest,
    SwitchNode,
    TokenResponse,
    TopologyLink,
    TopologyResponse,
    UserCreate,
    UserInfo,
    UserRecord,
    UsersResponse,
    UserUpdate,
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
    urls = settings.get_controller_urls()
    return RyuClient(
        base_url=urls[0],
        timeout=settings.controller_timeout_seconds,
        urls=urls,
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
    """Autentica usuario y emite tokens JWT (access y refresh)."""
    account = authenticate_user(payload.username, payload.password)
    if account is None:
        audit_store.record(
            username=payload.username,
            role="unknown",
            operation="LOGIN",
            resource="auth",
            result="DENIED",
            detail="Credenciales inválidas o usuario deshabilitado",
        )
        raise HTTPException(status_code=401, detail="Credenciales inválidas")

    access_token = create_access_token(account.username, account.role)
    refresh_token, _, _ = create_refresh_token(account.username)
    audit_store.record(
        username=account.username,
        role=account.role,
        operation="LOGIN",
        resource="auth",
        result="SUCCESS",
        detail="Sesión iniciada",
    )
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=UserInfo(username=account.username, role=account.role),
    )


@app.post("/api/v1/auth/refresh", response_model=TokenResponse, tags=["Autenticación"])
async def refresh_session(payload: RefreshRequest) -> TokenResponse:
    """Rota el refresh token y emite un nuevo access token JWT."""
    username, jti = decode_refresh_token(payload.refresh_token)
    account = user_store.get_user(username)
    if account is None or not account.active:
        user_store.revoke_refresh_token(jti)
        raise HTTPException(status_code=401, detail="Usuario deshabilitado o inexistente")

    user_store.revoke_refresh_token(jti)
    new_access = create_access_token(account.username, account.role)
    new_refresh, _, _ = create_refresh_token(account.username)
    return TokenResponse(
        access_token=new_access,
        refresh_token=new_refresh,
        user=UserInfo(username=account.username, role=account.role),
    )


@app.post("/api/v1/auth/logout", tags=["Autenticación"])
async def logout(
    payload: LogoutRequest,
    user: Dict[str, str] = Depends(get_current_user),
) -> dict:
    """Revoca el refresh token de la sesión actual."""
    try:
        username, jti = decode_refresh_token(payload.refresh_token)
        if username == user["username"]:
            user_store.revoke_refresh_token(jti)
    except HTTPException:
        pass
    audit_store.record(
        username=user["username"],
        role=user["role"],
        operation="LOGOUT",
        resource="auth",
        result="SUCCESS",
        detail="Sesión cerrada y refresh token revocado",
    )
    return {"detail": "Sesión cerrada correctamente"}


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
    cluster = []
    if hasattr(ryu, "get_cluster_status"):
        cluster = await ryu.get_cluster_status()
    return ControllerStatusResponse(
        status="connected",
        controller_url=ryu.base_url,
        switches_count=len(switches),
        switch_ids=switches,
        controllers=cluster,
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
    user: Dict[str, str] = Depends(require_policy_writer),
    ryu: RyuClient = Depends(get_ryu_client),
) -> PolicyRecord:
    """Crea, instala en OpenFlow (uno o múltiples switches) y verifica en el plano de datos."""
    switches = await ryu.get_switches()
    if payload.apply_all_switches:
        target_dpids = sorted(switches)
    elif payload.dpids:
        target_dpids = sorted(set(payload.dpids))
    else:
        target_dpids = [payload.dpid]

    if not target_dpids or any(d not in switches for d in target_dpids):
        event_store.add(
            level="ERROR",
            source="policies",
            message=f"Switch(es) {target_dpids} no conectados al intentar crear '{payload.name}'",
            resource=f"switches:{target_dpids}",
        )
        audit_store.record(
            username=user["username"],
            role=user["role"],
            operation="CREATE_POLICY",
            resource=f"switches:{target_dpids}",
            result="FAILED",
            detail=f"Switch(es) {target_dpids} no conectados",
        )
        raise HTTPException(
            status_code=404,
            detail=f"Uno o más switches {target_dpids} no están conectados al controlador",
        )

    policy_id, cookie = policy_store.allocate_ids()
    for target_dpid in target_dpids:
        flow_payload = build_ryu_flow_payload(payload, cookie, dpid=target_dpid)
        await ryu.add_flow_entry(flow_payload)

    unverified_dpids = []
    for target_dpid in target_dpids:
        flows = await ryu.get_flows(target_dpid)
        if not any(flow.get("cookie") == cookie for flow in flows):
            unverified_dpids.append(target_dpid)

    if unverified_dpids:
        # Rollback atómico en todos los switches involucrados
        for target_dpid in target_dpids:
            try:
                await ryu.delete_flow_entries(build_ryu_delete_payload(target_dpid, cookie))
            except Exception:
                pass
        event_store.add(
            level="ERROR",
            source="policies",
            message=f"Política '{payload.name}' revertida: no verificada en dpids={unverified_dpids}",
            resource=f"policy:{policy_id}",
        )
        audit_store.record(
            username=user["username"],
            role=user["role"],
            operation="CREATE_POLICY",
            resource=f"policy:{policy_id}",
            result="FAILED",
            detail=f"Rollback ejecutado; no verificada en dpids={unverified_dpids}",
        )
        raise HTTPException(
            status_code=502,
            detail=f"La regla no pudo verificarse en switches {unverified_dpids}; operación revertida",
        )

    record = policy_store.make_record(
        policy_id=policy_id,
        cookie=cookie,
        payload=payload,
        verified=True,
        status="active",
        dpids=target_dpids,
    )
    policy_store.save(record)
    detail_msg = (
        f"Política '{record.name}' ({record.action} {record.src_ip}->{record.dst_ip} "
        f"proto={record.protocol} prio={record.priority}) verificada en dpids={target_dpids}"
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
    """Lista las políticas registradas y correlaciona su presencia en los switches."""
    stored = policy_store.list_all()
    if not stored:
        return PoliciesResponse(policies=[], total=0)

    flows_cache: Dict[int, set] = {}
    updated: List[PolicyRecord] = []
    for record in stored:
        target_dpids = record.dpids or [record.dpid]
        all_present = True
        for dpid in target_dpids:
            if dpid not in flows_cache:
                flows = await ryu.get_flows(dpid)
                flows_cache[dpid] = {f.get("cookie") for f in flows}
            if record.cookie not in flows_cache[dpid]:
                all_present = False
        updated.append(
            record.model_copy(
                update={
                    "verified": all_present,
                    "status": "active" if all_present else "missing_in_switch",
                }
            )
        )

    return PoliciesResponse(policies=updated, total=len(updated))


@app.delete("/api/v1/policies/{policy_id}", tags=["Políticas"])
async def delete_policy(
    policy_id: int,
    user: Dict[str, str] = Depends(require_policy_writer),
    ryu: RyuClient = Depends(get_ryu_client),
) -> dict:
    """Elimina una política de todos sus switches y verifica su retirada."""
    record = policy_store.get(policy_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Política {policy_id} no encontrada")

    target_dpids = record.dpids or [record.dpid]
    for dpid in target_dpids:
        await ryu.delete_flow_entries(build_ryu_delete_payload(dpid, record.cookie))

    residual = []
    for dpid in target_dpids:
        flows = await ryu.get_flows(dpid)
        if any(flow.get("cookie") == record.cookie for flow in flows):
            residual.append(dpid)

    if residual:
        event_store.add(
            level="ERROR",
            source="policies",
            message=f"No se pudo verificar la eliminación de '{record.name}' en dpids={residual}",
            resource=f"policy:{policy_id}",
        )
        audit_store.record(
            username=user["username"],
            role=user["role"],
            operation="DELETE_POLICY",
            resource=f"policy:{policy_id}",
            result="FAILED",
            detail=f"Regla aún presente en dpids={residual}",
        )
        raise HTTPException(
            status_code=502,
            detail=f"La regla sigue presente en switches {residual} tras solicitar su eliminación",
        )

    policy_store.remove(policy_id)
    event_store.add(
        level="INFO",
        source="policies",
        message=f"Política '{record.name}' eliminada y verificada en dpids={target_dpids}",
        resource=f"policy:{policy_id}",
    )
    audit_store.record(
        username=user["username"],
        role=user["role"],
        operation="DELETE_POLICY",
        resource=f"policy:{policy_id}",
        result="SUCCESS",
        detail=f"Política '{record.name}' eliminada de dpids={target_dpids}",
    )
    return {"detail": "Política eliminada y verificada", "id": policy_id, "verified": True}


@app.post(
    "/api/v1/policies/reset",
    response_model=PolicyResetResponse,
    tags=["Políticas"],
)
async def reset_policies(
    user: Dict[str, str] = Depends(require_policy_writer),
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

    dpids = set()
    cookies = set()
    for record in current:
        cookies.add(record.cookie)
        for dpid in (record.dpids or [record.dpid]):
            dpids.add(dpid)
            await ryu.delete_flow_entries(build_ryu_delete_payload(dpid, record.cookie))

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


@app.get("/api/v1/users", response_model=UsersResponse, tags=["Usuarios"])
async def list_users(
    _admin: Dict[str, str] = Depends(require_admin),
) -> UsersResponse:
    """Lista las cuentas registradas en la base de datos (solo administrador)."""
    accounts = user_store.list_users()
    users = [
        UserRecord(
            username=a.username,
            role=a.role,
            active=a.active,
            created_at=a.created_at,
        )
        for a in accounts
    ]
    return UsersResponse(users=users, total=len(users))


@app.post("/api/v1/users", response_model=UserRecord, status_code=201, tags=["Usuarios"])
async def create_user_account(
    payload: UserCreate,
    admin: Dict[str, str] = Depends(require_admin),
) -> UserRecord:
    """Crea un nuevo usuario con rol asignado (solo administrador)."""
    if user_store.get_user(payload.username) is not None:
        raise HTTPException(status_code=409, detail=f"El usuario '{payload.username}' ya existe")

    account = user_store.create_user(payload.username, payload.password, payload.role)
    audit_store.record(
        username=admin["username"],
        role=admin["role"],
        operation="CREATE_USER",
        resource=f"user:{account.username}",
        result="SUCCESS",
        detail=f"Usuario creado con rol {account.role}",
    )
    return UserRecord(
        username=account.username,
        role=account.role,
        active=account.active,
        created_at=account.created_at,
    )


@app.patch("/api/v1/users/{username}", response_model=UserRecord, tags=["Usuarios"])
async def update_user_account(
    username: str,
    payload: UserUpdate,
    admin: Dict[str, str] = Depends(require_admin),
) -> UserRecord:
    """Actualiza rol, estado (activo/deshabilitado) o contraseña de un usuario."""
    if username == admin["username"] and payload.active is False:
        raise HTTPException(status_code=400, detail="No puedes deshabilitar tu propia cuenta")
    if username == admin["username"] and payload.role and payload.role != "administrador":
        raise HTTPException(status_code=400, detail="No puedes degradar tu propio rol")

    updated = user_store.update_user(
        username=username,
        role=payload.role,
        active=payload.active,
        password=payload.password,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail=f"Usuario '{username}' no encontrado")

    changes = []
    if payload.role is not None:
        changes.append(f"role={payload.role}")
    if payload.active is not None:
        changes.append(f"active={payload.active}")
    if payload.password is not None:
        changes.append("password_updated")

    audit_store.record(
        username=admin["username"],
        role=admin["role"],
        operation="UPDATE_USER",
        resource=f"user:{username}",
        result="SUCCESS",
        detail=", ".join(changes) if changes else "Sin cambios",
    )
    return UserRecord(
        username=updated.username,
        role=updated.role,
        active=updated.active,
        created_at=updated.created_at,
    )


@app.delete("/api/v1/users/{username}", tags=["Usuarios"])
async def delete_user_account(
    username: str,
    admin: Dict[str, str] = Depends(require_admin),
) -> dict:
    """Elimina una cuenta de usuario (solo administrador)."""
    if username == admin["username"]:
        raise HTTPException(status_code=400, detail="No puedes eliminar tu propia cuenta")

    deleted = user_store.delete_user(username)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Usuario '{username}' no encontrado")

    audit_store.record(
        username=admin["username"],
        role=admin["role"],
        operation="DELETE_USER",
        resource=f"user:{username}",
        result="SUCCESS",
        detail=f"Usuario '{username}' eliminado",
    )
    return {"detail": "Usuario eliminado", "username": username}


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


@app.get("/api/v1/anomalies", tags=["Anomalías"])
async def list_anomalies(
    _user: Dict[str, str] = Depends(get_current_user),
) -> dict:
    """Lista las anomalías detectadas y sus propuestas de mitigación."""
    items = anomaly_detector.list_anomalies()
    return {
        "anomalies": items,
        "total": len(items),
        "window_samples": anomaly_detector.window_stats(),
    }


@app.post("/api/v1/anomalies/scan", tags=["Anomalías"])
async def scan_anomalies(
    _user: Dict[str, str] = Depends(get_current_user),
    ryu: RyuClient = Depends(get_ryu_client),
) -> dict:
    """Recolecta métricas actuales y ejecuta una evaluación inmediata de anomalías."""
    await metrics_collector.collect(ryu)
    items = anomaly_detector.list_anomalies()
    return {
        "anomalies": items,
        "total": len(items),
        "window_samples": anomaly_detector.window_stats(),
    }


@app.post("/api/v1/anomalies/{anomaly_id}/approve", tags=["Anomalías"])
async def approve_anomaly_mitigation(
    anomaly_id: int,
    user: Dict[str, str] = Depends(require_policy_writer),
    ryu: RyuClient = Depends(get_ryu_client),
) -> dict:
    """Aprueba e instala en el switch la política de mitigación sugerida para una anomalía."""
    item = anomaly_detector.get_anomaly(anomaly_id)
    if item is None:
        raise HTTPException(status_code=404, detail=f"Anomalía {anomaly_id} no encontrada")
    if item["status"] == "approved":
        raise HTTPException(status_code=409, detail="La mitigación ya fue aprobada")

    policy_payload = PolicyCreate(**item["suggested_policy"])
    created = await create_policy(payload=policy_payload, user=user, ryu=ryu)
    updated = anomaly_detector.mark_approved(anomaly_id, created.id)
    audit_store.record(
        username=user["username"],
        role=user["role"],
        operation="APPROVE_ANOMALY_MITIGATION",
        resource=f"anomaly:{anomaly_id}",
        result="SUCCESS",
        detail=f"Mitigación aprobada -> política id={created.id}",
    )
    return {"anomaly": updated, "policy": created}


@app.post("/api/v1/anomalies/{anomaly_id}/dismiss", tags=["Anomalías"])
async def dismiss_anomaly(
    anomaly_id: int,
    user: Dict[str, str] = Depends(require_policy_writer),
) -> dict:
    """Descarta una anomalía sin modificar el plano de datos."""
    updated = anomaly_detector.dismiss(anomaly_id)
    if updated is None:
        raise HTTPException(status_code=404, detail=f"Anomalía {anomaly_id} no encontrada")
    audit_store.record(
        username=user["username"],
        role=user["role"],
        operation="DISMISS_ANOMALY",
        resource=f"anomaly:{anomaly_id}",
        result="SUCCESS",
        detail="Anomalía descartada manualmente",
    )
    return {"anomaly": updated}
