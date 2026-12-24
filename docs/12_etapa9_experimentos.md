# Etapa 9 — Experimentos y evaluación comparativa

**Fecha de ejecución:** 2026-12-24  
**Script reproducible:** [experiments/run_experiments.ps1](../experiments/run_experiments.ps1)  
**Datos crudos:** [experiments/results.json](../experiments/results.json)

## 1. Metodología y configuración del laboratorio

- **Topología:** 1 switch Open vSwitch `2.17.12` (`s1`, `OpenFlow13`), 2 hosts (`h1` `10.0.0.1/24`, `h2` `10.0.0.2/24`), controlador `Ryu 4.34`, backend `FastAPI 0.115.6`.
- **Entorno:** Windows 11 Pro + Docker Desktop `28.4.0` (WSL2 `6.6.87.1-microsoft-standard-WSL2`).
- **Reglas metodológicas:**
  - Misma topología y estado inicial limpio (`POST /api/v1/policies/reset`) antes de cada experimento.
  - 3 repeticiones independientes para los experimentos A y B.
  - Separación explícita entre valores medidos e interpretación.

---

## 2. Experimento A — Configuración de política: Tradicional vs. SDN

Se comparó la aplicación de una regla de bloqueo ICMP (`10.0.0.1 -> 10.0.0.2`, prioridad `200`) mediante:
1. **Método tradicional (CLI):** `ovs-ofctl -O OpenFlow13 add-flow` + verificación manual con `ovs-ofctl dump-flows` (2 operaciones).
2. **Método SDN (API REST):** `POST /api/v1/policies` con verificación automática en el switch y registro de auditoría (1 operación).

### Resultados medidos

| Repetición | Tradicional (ms) | SDN API (ms) | Pérdida con bloqueo | Pérdida tras revertir | Ops. Tradicional | Ops. SDN |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 403.13 | 27.07 | 100% / 100% | 0% / 0% | 2 | 1 |
| 2 | 484.56 | 28.55 | 100% / 100% | 0% / 0% | 2 | 1 |
| 3 | 395.21 | 31.19 | 100% / 100% | 0% / 0% | 2 | 1 |
| **Promedio** | **427.63** | **28.94** | **100%** | **0%** | **2** | **1** |

```mermaid
xychart-beta
    title "Tiempo de aplicación de política (ms) — Tradicional vs SDN"
    x-axis ["Rep 1", "Rep 2", "Rep 3", "Promedio"]
    y-axis "Tiempo (ms)" 0 --> 520
    bar [403.13, 484.56, 395.21, 427.63]
    bar [27.07, 28.55, 31.19, 28.94]
```

### Interpretación y alcance

- Ambos enfoques lograron el mismo efecto funcional en el plano de datos (`100%` de bloqueo y `0%` de pérdida al revertir).
- En el tiempo medido del método tradicional influye la sobrecarga de invocar procesos CLI dentro del contenedor (`docker compose exec`), mientras que la API SDN reutiliza la sesión persistente de Ryu con Open vSwitch y automatiza la verificación y auditoría en una sola llamada.

---

## 3. Experimento B — Bloqueo y recuperación en SDN

Se midió la latencia inicial (`ping`), el bloqueo efectivo tras `POST /api/v1/policies` (`deny icmp`) y el tiempo total de recuperación (`DELETE /api/v1/policies/{id}` + primer `ping` exitoso).

### Resultados medidos

| Repetición | RTT inicial prom. (ms) | Pérdida en bloqueo | Tiempo de recuperación (ms) | Pérdida post-recup. | RTT post-recup. (ms) |
|---:|---:|---:|---:|---:|---:|
| 1 | 0.081 | 100% | 246.86 | 0% | 0.231 |
| 2 | 0.049 | 100% | 231.68 | 0% | 0.675 |
| 3 | 0.043 | 100% | 265.84 | 0% | 0.241 |
| **Promedio** | **0.058** | **100%** | **248.13** | **0%** | **0.382** |

### Interpretación

- La retirada de la regla y recuperación de conectividad fue determinista (`0%` pérdida en las 3 repeticiones) con un tiempo promedio de `248.13 ms` (incluyendo la ejecución de `ping` desde el namespace del host).

---

## 4. Experimento C — Monitorización de tráfico controlado (`iperf3` + OVS/Prometheus)

Se generó tráfico TCP durante `5 s` desde `h1` hacia `h2` con `iperf3 -c 10.0.0.2 -t 5 -J`, comparando los bytes reportados por `iperf3` contra los contadores reales del puerto `s1-eth1` consultados en `/api/v1/metrics/summary`.

### Resultados medidos

| Indicador | Valor medido | Fuente |
|---|---:|---|
| Bytes enviados (`iperf3`) | 24,465,899,520 B (~24.47 GB) | `iperf3` en `h1` |
| Throughput enviado | 39,144.21 Mbps | `iperf3` en `h1` |
| Bytes recibidos (`iperf3`) | 24,458,559,488 B (~24.46 GB) | `iperf3` en `h2` |
| Throughput recibido | 38,797.68 Mbps | `iperf3` en `h2` |
| Delta `rx_bytes` en `s1-eth1` | 24,501,346,605 B (555,079 pkts) | Ryu `/stats/port/1` |
| Delta `tx_bytes` en `s1-eth1` (ACKs) | 26,267,932 B (397,994 pkts) | Ryu `/stats/port/1` |

### Interpretación

- La diferencia entre los bytes de aplicación reportados por `iperf3` (`24,465,899,520 B`) y `rx_bytes` en `s1-eth1` (`24,501,346,605 B`) es de `~0.14%`, atribuible a cabeceras Ethernet/IP/TCP de capa 2–4 contabilizadas en la interfaz del switch.
- El throughput elevado (~`39 Gbps`) corresponde al reenvío en memoria del kernel sobre interfaces virtuales `veth` en un mismo host y no debe extrapolarse a enlaces físicos.

## 5. Conclusiones sustentadas

1. La gestión mediante API SDN redujo las operaciones manuales de `2` a `1` y el tiempo de aplicación medido de `427.63 ms` a `28.94 ms` en el entorno de laboratorio, incorporando verificación automática y trazabilidad en SQLite.
2. El bloqueo y la reversión de políticas fueron reproducibles al `100%` en todas las repeticiones, recuperando la conectividad en `248.13 ms` promedio.
3. Las métricas recolectadas por Ryu/Prometheus reflejan fielmente el tráfico real del plano de datos (`~0.14%` de sobrecarga de cabeceras respecto al payload `iperf3`).
