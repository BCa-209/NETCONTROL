"""Aplicación de monitorización OpenFlow 1.3, Packet-In y negociación de rol."""

import json
import logging
import os

from ryu.app.wsgi import ControllerBase, WSGIApplication, route
from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import DEAD_DISPATCHER, MAIN_DISPATCHER, set_ev_cls
from ryu.ofproto import ofproto_v1_3
from webob import Response


ROLE_MAP = {
    "nochange": ofproto_v1_3.OFPCR_ROLE_NOCHANGE,
    "equal": ofproto_v1_3.OFPCR_ROLE_EQUAL,
    "master": ofproto_v1_3.OFPCR_ROLE_MASTER,
    "slave": ofproto_v1_3.OFPCR_ROLE_SLAVE,
}


class NetcontrolStatsController(ControllerBase):
    """Expone estadísticas Packet-In y permite consultar/cambiar el rol OpenFlow."""

    def __init__(self, req, link, data, **config):
        super().__init__(req, link, data, **config)
        self.monitor_app = data["monitor_app"]

    @route("netcontrol", "/netcontrol/stats", methods=["GET"])
    def get_stats(self, _req, **_kwargs):
        body = json.dumps(
            {
                "configured_role": self.monitor_app.configured_role,
                "negotiated_roles": {
                    str(k): v for k, v in self.monitor_app.negotiated_roles.items()
                },
                "packet_in_total": self.monitor_app.packet_in_total,
                "packet_in_by_dpid": {
                    str(k): v for k, v in self.monitor_app.packet_in_by_dpid.items()
                },
            }
        )
        return Response(content_type="application/json", charset="utf-8", body=body)

    @route("netcontrol", "/netcontrol/role", methods=["POST"])
    def set_role(self, req, **_kwargs):
        try:
            payload = json.loads(req.body.decode("utf-8") or "{}")
        except ValueError:
            return Response(status=400, content_type="application/json", charset="utf-8", body='{"detail":"JSON inválido"}')

        role_name = str(payload.get("role", "")).lower()
        if role_name not in ROLE_MAP:
            return Response(status=400, content_type="application/json", charset="utf-8", body='{"detail":"Rol inválido"}')

        self.monitor_app.configured_role = role_name
        for dp in list(self.monitor_app.datapaths.values()):
            self.monitor_app.send_role_request(dp, role_name)

        body = json.dumps({"status": "requested", "role": role_name})
        return Response(content_type="application/json", charset="utf-8", body=body)


class NetcontrolMonitorApp(app_manager.RyuApp):
    """Registra conexiones, errores, Packet-In y negocia rol MASTER/SLAVE OpenFlow 1.3."""

    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]
    _CONTEXTS = {"wsgi": WSGIApplication}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.datapaths = {}
        self.packet_in_total = 0
        self.packet_in_by_dpid = {}
        self.configured_role = os.getenv("CONTROLLER_ROLE", "master").lower()
        if self.configured_role not in ROLE_MAP:
            self.configured_role = "equal"
        self.negotiated_roles = {}
        self._gen_id = 1

        wsgi = kwargs["wsgi"]
        wsgi.register(NetcontrolStatsController, {"monitor_app": self})
        self.logger.setLevel(logging.INFO)
        self.logger.info(
            "NetcontrolMonitorApp inicializada (OpenFlow 1.3, rol=%s)",
            self.configured_role,
        )

    def send_role_request(self, datapath, role_name: str) -> None:
        ofp = datapath.ofproto
        parser = datapath.ofproto_parser
        role_code = ROLE_MAP.get(role_name, ofp.OFPCR_ROLE_EQUAL)
        self._gen_id += 1
        req = parser.OFPRoleRequest(datapath, role_code, self._gen_id)
        datapath.send_msg(req)
        self.negotiated_roles[datapath.id] = role_name

    @set_ev_cls(ofp_event.EventOFPStateChange, [MAIN_DISPATCHER, DEAD_DISPATCHER])
    def state_change_handler(self, ev):
        datapath = ev.datapath
        dpid = getattr(datapath, "id", None)
        if ev.state == MAIN_DISPATCHER:
            if dpid is not None and dpid not in self.datapaths:
                self.datapaths[dpid] = datapath
                self.packet_in_by_dpid.setdefault(dpid, 0)
                self.send_role_request(datapath, self.configured_role)
                self.logger.info(
                    "Switch conectado: dpid=%016x rol=%s address=%s",
                    dpid,
                    self.configured_role,
                    getattr(datapath, "address", "unknown"),
                )
        elif ev.state == DEAD_DISPATCHER:
            if dpid is not None and dpid in self.datapaths:
                del self.datapaths[dpid]
                self.negotiated_roles.pop(dpid, None)
                self.logger.warning(
                    "Switch desconectado o error de conexión: dpid=%016x",
                    dpid,
                )

    @set_ev_cls(ofp_event.EventOFPRoleReply, MAIN_DISPATCHER)
    def role_reply_handler(self, ev):
        msg = ev.msg
        dpid = getattr(msg.datapath, "id", 0) or 0
        rev_map = {v: k for k, v in ROLE_MAP.items()}
        role_str = rev_map.get(msg.role, str(msg.role))
        self.negotiated_roles[dpid] = role_str
        self.logger.info("Rol OpenFlow confirmado: dpid=%016x role=%s", dpid, role_str)

    @set_ev_cls(ofp_event.EventOFPPacketIn, MAIN_DISPATCHER)
    def packet_in_handler(self, ev):
        dpid = getattr(ev.msg.datapath, "id", 0) or 0
        self.packet_in_total += 1
        self.packet_in_by_dpid[dpid] = self.packet_in_by_dpid.get(dpid, 0) + 1

    @set_ev_cls(ofp_event.EventOFPErrorMsg, MAIN_DISPATCHER)
    def error_msg_handler(self, ev):
        msg = ev.msg
        dpid = getattr(msg.datapath, "id", 0) or 0
        self.logger.error(
            "Error OpenFlow recibido: dpid=%016x type=0x%02x code=0x%02x",
            dpid,
            msg.type,
            msg.code,
        )
