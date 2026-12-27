# Guion de exposición y defensa — NETCONTROL

## Parte 1: Guion de exposición (5–7 minutos)

### 1. Apertura y planteamiento del problema (45 s)

> *"Buenos días/tardes ingeniero y compañeros. Hoy presento **NETCONTROL**, una plataforma centralizada para administrar, monitorizar y automatizar redes virtualizadas mediante APIs REST y Redes Definidas por Software (SDN).*
>
> *En la administración tradicional, aplicar una regla o auditar un cambio implica conectarse por CLI equipo por equipo, verificar manualmente si se aplicó y sin un registro centralizado de quién hizo qué. NETCONTROL resuelve esto desacoplando el plano de control del plano de datos: centraliza la gestión en una API REST segura y verifica cada cambio directamente en el switch antes de confirmarlo."*

### 2. Arquitectura y decisiones técnicas (1 min)

> *"La plataforma corre de forma reproducible en **6 contenedores Docker** sobre WSL2, consumiendo apenas **~376 MiB de RAM en total**:*
> - *En el **plano de datos**, **Mininet + Open vSwitch 2.17.12** (`s1`, `h1 10.0.0.1/24` y `h2 10.0.0.2/24`).*
> - *En el **plano de control**, **Ryu 4.34** hablando **OpenFlow 1.3**.*
> - *En el **backend**, **FastAPI** con autenticación **JWT**, control de acceso por roles (**administrador** y **observador**) y auditoría persistente en **SQLite**.*
> - *En el **frontend**, **React 18** detrás de **Nginx**.*
> - *Y en **observabilidad**, **Prometheus** recolectando métricas reales cada 5 segundos y **Grafana** con tableros de tráfico y disponibilidad."*

### 3. Demostración en vivo (2 min)

*(Referencia paso a paso en [14_presentacion_y_demo.md](14_presentacion_y_demo.md)):*

1. **Control de acceso:** *"Ingreso primero como `observer`: puedo ver topología, flujos y políticas, pero el sistema me bloquea cualquier modificación (`HTTP 403`)."*
2. **Aplicación verificada de política:** *"Ingreso como `admin` y creo una regla `deny icmp` entre `h1` y `h2`. El backend traduce la política a OpenFlow 1.3 con una `cookie` única, la envía a Ryu y consulta el switch para confirmar que está instalada antes de mostrar `Verificada`. Si hago `ping` desde `h1` a `h2`, obtenemos `100% packet loss`."*
3. **Reversión y auditoría:** *"Elimino la política desde el panel; la conectividad se recupera inmediatamente (`0% packet loss`). En la pestaña **Auditoría** queda registrado quién creó y eliminó la regla, sobre qué recurso y en qué fecha. Y en **Grafana** vemos el tráfico y estado del controlador en tiempo real."*

### 4. Evidencia experimental y cierre (1 min 30 s)

> *"Para validar objetivamente el producto ejecutamos tres experimentos repetibles:*
> - *En el **Experimento A**, aplicar y verificar una política tomó **427.63 ms** en promedio con CLI tradicional (2 operaciones manuales) frente a **28.94 ms** con la API SDN (1 operación con verificación y auditoría incluidas).*
> - *En el **Experimento B**, el bloqueo y la recuperación fueron 100% deterministas, restaurando conectividad en **248.13 ms** promedio.*
> - *En el **Experimento C**, al generar tráfico TCP con `iperf3`, los contadores reportados por Open vSwitch y Prometheus coincidieron con una desviación de apenas **0.14%** (debida a cabeceras L2–L4).*
>
> *En conclusión, NETCONTROL demuestra que es viable pasar de una gestión manual propensa a errores a una administración programática, auditable y observable con recursos mínimos. Muchas gracias, quedo atento a sus preguntas."*

---

## Parte 2: Preguntas frecuentes de defensa y respuestas clave

### 1. ¿Cómo garantizan que una política realmente se aplicó y no es un falso positivo de la UI?
Por la regla de negocio **RB-04**: cada política recibe una `cookie` determinista (`0x4E430000 + id`). Tras enviarla a Ryu (`/stats/flowentry/add`), FastAPI consulta `/stats/flow/{dpid}` en el switch; si la `cookie` no aparece, devuelve `HTTP 502` y nunca reporta éxito. Si Ryu está caído, devuelve `HTTP 503` y registra el fallo en eventos.

### 2. ¿Por qué usaron Ryu 4.34 y no `os-ken` u otro controlador?
En la **Etapa 0** se probó `os-ken 5.0.0` sobre Python 3.10 y se comprobó empíricamente que no incluye `simple_switch_13`. Se validó **Ryu 4.34** sobre `python:3.9-slim` (fijando `setuptools==58.2.0` y `eventlet==0.30.2`), logrando compatibilidad total con `simple_switch_13`, `ofctl_rest`, `rest_topology` y OpenFlow 1.3.

### 3. ¿Cómo lograron correr Mininet y Open vSwitch en Windows con Docker?
Se verificó que el kernel WSL2 (`6.6.87.1-microsoft-standard-WSL2`) incluye `openvswitch.ko`. Montando `/lib/modules:/lib/modules:ro` en un contenedor privilegiado `ubuntu:22.04`, `modprobe openvswitch` carga el módulo del plano de datos nativo. Si en otro equipo no estuviera disponible, está documentada la alternativa en VM Linux o modo `netdev`.

### 4. ¿Es justa la comparación de 427.63 ms vs. 28.94 ms en el Experimento A?
Como se documenta con rigor metodológico en el informe, en los `427.63 ms` del método tradicional influye la invocación de subprocesos `docker compose exec`. La ventaja real de SDN no es solo menor latencia, sino reducir de 2 operaciones manuales a 1 llamada atómica que incluye validación de entrada, verificación en el switch y registro en SQLite.

### 5. ¿Cómo protegen la plataforma frente a accesos no autorizados?
Contraseñas derivadas con **PBKDF2-HMAC-SHA256** (`100,000` iteraciones), tokens **JWT (`HS256`)** con expiración, separación de roles (`administrador` vs. `observador`), validación estricta con Pydantic y auditoría persistente en SQLite (`audit_logs`).

### 6. ¿Qué limitaciones tiene y cómo escalaría a producción?
Actualmente opera con 1 switch (`s1`), 1 controlador (punto único de fallo) y SQLite sin módulo de QoS. Para producción se extendería a topologías multi-switch con colas QoS (HTB), PostgreSQL para persistencia y controladores en alta disponibilidad.
