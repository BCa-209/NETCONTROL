# Guion de exposición y defensa — NETCONTROL

## Parte 1: Guion de exposición (5–7 minutos)

### 1. Apertura y planteamiento del problema (45 s)

> *"Buenos días/tardes ingeniero y compañeros. Hoy presento **NETCONTROL**, una plataforma centralizada para administrar, monitorizar y automatizar redes virtualizadas mediante APIs REST y Redes Definidas por Software (SDN).*
>
> *En la administración tradicional, aplicar una regla en múltiples switches o auditar cambios implica conectarse por CLI equipo por equipo, verificar manualmente y sin trazabilidad centralizada. NETCONTROL resuelve esto desacoplando el plano de control del plano de datos: orquesta políticas de forma atómica a través de una API REST segura y verifica cada regla directamente en todos los switches antes de confirmarla."*

### 2. Arquitectura y capacidades implementadas (1 min 15 s)

> *"La plataforma corre de forma reproducible en **8 contenedores Docker** sobre WSL2:*
> - *En el **plano de datos**, **Mininet + Open vSwitch 2.17.12** con topología distribuida de 3 switches interconectados (`s1`---`s2`---`s3`) y 3 hosts (`h1`, `h2`, `h3`).*
> - *En el **plano de control**, un clúster de **2 controladores Ryu 4.34** (`MASTER` y `SLAVE`) bajo **OpenFlow 1.3** con failover automático.*
> - *En el **backend**, **FastAPI** con autenticación **JWT (`access` + `refresh_token`)**, tres roles (**administrador**, **operador** y **observador**), gestión CRUD de usuarios, auditoría persistente en **SQLite** y un detector estadístico de anomalías con mitigación asistida.*
> - *En el **frontend**, **React 18** detrás de **Nginx** con diagrama multi-switch en tiempo real.*
> - *Y en **observabilidad**, **Prometheus**, **Alertmanager** (webhooks al panel) y **Grafana** con persistencia en volúmenes y tableros de tráfico, salud y SLA."*

### 3. Demostración en vivo (2 min)

*(Referencia paso a paso en [extra_presentacion_y_demo.md](extra_presentacion_y_demo.md)):*

1. **Roles y usuarios:** *"Ingreso como `observer` (solo lectura, `HTTP 403` en cambios). Luego como `admin`, muestro la pestaña **Usuarios** donde puedo crear cuentas con rol `operador` o deshabilitarlas en caliente."*
2. **Orquestación distribuida multi-switch:** *"Desde **Políticas**, aplico una regla `deny icmp` de `h1` (`10.0.0.1`) a `h3` (`10.0.0.3`) marcada como distribuida. FastAPI instala y verifica la `cookie` en `s1`, `s2` y `s3` de forma atómica (`dpids=[1,2,3]`). Al hacer `ping h1 -> h3`, obtenemos `100% packet loss`. Al eliminarla, la conectividad se recupera (`0% packet loss`)."*
3. **Detección de anomalías y failover:** *"Ante una ráfaga de tráfico, la pestaña **Anomalías** genera una alerta y propone una mitigación aprobable con un clic. Y si detengo el controlador primario, `controller-2` asume el rol `MASTER` manteniendo la red operativa."*

### 4. Evidencia experimental y cierre (1 min 30 s)

> *"Validamos el sistema con **19 pruebas automatizadas (`pytest`)** y tres experimentos repetibles:*
> - ***Experimento A:** `427.63 ms` (2 ops. CLI tradicional) frente a `28.94 ms` (1 op. API SDN con verificación y auditoría).*
> - ***Experimento B:** recuperación determinista en `248.13 ms` promedio (`0%` pérdida).*
> - ***Experimento C:** correlación de tráfico `iperf3` frente a contadores OVS/Prometheus con desviación de solo **0.14%** (cabeceras L2–L4).*
>
> *En conclusión, NETCONTROL demuestra que es viable construir una plataforma SDN programática, tolerante a fallos, auditable y observable en un entorno académico reproducible. Muchas gracias, quedo atento a sus preguntas."*

---

## Parte 2: Preguntas frecuentes de defensa y respuestas clave

### 1. ¿Cómo garantizan que una política multi-switch no quede a medias si falla un switch?
Por **orquestación atómica con rollback**: FastAPI instala la regla con la misma `cookie` en todos los `dpids` objetivo y luego consulta `/stats/flow/{dpid}` en cada uno. Si alguno falla la verificación, ejecuta `delete_flow_entries` en todos los switches involucrados y devuelve `HTTP 502`, sin reportar éxito parcial.

### 2. ¿Por qué usaron Ryu 4.34 y no `os-ken` u otro controlador?
En la **Etapa 0** se probó `os-ken 5.0.0` sobre Python 3.10 y se comprobó que no incluye `simple_switch_13`. Se validó **Ryu 4.34** sobre `python:3.9-slim` (`setuptools==58.2.0`, `eventlet==0.30.2`), logrando compatibilidad total con `simple_switch_13`, `ofctl_rest`, `rest_topology` y `OFPRoleRequest`.

### 3. ¿Cómo funciona el failover entre múltiples controladores?
Cada switch (`s1`, `s2`, `s3`) se conecta simultáneamente a `controller` (`MASTER`) y `controller-2` (`SLAVE`). Cuando `controller` cae, `RyuClient` conmuta automáticamente a `controller-2`, lo promueve a `MASTER` vía `POST /netcontrol/role` (`OFPRoleRequest`) y mantiene la conectividad (`0% packet loss` verificado).

### 4. ¿El detector de anomalías bloquea tráfico automáticamente?
No. Respetando el alcance definido en `docs/README.md` (sin automatización autónoma sin aprobación), el detector usa media móvil y `z-score` sobre ventanas deslizantes para alertar y **proponer** una política de mitigación (`pending_approval`), que solo se instala en OpenFlow cuando un `administrador` u `operador` la aprueba explícitamente.

### 5. ¿Cómo protegen las sesiones y permisos?
Contraseñas con **PBKDF2-HMAC-SHA256** (`100,000` iteraciones) en SQLite, tokens **JWT (`HS256`)** con rotación de `refresh_token` y revocación en `/logout`, RBAC granular (`administrador`, `operador`, `observador`) y auditoría persistente en `audit_logs`.
