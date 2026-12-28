#!/bin/bash
set -e

MODE="${1:-normal}"

get_pid() {
    pgrep -f "mininet:$1" | head -n 1
}

H1=$(get_pid h1)
H2=$(get_pid h2)
H3=$(get_pid h3)
H4=$(get_pid h4)
H5=$(get_pid h5)
H6=$(get_pid h6)

if [ -z "$H1" ] || [ -z "$H6" ]; then
    echo "ERROR: Hosts de la topología no encontrados."
    exit 1
fi

if [ "$MODE" = "normal" ]; then
    echo "[sim] Generando tráfico normal moderado entre hosts..."
    nsenter -t "$H1" -n ping -c 5 -i 0.2 10.0.0.2 >/dev/null 2>&1 || true
    nsenter -t "$H3" -n ping -c 5 -i 0.2 10.0.0.4 >/dev/null 2>&1 || true
    nsenter -t "$H6" -n iperf3 -s -1 >/dev/null 2>&1 &
    sleep 1
    nsenter -t "$H1" -n iperf3 -c 10.0.0.6 -b 5M -t 2 >/dev/null 2>&1 || true
    echo "[sim] Tráfico normal completado."
elif [ "$MODE" = "anomaly" ]; then
    echo "[sim] Generando tráfico anómalo controlado (ráfaga TCP + ráfaga ICMP)..."
    nsenter -t "$H6" -n iperf3 -s -1 >/dev/null 2>&1 &
    sleep 1
    nsenter -t "$H1" -n iperf3 -c 10.0.0.6 -t 2 >/dev/null 2>&1 || true
    nsenter -t "$H3" -n ping -c 150 -i 0.01 10.0.0.4 >/dev/null 2>&1 || true
    echo "[sim] Ráfaga anómala completada."
else
    echo "Uso: $0 [normal|anomaly]"
    exit 1
fi
