"""Definición reproducible de la topología mínima de NETCONTROL en Mininet."""

import argparse
import os
import signal
import socket
import subprocess
import sys
import time

from mininet.link import TCLink
from mininet.log import info, setLogLevel
from mininet.net import Mininet
from mininet.node import OVSSwitch, RemoteController
from mininet.topo import Topo


class NetcontrolMinimalTopo(Topo):
    """Topología inicial: 1 switch Open vSwitch (s1) y 2 hosts (h1, h2)."""

    def build(self) -> None:
        s1 = self.addSwitch("s1")
        h1 = self.addHost("h1", ip="10.0.0.1/24", mac="00:00:00:00:00:01")
        h2 = self.addHost("h2", ip="10.0.0.2/24", mac="00:00:00:00:00:02")

        self.addLink(h1, s1)
        self.addLink(h2, s1)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Topología mínima NETCONTROL")
    parser.add_argument(
        "--mode",
        choices=["standalone", "controller"],
        default=os.getenv("TOPOLOGY_MODE", "standalone"),
        help="standalone (sin controlador, Etapa 2) o controller (OpenFlow remoto, Etapa 3+)",
    )
    parser.add_argument(
        "--controller-host",
        default=os.getenv("CONTROLLER_HOST", "controller"),
        help="Host o IP del controlador SDN",
    )
    parser.add_argument(
        "--controller-hosts",
        default=os.getenv("CONTROLLER_HOSTS", ""),
        help="Lista separada por comas de controladores para modo multi-controlador",
    )
    parser.add_argument(
        "--controller-port",
        type=int,
        default=int(os.getenv("CONTROLLER_PORT", "6653")),
        help="Puerto OpenFlow del controlador SDN",
    )
    parser.add_argument(
        "--openflow",
        default=os.getenv("OPENFLOW_VERSION", "OpenFlow13"),
        help="Versión de protocolo OpenFlow para OVS",
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="Ejecutar prueba pingall y finalizar",
    )
    return parser.parse_args()


def main() -> int:
    setLogLevel("info")
    args = parse_args()
    topo = NetcontrolMinimalTopo()

    if args.mode == "standalone":
        net = Mininet(
            topo=topo,
            switch=lambda name, **kw: OVSSwitch(
                name, failMode="standalone", protocols=args.openflow, **kw
            ),
            controller=None,
            link=TCLink,
            autoSetMacs=False,
        )
    else:
        controller_ip = args.controller_host
        for attempt in range(1, 11):
            try:
                controller_ip = socket.gethostbyname(args.controller_host)
                break
            except socket.gaierror:
                info(f"*** Esperando resolución DNS de {args.controller_host} ({attempt}/10)...\n")
                time.sleep(1)

        info(f"*** Conectando switch al controlador {controller_ip}:{args.controller_port}\n")
        net = Mininet(
            topo=topo,
            switch=lambda name, **kw: OVSSwitch(
                name, failMode="secure", protocols=args.openflow, **kw
            ),
            controller=lambda name: RemoteController(
                name, ip=controller_ip, port=args.controller_port
            ),
            link=TCLink,
            autoSetMacs=False,
        )

    running = True

    def handle_signal(signum, _frame):
        nonlocal running
        info(f"\n*** Señal {signum} recibida, deteniendo topología...\n")
        running = False

    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)

    net.start()

    if args.mode == "controller" and args.controller_hosts.strip():
        targets = []
        for host in [h.strip() for h in args.controller_hosts.split(",") if h.strip()]:
            resolved = host
            for _ in range(10):
                try:
                    resolved = socket.gethostbyname(host)
                    break
                except socket.gaierror:
                    time.sleep(1)
            targets.append(f"tcp:{resolved}:{args.controller_port}")
        if targets:
            info(f"*** Configurando multi-controlador en s1: {' '.join(targets)}\n")
            subprocess.run(["ovs-vsctl", "set-controller", "s1", *targets], check=True)

    info("*** Topología NETCONTROL iniciada\n")
    info(f"*** Hosts: {[h.name for h in net.hosts]}\n")
    info(f"*** Switches: {[s.name for s in net.switches]}\n")

    try:
        if args.test:
            loss = net.pingAll()
            return 0 if loss == 0 else 1

        while running:
            time.sleep(1)
    finally:
        net.stop()
        info("*** Topología detenida correctamente\n")

    return 0


if __name__ == "__main__":
    sys.exit(main())
