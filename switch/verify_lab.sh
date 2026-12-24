#!/bin/bash
set -e

echo "=== 1. Estado de Open vSwitch ==="
ovs-vsctl show

echo "=== 2. Puertos de s1 ==="
ovs-ofctl -O OpenFlow13 show s1

echo "=== 3. Interfaces de red del contenedor ==="
ip -brief link show

echo "=== 4. Conectividad h1 -> h2 (10.0.0.2) ==="
H1_PID=$(pgrep -f "mininet:h1" | head -n 1)
H2_PID=$(pgrep -f "mininet:h2" | head -n 1)

if [ -z "$H1_PID" ] || [ -z "$H2_PID" ]; then
    echo "ERROR: No se encontraron los procesos de namespace de h1/h2."
    exit 1
fi

echo "--- IP de h1 ---"
nsenter -t "$H1_PID" -n ip -brief addr show
echo "--- IP de h2 ---"
nsenter -t "$H2_PID" -n ip -brief addr show

echo "--- Ping h1 -> h2 ---"
nsenter -t "$H1_PID" -n ping -c 4 10.0.0.2

echo "--- Ping h2 -> h1 ---"
nsenter -t "$H2_PID" -n ping -c 4 10.0.0.1

echo "=== VERIFICACIÓN COMPLETADA ==="
