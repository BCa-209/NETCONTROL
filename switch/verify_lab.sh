#!/bin/bash
set -e

echo "=== 1. Estado de Open vSwitch ==="
ovs-vsctl show

echo "=== 2. Conectividad entre hosts activos ==="
H1_PID=$(pgrep -f "mininet:h1" | head -n 1)
H2_PID=$(pgrep -f "mininet:h2" | head -n 1)
H3_PID=$(pgrep -f "mininet:h3" | head -n 1 || true)

if [ -z "$H1_PID" ] || [ -z "$H2_PID" ]; then
    echo "ERROR: No se encontraron los procesos de namespace de h1/h2."
    exit 1
fi

echo "--- Ping h1 -> h2 (10.0.0.2) ---"
nsenter -t "$H1_PID" -n ping -c 2 -W 1 10.0.0.2

if [ -n "$H3_PID" ]; then
    echo "--- Ping h1 -> h3 (10.0.0.3) ---"
    nsenter -t "$H1_PID" -n ping -c 2 -W 1 10.0.0.3
    echo "--- Ping h2 -> h3 (10.0.0.3) ---"
    nsenter -t "$H2_PID" -n ping -c 2 -W 1 10.0.0.3
fi

echo "=== VERIFICACIÓN COMPLETADA ==="
