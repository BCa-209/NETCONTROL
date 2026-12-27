"""Aplicación de monitorización OpenFlow 1.3 y métricas Packet-In para NETCONTROL."""

import json
import logging

from ryu.app.wsgi import ControllerBase, WSGIApplication, route
from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import DEAD_DISPATCHER, MAIN_DISPATCHER, set_ev_cls
from ryu.ofproto import ofproto_v1_3
from webob import Response


class NetcontrolStatsController(ControllerBase):
    """Expone estadísticas internas del controlador (Packet-In) vía WSGI."""

    def __init__(self, req, link, data, **config):
        super().__init__(req, link, data, **config)
        self.monitor_app = data["monitor_app"]

    @route("netcontrol", "/netcontrol/stats", methods=["GET"])
    def get_stats(self, _req, **_kwargs):
        body = json.dumps(
            {
                "packet_in_total": self.monitor_app.packet_in_total,
                "packet_in_by_dpid": {
                    str(k): v for k, v in self.monitor_app.packet_in_by_dpid.items()
                },
            }
        )
        return Response(content_type="application/json", charset="utf-8", body=body)


class NetcontrolMonitorApp(app_manager.RyuApp):
    """Registra conexiones, desconexiones, errores OpenFlow y conteo Packet-In."""

    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]
    _CONTEXTS = {"wsgi": WSGIApplication}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.datapaths = {}
        self.packet_in_total = 0
        self.packet_in_by_dpid = {}
        wsgi = kwargs["wsgi"]
        wsgi.register(NetcontrolStatsController, {"monitor_app": self})
        self.logger.setLevel(logging.INFO)
        self.logger.info("NetcontrolMonitorApp inicializada (OpenFlow 1.3 + WSGI stats)")

    @set_ev_cls(ofp_event.EventOFPStateChange, [MAIN_DISPATCHER, DEAD_DISPATCHER])
    def state_change_handler(self, ev):
        datapath = ev.datapath
        dpid = getattr(datapath, "id", None)
        if ev.state == MAIN_DISPATCHER:
            if dpid is not None and dpid not in self.datapaths:
                self.datapaths[dpid] = datapath
                self.packet_in_by_dpid.setdefault(dpid, 0)
                self.logger.info(
                    "Switch conectado: dpid=%016x address=%s",
                    dpid,
                    getattr(datapath, "address", "unknown"),
                )
        elif ev.state == DEAD_DISPATCHER:
            if dpid is not None and dpid in self.datapaths:
                del self.datapaths[dpid]
                self.logger.warning(
                    "Switch desconectado o error de conexión: dpid=%016x",
                    dpid,
                )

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
