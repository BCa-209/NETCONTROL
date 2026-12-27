import React, { useState } from "react";

export default function TopologyView({ topology, controllerStatus }) {
  const [selected, setSelected] = useState(null);
  const switches = topology?.switches || [];
  const hosts = topology?.hosts || [];
  const links = topology?.links || [];
  const isConnected = controllerStatus?.status === "connected";

  const switchPositions = {};
  switches.forEach((sw, idx) => {
    const count = switches.length || 1;
    const x = count === 1 ? 320 : 110 + (idx * 420) / (count - 1);
    switchPositions[sw.dpid] = { x, y: 155, sw, idx };
  });

  // Deduplicar enlaces bidireccionales para dibujo limpio
  const drawnLinks = [];
  const seenPairs = new Set();
  links.forEach((lk) => {
    const a = lk.src?.dpid;
    const b = lk.dst?.dpid;
    if (!a || !b || !switchPositions[a] || !switchPositions[b]) return;
    const key = [a, b].sort().join("|");
    if (!seenPairs.has(key)) {
      seenPairs.add(key);
      drawnLinks.push({ a, b, srcPort: lk.src?.name, dstPort: lk.dst?.name });
    }
  });

  return (
    <div className="panel">
      <div className="panel-header">
        <h3>Topología detectada en tiempo real ({switches.length} switches)</h3>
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
            <rect x="240" y="18" width="160" height="46" rx="10" className="node-ctrl" />
            <text x="320" y="39" textAnchor="middle" className="node-title">
              Controlador Ryu
            </text>
            <text x="320" y="55" textAnchor="middle" className="node-sub">
              OpenFlow 1.3
            </text>
          </g>

          {/* Enlaces inter-switch */}
          {drawnLinks.map((lk) => {
            const p1 = switchPositions[lk.a];
            const p2 = switchPositions[lk.b];
            return (
              <g key={`${lk.a}-${lk.b}`}>
                <line x1={p1.x} y1={p1.y} x2={p2.x} y2={p2.y} className="link-data" />
              </g>
            );
          })}

          {switches.map((sw, idx) => {
            const { x: sx, y: sy } = switchPositions[sw.dpid];
            const ports = sw.ports || [];

            return (
              <g key={sw.dpid || idx}>
                {/* Enlace de control */}
                <line
                  x1="320"
                  y1="64"
                  x2={sx}
                  y2={sy - 24}
                  className={isConnected ? "link-ctrl" : "link-err"}
                  strokeDasharray="6 4"
                />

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
                  <rect x={sx - 64} y={sy - 24} width="128" height="48" rx="10" className="node-switch" />
                  <text x={sx} y={sy - 3} textAnchor="middle" className="node-title">
                    Switch s{idx + 1}
                  </text>
                  <text x={sx} y={sy + 14} textAnchor="middle" className="node-sub">
                    dpid: {sw.dpid?.slice(-4) || "0001"}
                  </text>
                </g>
              </g>
            );
          })}

          {hosts.map((host, hIdx) => {
            const parent = switchPositions[host.port?.dpid];
            const hx = parent ? parent.x : 110 + hIdx * 210;
            const hy = 270;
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
                <line
                  x1={parent ? parent.x : hx}
                  y1={parent ? parent.y + 24 : 180}
                  x2={hx}
                  y2={hy - 22}
                  className="link-data"
                />
                <rect x={hx - 56} y={hy - 22} width="112" height="44" rx="8" className="node-host" />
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
              Haz clic sobre el controlador, un switch o un host para inspeccionar sus detalles.
              {drawnLinks.length > 0 ? ` Enlaces inter-switch detectados: ${drawnLinks.length}.` : ""}
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
