#!/bin/bash
set -e

echo "[switch] Cargando módulo del kernel openvswitch..."
if modprobe openvswitch 2>/dev/null; then
    echo "[switch] Módulo openvswitch cargado correctamente."
else
    echo "[switch] ADVERTENCIA: No se pudo cargar el módulo openvswitch vía modprobe."
fi

echo "[switch] Iniciando Open vSwitch..."
service openvswitch-switch start

echo "[switch] Limpiando estado previo de Mininet..."
mn -c >/dev/null 2>&1 || true

PROFILE="${TOPOLOGY_PROFILE:-hierarchical3}"
MODE="${TOPOLOGY_MODE:-standalone}"
CTRL_HOST="${CONTROLLER_HOST:-controller}"
CTRL_PORT="${CONTROLLER_PORT:-6653}"
OF_VERSION="${OPENFLOW_VERSION:-OpenFlow13}"

echo "[switch] Iniciando topología Mininet (perfil=${PROFILE}, modo=${MODE}, openflow=${OF_VERSION})..."
exec python3 /app/topology.py \
    --profile "${PROFILE}" \
    --mode "${MODE}" \
    --controller-host "${CTRL_HOST}" \
    --controller-port "${CTRL_PORT}" \
    --openflow "${OF_VERSION}"
