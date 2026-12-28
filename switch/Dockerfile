FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    kmod \
    openvswitch-switch \
    mininet \
    iproute2 \
    iputils-ping \
    net-tools \
    iperf3 \
    python3 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY topology.py /app/topology.py
COPY entrypoint.sh /app/entrypoint.sh
COPY verify_lab.sh /app/verify_lab.sh
COPY sim_traffic.sh /app/sim_traffic.sh

RUN sed -i 's/\r$//' /app/entrypoint.sh /app/verify_lab.sh /app/sim_traffic.sh && chmod +x /app/entrypoint.sh /app/verify_lab.sh /app/sim_traffic.sh

ENTRYPOINT ["/app/entrypoint.sh"]
