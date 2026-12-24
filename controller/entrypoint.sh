#!/bin/bash
set -e

OF_PORT="${CONTROLLER_PORT:-6653}"
REST_PORT="${RYU_INTERNAL_REST_PORT:-8080}"

echo "[controller] Iniciando Ryu 4.34 (OpenFlow=${OF_PORT}, REST=${REST_PORT})..."
exec ryu-manager \
    --observe-links \
    --ofp-tcp-listen-port "${OF_PORT}" \
    --wsapi-port "${REST_PORT}" \
    ryu.app.simple_switch_13 \
    ryu.app.ofctl_rest \
    ryu.app.rest_topology \
    /app/netcontrol_app.py
