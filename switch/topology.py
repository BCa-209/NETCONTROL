"""Definición reproducible de topologías de NETCONTROL en Mininet."""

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
    """Topología mínima: 1 switch Open vSwitch (s1) y 2 hosts (h1, h2)."""

    def build(self) -> None:
        s1 = self.addSwitch("s1", dpid="0000000000000001")
        h1 = self.addHost("h1", ip="10.0.0.1/24", mac="00:00:00:00:00:01")
        h2 = self.addHost("h2", ip="10.0.0.2/24", mac="00:00:00:00:00:02")

        self.addLink(h1, s1)
        self.addLink(h2, s1)


class NetcontrolDistributedTopo(Topo):
    """Topología distribuida lineal: s1---s2---s3 con hosts h1, h2, h3."""

    def build(self) -> None:
        s1 = self.addSwitch("s1", dpid="0000000000000001")
        s2 = self.addSwitch("s2", dpid="0000000000000002")
        s3 = self.addSwitch("s3", dpid="0000000000000003")

        h1 = self.addHost("h1", ip="10.0.0.1/24", mac="00:00:00:00:00:01")
        h2 = self.addHost("h2", ip="10.0.0.2/24", mac="00:00:00:00:00:02")
        h3 = self.addHost("h3", ip="10.0.0.3/24", mac="00:00:00:00:00:03")

        self.addLink(h1, s1)
        self.addLink(h2, s2)
        self.addLink(h3, s3)
        self.addLink(s1, s2)
        self.addLink(s2, s3)


class NetcontrolHierarchical3Topo(Topo):
    """Topología jerárquica de 3 capas (Núcleo, Distribución, Acceso) sin bucles L2.

    - Capa Núcleo: s1 (dpid 1)
    - Capa Distribución: s2 (dpid 2), s3 (dpid 3)
    - Capa Acceso: s4 (dpid 4), s5 (dpid 5), s6 (dpid 6), s7 (dpid 7)
    - Hosts: h1..h6 (10.0.0.1/24 .. 10.0.0.6/24)
    """

    def build(self) -> None:
        # Capa 1: Núcleo
        s1 = self.addSwitch("s1", dpid="0000000000000001")

        # Capa 2: Distribución
        s2 = self.addSwitch("s2", dpid="0000000000000002")
        s3 = self.addSwitch("s3", dpid="0000000000000003")

        # Capa 3: Acceso
        s4 = self.addSwitch("s4", dpid="0000000000000004")
        s5 = self.addSwitch("s5", dpid="0000000000000005")
        s6 = self.addSwitch("s6", dpid="0000000000000006")
        s7 = self.addSwitch("s7", dpid="0000000000000007")

        # Enlaces jerárquicos (árbol libre de bucles)
        self.addLink(s1, s2)
        self.addLink(s1, s3)
        self.addLink(s2, s4)
        self.addLink(s2, s5)
        self.addLink(s3, s6)
        self.addLink(s3, s7)

        # Hosts en capa de acceso
        h1 = self.addHost("h1", ip="10.0.0.1/24", mac="00:00:00:00:00:01")
        h2 = self.addHost("h2", ip="10.0.0.2/24", mac="00:00:00:00:00:02")
        h3 = self.addHost("h3", ip="10.0.0.3/24", mac="00:00:00:00:00:03")
        h4 = self.addHost("h4", ip="10.0.0.4/24", mac="00:00:00:00:00:04")
        h5 = self.addHost("h5", ip="10.0.0.5/24", mac="00:00:00:00:00:05")
        h6 = self.addHost("h6", ip="10.0.0.6/24", mac="00:00:00:00:00:06")

        self.addLink(h1, s4)
        self.addLink(h2, s4)
        self.addLink(h3, s5)
        self.addLink(h4, s6)
        self.addLink(h5, s7)
        self.addLink(h6, s7)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Topología NETCONTROL")
    parser.add_argument(
        "--profile",
        choices=["minimal", "distributed", "hierarchical3"],
        default=os.getenv("TOPOLOGY_PROFILE", "hierarchical3"),
        help="minimal (1 switch), distributed (3 switches) o hierarchical3 (7 switches, 3 capas)",
    )
    parser.add_argument(
        "--mode",
        choices=["standalone", "controller"],
        default=os.getenv("TOPOLOGY_MODE", "standalone"),
        help="standalone (sin controlador) o controller (OpenFlow remoto)",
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
    if args.profile == "hierarchical3":
        topo = NetcontrolHierarchical3Topo()
    elif args.profile == "distributed":
        topo = NetcontrolDistributedTopo()
    else:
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

        info(f"*** Conectando switches al controlador {controller_ip}:{args.controller_port}\n")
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
            for sw in net.switches:
                info(f"*** Configurando multi-controlador en {sw.name}: {' '.join(targets)}\n")
                subprocess.run(["ovs-vsctl", "set-controller", sw.name, *targets], check=True)

    info(f"*** Topología NETCONTROL ({args.profile}) iniciada\n")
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
