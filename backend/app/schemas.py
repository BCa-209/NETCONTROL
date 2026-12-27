"""Esquemas Pydantic para respuestas y errores de la API."""

from datetime import datetime
from ipaddress import IPv4Address
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator


class ErrorResponse(BaseModel):
    detail: str
    code: str
    timestamp: datetime


class HealthResponse(BaseModel):
    status: str = "ok"
    app_name: str
    environment: str
    timestamp: datetime


class ControllerStatusResponse(BaseModel):
    status: str = Field(description="connected | disconnected")
    controller_url: str
    switches_count: int
    switch_ids: List[int]
    controllers: List[Dict[str, Any]] = Field(default_factory=list)
    timestamp: datetime


class SwitchNode(BaseModel):
    dpid: str
    ports: List[Dict[str, Any]] = Field(default_factory=list)


class HostNode(BaseModel):
    mac: str
    ipv4: List[str] = Field(default_factory=list)
    port: Dict[str, Any] = Field(default_factory=dict)


class TopologyLink(BaseModel):
    src: Dict[str, Any]
    dst: Dict[str, Any]


class TopologyResponse(BaseModel):
    switches: List[SwitchNode]
    hosts: List[HostNode]
    links: List[TopologyLink]
    timestamp: datetime


class NodesResponse(BaseModel):
    switches: List[SwitchNode]
    hosts: List[HostNode]
    total_switches: int
    total_hosts: int
    timestamp: datetime


class FlowsResponse(BaseModel):
    flows_by_switch: Dict[str, List[Dict[str, Any]]]
    total_flows: int
    timestamp: datetime


class EventItem(BaseModel):
    id: int
    level: str
    source: str
    message: str
    resource: Optional[str] = None
    timestamp: datetime


class EventsResponse(BaseModel):
    events: List[EventItem]
    total: int


class PolicyCreate(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    dpid: int = Field(default=1, ge=1)
    dpids: Optional[List[int]] = None
    apply_all_switches: bool = False
    src_ip: str
    dst_ip: str
    action: Literal["allow", "deny"]
    priority: int = Field(default=100, ge=10, le=65000)
    protocol: Literal["any", "icmp", "tcp", "udp"] = "any"

    @field_validator("src_ip", "dst_ip")
    @classmethod
    def validate_ipv4(cls, value: str) -> str:
        try:
            return str(IPv4Address(value.strip()))
        except ValueError as exc:
            raise ValueError(f"Dirección IPv4 inválida: {value}") from exc

    @model_validator(mode="after")
    def validate_distinct_endpoints(self) -> "PolicyCreate":
        if self.src_ip == self.dst_ip:
            raise ValueError("La IP de origen y destino no pueden ser iguales")
        return self


class PolicyRecord(BaseModel):
    id: int
    cookie: int
    name: str
    dpid: int
    dpids: List[int] = Field(default_factory=list)
    src_ip: str
    dst_ip: str
    action: Literal["allow", "deny"]
    priority: int
    protocol: Literal["any", "icmp", "tcp", "udp"]
    verified: bool
    status: str
    created_at: datetime


class PoliciesResponse(BaseModel):
    policies: List[PolicyRecord]
    total: int


class PolicyResetResponse(BaseModel):
    removed_count: int
    verified: bool
    timestamp: datetime


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class UserInfo(BaseModel):
    username: str
    role: Literal["administrador", "operador", "observador"]


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: Optional[str] = None
    token_type: str = "bearer"
    user: UserInfo


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=10)


class LogoutRequest(BaseModel):
    refresh_token: str = Field(min_length=10)


class UserCreate(BaseModel):
    username: str = Field(min_length=2, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(min_length=6, max_length=128)
    role: Literal["administrador", "operador", "observador"] = "observador"


class UserUpdate(BaseModel):
    role: Optional[Literal["administrador", "operador", "observador"]] = None
    active: Optional[bool] = None
    password: Optional[str] = Field(default=None, min_length=6, max_length=128)


class UserRecord(BaseModel):
    username: str
    role: Literal["administrador", "operador", "observador"]
    active: bool
    created_at: datetime


class UsersResponse(BaseModel):
    users: List[UserRecord]
    total: int


class AuditLogItem(BaseModel):
    id: int
    username: str
    role: str
    operation: str
    resource: str
    result: str
    detail: Optional[str] = None
    timestamp: datetime


class AuditResponse(BaseModel):
    logs: List[AuditLogItem]
    total: int
