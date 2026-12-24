"""Esquemas Pydantic para respuestas y errores de la API."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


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
