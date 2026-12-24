import React, { useState } from "react";

export default function TopologyView({ topology, controllerStatus }) {
  const [selected, setSelected] = useState(null);
  const switches = topology?.switches || [];
  const hosts = topology?.hosts || [];
  const links = topology?.links || [];
  const isConnected = controllerStatus?.status === "connected";

  return (
    <div className="panel">
      <div className="panel-header">
        <h3>Topología detectada en tiempo real</h3>
        <span className={`badge ${isConnected ? "badge-ok" : "badge-err"}`}>
          {isConnected ? "Controlador conectado" : "Controlador sin conexión"}
        </span>
      </div>

      <div className="topo-grid">
        <svg viewBox="0 0 640 320" className="topo-svg" role="img" aria-label="Topología SDN">
          {/* Controlador SDN */}
          <g
            className="topo-node"
            onClick={() =>
              setSelected({
                type: "Controlador SDN",
                id: "Ryu 4.34 (OpenFlow 1.3)",
                detail: controllerStatus?.controller_url || "http://controller:8080",
                status: isConnected ? "connected" : "disconnected",
              })
            }
          >
            <rect x="240" y="20" width="160" height="48" rx="10" className="node-ctrl" />
            <text x="320" y="42" textAnchor="middle" className="node-title">
              Controlador Ryu
            </text>
            <text x="320" y="58" textAnchor="middle" className="node-sub">
              OpenFlow 1.3
            </text>
          </g>

          {switches.map((sw, idx) => {
            const sx = 320 + (idx - (switches.length - 1) / 2) * 200;
            const sy = 150;
            const ports = sw.ports || [];

            return (
              <g key={sw.dpid || idx}>
                {/* Enlace de control */}
                <line
                  x1="320"
                  y1="68"
                  x2={sx}
                  y2={sy - 26}
                  className={isConnected ? "link-ctrl" : "link-err"}
                  strokeDasharray="6 4"
                />

                {/* Puertos del switch hacia abajo si no hay hosts descubiertos aún */}
                {hosts.length === 0 &&
                  ports.map((port, pIdx) => {
                    const px = sx + (pIdx - (ports.length - 1) / 2) * 180;
                    const py = 265;
                    return (
                      <g key={port.port_no || pIdx}>
                        <line x1={sx} y1={sy + 26} x2={px} y2={py - 22} className="link-data" />
                        <rect x={px - 62} y={py - 22} width="124" height="44" rx="8" className="node-port" />
                        <text x={px} y={py - 2} textAnchor="middle" className="node-title">
                          {port.name || `puerto ${port.port_no}`}
                        </text>
                        <text x={px} y={py + 14} textAnchor="middle" className="node-sub">
                          {port.hw_addr || ""}
                        </text>
                      </g>
                    );
                  })}

                {/* Nodo Switch */}
                <g
                  className="topo-node"
                  onClick={() =>
                    setSelected({
                      type: "Switch OpenFlow",
                      id: `dpid ${sw.dpid}`,
                      detail: `${ports.length} puertos activos`,
                      ports,
                    })
                  }
                >
                  <rect x={sx - 75} y={sy - 26} width="150" height="52" rx="10" className="node-switch" />
                  <text x={sx} y={sy - 4} textAnchor="middle" className="node-title">
                    Switch OVS (s{idx + 1})
                  </text>
                  <text x={sx} y={sy + 14} textAnchor="middle" className="node-sub">
                    dpid: {sw.dpid?.slice(-4) || "0001"}
                  </text>
                </g>
              </g>
            );
          })}

          {hosts.map((host, hIdx) => {
            const hx = 320 + (hIdx - (hosts.length - 1) / 2) * 180;
            const hy = 265;
            return (
              <g
                key={host.mac || hIdx}
                className="topo-node"
                onClick={() =>
                  setSelected({
                    type: "Host",
                    id: host.ipv4?.join(", ") || host.mac,
                    detail: `MAC ${host.mac}`,
                  })
                }
              >
                <line x1="320" y1="176" x2={hx} y2={hy - 22} className="link-data" />
                <rect x={hx - 62} y={hy - 22} width="124" height="44" rx="8" className="node-host" />
                <text x={hx} y={hy - 2} textAnchor="middle" className="node-title">
                  {host.ipv4?.[0] || `Host ${hIdx + 1}`}
                </text>
                <text x={hx} y={hy + 14} textAnchor="middle" className="node-sub">
                  {host.mac}
                </text>
              </g>
            );
          })}
        </svg>

        <div className="topo-detail">
          <h4>Detalle del elemento</h4>
          {selected ? (
            <div>
              <p><strong>Tipo:</strong> {selected.type}</p>
              <p><strong>Identificador:</strong> {selected.id}</p>
              <p><strong>Información:</strong> {selected.detail}</p>
              {selected.ports && (
                <ul>
                  {selected.ports.map((p) => (
                    <li key={p.port_no}>
                      <code>{p.name}</code> ({p.hw_addr})
                    </li>
                  ))}
                </ul>
              )}
            </div>
          ) : (
            <p className="muted">
              Haz clic sobre el controlador, el switch o un host/puerto para inspeccionar sus detalles.
              {links.length > 0 ? ` Enlaces entre switches: ${links.length}.` : ""}
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
