import React, { useState } from "react";

const HIERARCHICAL_POSITIONS = {
  "0000000000000001": { x: 380, y: 112, label: "Core s1" },
  "0000000000000002": { x: 200, y: 200, label: "Dist s2" },
  "0000000000000003": { x: 560, y: 200, label: "Dist s3" },
  "0000000000000004": { x: 110, y: 290, label: "Acc s4" },
  "0000000000000005": { x: 290, y: 290, label: "Acc s5" },
  "0000000000000006": { x: 470, y: 290, label: "Acc s6" },
  "0000000000000007": { x: 650, y: 290, label: "Acc s7" },
};

export default function TopologyView({ topology, controllerStatus }) {
  const [selected, setSelected] = useState(null);
  const switches = topology?.switches || [];
  const hosts = topology?.hosts || [];
  const links = topology?.links || [];
  const isConnected = controllerStatus?.status === "connected";

  const switchPositions = {};
  const isHierarchical =
    switches.length === 7 && switches.every((sw) => HIERARCHICAL_POSITIONS[sw.dpid]);

  switches.forEach((sw, idx) => {
    if (isHierarchical) {
      const pos = HIERARCHICAL_POSITIONS[sw.dpid];
      switchPositions[sw.dpid] = { x: pos.x, y: pos.y, label: pos.label, sw, idx };
    } else {
      const count = switches.length || 1;
      const x = count === 1 ? 380 : 120 + (idx * 520) / (count - 1);
      switchPositions[sw.dpid] = { x, y: 170, label: `Switch s${idx + 1}`, sw, idx };
    }
  });

  const drawnLinks = [];
  const seenPairs = new Set();
  links.forEach((lk) => {
    const a = lk.src?.dpid;
    const b = lk.dst?.dpid;
    if (!a || !b || !switchPositions[a] || !switchPositions[b]) return;
    const key = [a, b].sort().join("|");
    if (!seenPairs.has(key)) {
      seenPairs.add(key);
      drawnLinks.push({ a, b });
    }
  });

  // Agrupar hosts por switch padre para evitar solapamiento si hay 2 hosts en un switch
  const hostsByParent = {};
  hosts.forEach((h) => {
    const pDpid = h.port?.dpid || "unknown";
    hostsByParent[pDpid] = hostsByParent[pDpid] || [];
    hostsByParent[pDpid].push(h);
  });

  return (
    <div className="panel">
      <div className="panel-header">
        <h3>
          Topología {isHierarchical ? "jerárquica (3 capas)" : "en tiempo real"} ({switches.length} switches)
        </h3>
        <span className={`badge ${isConnected ? "badge-ok" : "badge-err"}`}>
          {isConnected ? "Controlador conectado" : "Controlador sin conexión"}
        </span>
      </div>

      <div className="topo-grid">
        <svg viewBox="0 0 760 410" className="topo-svg" role="img" aria-label="Topología SDN">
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
            <rect x="290" y="14" width="180" height="44" rx="10" className="node-ctrl" />
            <text x="380" y="34" textAnchor="middle" className="node-title">
              Controlador Ryu
            </text>
            <text x="380" y="49" textAnchor="middle" className="node-sub">
              OpenFlow 1.3 (MASTER/SLAVE)
            </text>
          </g>

          {/* Enlaces inter-switch */}
          {drawnLinks.map((lk) => {
            const p1 = switchPositions[lk.a];
            const p2 = switchPositions[lk.b];
            return (
              <line
                key={`${lk.a}-${lk.b}`}
                x1={p1.x}
                y1={p1.y}
                x2={p2.x}
                y2={p2.y}
                className="link-data"
              />
            );
          })}

          {switches.map((sw, idx) => {
            const { x: sx, y: sy, label } = switchPositions[sw.dpid];
            const ports = sw.ports || [];

            return (
              <g key={sw.dpid || idx}>
                <line
                  x1="380"
                  y1="58"
                  x2={sx}
                  y2={sy - 20}
                  className={isConnected ? "link-ctrl" : "link-err"}
                  strokeDasharray="5 4"
                  opacity="0.45"
                />
                <g
                  className="topo-node"
                  onClick={() =>
                    setSelected({
                      type: "Switch OpenFlow",
                      id: `${label} (dpid ${sw.dpid})`,
                      detail: `${ports.length} puertos activos`,
                      ports,
                    })
                  }
                >
                  <rect x={sx - 54} y={sy - 20} width="108" height="40" rx="8" className="node-switch" />
                  <text x={sx} y={sy - 1} textAnchor="middle" className="node-title">
                    {label}
                  </text>
                  <text x={sx} y={sy + 13} textAnchor="middle" className="node-sub">
                    dpid: {sw.dpid?.slice(-4) || "0001"}
                  </text>
                </g>
              </g>
            );
          })}

          {Object.entries(hostsByParent).map(([pDpid, group]) =>
            group.map((host, gIdx) => {
              const parent = switchPositions[pDpid];
              const baseX = parent ? parent.x : 110 + gIdx * 120;
              const offset = group.length > 1 ? (gIdx - (group.length - 1) / 2) * 86 : 0;
              const hx = baseX + offset;
              const hy = 372;
              return (
                <g
                  key={host.mac || `${pDpid}-${gIdx}`}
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
                    x1={baseX}
                    y1={parent ? parent.y + 20 : 210}
                    x2={hx}
                    y2={hy - 18}
                    className="link-data"
                  />
                  <rect x={hx - 38} y={hy - 18} width="76" height="36" rx="6" className="node-host" />
                  <text x={hx} y={hy - 1} textAnchor="middle" className="node-title">
                    {host.ipv4?.[0] || `Host`}
                  </text>
                  <text x={hx} y={hy + 12} textAnchor="middle" className="node-sub">
                    {host.mac?.slice(-5)}
                  </text>
                </g>
              );
            })
          )}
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
