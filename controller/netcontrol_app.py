"""Aplicación mínima de monitorización de eventos OpenFlow para NETCONTROL."""

import logging

from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import DEAD_DISPATCHER, MAIN_DISPATCHER, set_ev_cls
from ryu.ofproto import ofproto_v1_3


class NetcontrolMonitorApp(app_manager.RyuApp):
    """Registra conexiones, desconexiones y errores OpenFlow 1.3 de los switches."""

    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.datapaths = {}
        self.logger.setLevel(logging.INFO)
        self.logger.info("NetcontrolMonitorApp inicializada (OpenFlow 1.3)")

    @set_ev_cls(ofp_event.EventOFPStateChange, [MAIN_DISPATCHER, DEAD_DISPATCHER])
    def state_change_handler(self, ev):
        datapath = ev.datapath
        dpid = getattr(datapath, "id", None)
        if ev.state == MAIN_DISPATCHER:
            if dpid is not None and dpid not in self.datapaths:
                self.datapaths[dpid] = datapath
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
