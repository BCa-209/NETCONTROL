# Roadmap de implementación de NETCONTROL

## 1. Estrategia

El desarrollo se realizará por etapas incrementales. Cada etapa debe
terminar con una evidencia verificable antes de comenzar la siguiente.

La prioridad es demostrar primero una red SDN funcional. El frontend
avanzado, la monitorización y las funciones inteligentes se incorporarán
después.

## 2. Roadmap general

  -----------------------------------------------------------------------
  Etapa                   Nombre                  Resultado
  ----------------------- ----------------------- -----------------------
  0                       Análisis y viabilidad   Arquitectura y
                                                  compatibilidad
                                                  confirmadas

  1                       Entorno de desarrollo   Docker, WSL2 y
                                                  repositorio preparados

  2                       Laboratorio de red      Topología pequeña
                                                  operativa

  3                       Controlador SDN         Comunicación OpenFlow
                                                  funcional

  4                       Backend API             Operaciones REST
                                                  integradas

  5                       Políticas de red        Reglas aplicadas y
                                                  verificadas

  6                       Frontend                Panel de administración
                                                  funcional

  7                       Observabilidad          Métricas, dashboards y
                                                  eventos

  8                       Seguridad y auditoría   Roles, permisos y
                                                  trazabilidad

  9                       Experimentos            Comparación tradicional
                                                  vs. SDN

  10                      Documentación y entrega Informe, manual y
                                                  demostración

  11                      Prometheus y Grafana    Persistencia, alertas
                          avanzados (Rec.)        en UI y métricas SLA

  12                      Autenticación y roles   Gestión dinámica de
                          avanzados (Rec.)        usuarios y refresh JWT

  13                      Detección de anomalías  Alertas estadísticas y
                          (Opc.)                  mitigación asistida

  14                      Múltiples controladores Failover OpenFlow
                          (Opc.)                  MASTER/SLAVE validado

  15                      Gestión distribuida     Topología multi-switch
                          (Opc.)                  y políticas federadas
  -----------------------------------------------------------------------

## 3. Etapa 0 --- Análisis y viabilidad técnica

### Tareas

-   [x] Confirmar alcance y funcionalidades obligatorias.
-   [x] Verificar Docker Desktop y WSL2 en Windows 11.
-   [x] Comprobar disponibilidad de las capacidades de red requeridas.
-   [x] Validar compatibilidad entre Mininet, Open vSwitch, controlador
    y OpenFlow.
-   [x] Elegir versión del controlador.
-   [x] Definir una topología mínima.
-   [x] Estimar consumo de RAM, CPU y almacenamiento.
-   [x] Documentar limitaciones y alternativa de ejecución Linux si WSL2
    no es suficiente.

### Prueba de salida

Debe existir una decisión técnica documentada sobre dónde se ejecutarán
Mininet y Open vSwitch. No se continúa suponiendo que Docker Desktop
permite todas las operaciones de red necesarias.

## 4. Etapa 1 --- Preparación del entorno

### Tareas

-   [x] Instalar Docker Desktop.
-   [x] Habilitar el backend WSL2.
-   [x] Instalar o preparar una distribución Ubuntu para desarrollo.
-   [x] Instalar Git.
-   [x] Crear el repositorio NETCONTROL.
-   [x] Definir estructura de directorios.
-   [x] Crear archivo de configuración de recursos.
-   [x] Crear un Docker Compose inicial para servicios independientes.
-   [x] Configurar variables de entorno.
-   [x] Documentar comandos de inicio y apagado.

### Prueba de salida

-   Docker ejecuta un contenedor de prueba.
-   Docker Compose inicia y detiene un servicio.
-   El repositorio contiene la estructura inicial.
-   Los límites de recursos están documentados.

## 5. Etapa 2 --- Laboratorio de red

### Topología inicial

Empezar con:

-   Un controlador SDN.
-   Un switch Open vSwitch.
-   Dos hosts.
-   Un enlace de control.
-   Dos enlaces de datos.
-   Una red aislada para pruebas.

### Tareas

-   [x] Crear la topología en Mininet.
-   [x] Iniciar Open vSwitch.
-   [x] Asignar direcciones IP a los hosts.
-   [x] Verificar interfaces y enlaces.
-   [x] Probar conectividad inicial.
-   [x] Guardar la definición de topología.
-   [x] Crear un procedimiento para reconstruir el laboratorio.

### Prueba de salida

Los dos hosts pueden comunicarse a través del switch en las condiciones
definidas. Se conserva evidencia de la topología y de las pruebas.

## 6. Etapa 3 --- Integración del controlador SDN

### Tareas

-   [x] Desplegar Ryu o el controlador seleccionado.
-   [x] Configurar la versión compatible de OpenFlow.
-   [x] Conectar Open vSwitch con el controlador.
-   [x] Verificar el establecimiento de la conexión.
-   [x] Consultar switches conectados.
-   [x] Consultar estadísticas disponibles.
-   [x] Implementar una aplicación/controlador mínimo de prueba.
-   [x] Registrar errores de conexión.

### Prueba de salida

El controlador reconoce el switch y puede consultar información del
plano de datos.

## 7. Etapa 4 --- Backend REST con FastAPI

### Tareas

-   [x] Crear proyecto FastAPI.
-   [x] Definir configuración mediante variables de entorno.
-   [x] Implementar manejo uniforme de errores.
-   [x] Crear módulo de integración con el controlador.
-   [x] Implementar consulta de estado del controlador.
-   [x] Implementar consulta de topología.
-   [x] Implementar consulta de dispositivos.
-   [x] Documentar endpoints con OpenAPI.
-   [x] Crear pruebas unitarias.
-   [x] Crear pruebas de integración.

### Endpoints iniciales sugeridos

  Método   Endpoint                      Propósito
  -------- ----------------------------- ------------------------
  GET      `/api/v1/health`              Estado del backend
  GET      `/api/v1/controller/status`   Estado del controlador
  GET      `/api/v1/topology`            Topología
  GET      `/api/v1/nodes`               Dispositivos
  GET      `/api/v1/flows`               Reglas conocidas
  GET      `/api/v1/events`              Eventos

### Prueba de salida

La API devuelve datos reales del laboratorio y diferencia errores de
indisponibilidad de respuestas válidas.

## 8. Etapa 5 --- Gestión de políticas

### Tareas

-   [x] Definir el modelo de política.
-   [x] Validar origen, destino, acción y prioridad.
-   [x] Implementar creación de política.
-   [x] Traducir la política a la operación compatible del controlador.
-   [x] Verificar que la regla esté instalada.
-   [x] Implementar consulta de reglas.
-   [x] Implementar eliminación de política.
-   [x] Verificar la eliminación.
-   [x] Registrar resultados.
-   [x] Definir procedimiento de restauración del estado inicial.

### Prueba de salida

Una política de prueba cambia la conectividad de forma verificable. Al
eliminarla o revertirla, se recupera el comportamiento esperado.

## 9. Etapa 6 --- Frontend

### Tareas

-   [x] Crear aplicación React.
-   [x] Implementar autenticación visual.
-   [x] Crear dashboard general.
-   [x] Mostrar estado del controlador.
-   [x] Representar topología.
-   [x] Crear inventario de dispositivos.
-   [x] Crear módulo de políticas.
-   [x] Mostrar resultados y errores de operaciones.
-   [x] Crear vista de eventos.
-   [x] Implementar actualización periódica o mecanismo de actualización
    en tiempo real.

### Prueba de salida

El administrador puede consultar la topología y gestionar una política
desde el panel sin ejecutar comandos manualmente.

## 10. Etapa 7 --- Observabilidad

### Tareas

-   [x] Seleccionar métricas disponibles.
-   [x] Implementar recolección desde fuentes verificables.
-   [x] Desplegar Prometheus.
-   [x] Configurar objetivos de recolección.
-   [x] Desplegar Grafana.
-   [x] Crear dashboard de tráfico.
-   [x] Crear dashboard de disponibilidad.
-   [x] Registrar eventos de desconexión.
-   [x] Definir umbrales de alerta.
-   [x] Documentar intervalos y fuentes de las métricas.

### Prueba de salida

Se visualizan métricas reales con marcas de tiempo y fuente
identificable.

## 11. Etapa 8 --- Seguridad y auditoría

### Tareas

-   [x] Implementar autenticación.
-   [x] Implementar roles administrador y observador.
-   [x] Proteger operaciones de modificación.
-   [x] Validar entradas de políticas.
-   [x] Registrar usuario y resultado de cada cambio.
-   [x] Evitar exponer credenciales en el repositorio.
-   [x] Configurar secretos mediante variables de entorno.
-   [x] Probar accesos autorizados y rechazados.

### Prueba de salida

Un observador puede consultar, pero no modificar políticas. Las
operaciones administrativas quedan registradas.

## 12. Etapa 9 --- Experimentos y evaluación

### Experimentos mínimos

-   [x] Experimento A: configuración de política
-   [x] Experimento B: bloqueo y recuperación
-   [x] Experimento C: monitorización

**Experimento A: configuración de política** - Establecer conectividad
inicial. - Aplicar una política mediante el método tradicional. - Medir
tiempo y verificar resultado. - Restaurar estado inicial. - Aplicar
política mediante SDN. - Medir tiempo y verificar resultado.

**Experimento B: bloqueo y recuperación** - Medir conectividad
inicial. - Bloquear el flujo de prueba. - Verificar el comportamiento. -
Retirar la política. - Medir el tiempo de recuperación.

**Experimento C: monitorización** - Generar tráfico de prueba
controlado. - Registrar métricas. - Comparar los valores observados con
la actividad generada.

### Variables a registrar

-   Tiempo de configuración.
-   Tiempo de aplicación.
-   Tiempo de recuperación.
-   Latencia.
-   Pérdida de paquetes.
-   Throughput.
-   Número de operaciones manuales.
-   Resultado de cada prueba.

### Reglas metodológicas

-   Mantener la misma topología y condiciones iniciales.
-   Repetir cada prueba varias veces.
-   Registrar versiones y configuración.
-   Separar resultados medidos de interpretaciones.
-   No afirmar que SDN es superior en todos los indicadores sin
    evidencia.

### Prueba de salida

Informe de resultados con tablas, gráficos, metodología y conclusiones
sustentadas.

## 13. Etapa 10 --- Documentación y entrega

### Tareas

-   [x] Documentar arquitectura física y lógica.
-   [x] Documentar topología y direccionamiento.
-   [x] Documentar instalación.
-   [x] Documentar variables de entorno.
-   [x] Documentar endpoints.
-   [x] Documentar casos de uso.
-   [x] Incorporar diagramas.
-   [x] Adjuntar evidencias de pruebas.
-   [x] Preparar manual de usuario.
-   [x] Preparar presentación.
-   [ ] Grabar demostración.
-   [x] Verificar que otra persona pueda reproducir el laboratorio.

### Prueba de salida

Un evaluador puede desplegar el laboratorio y repetir los experimentos
utilizando la documentación.

## 13.1. Ampliaciones recomendadas

### Etapa 11 --- Prometheus y Grafana avanzados

#### Tareas

-   [x] Configurar almacenamiento persistente para Prometheus (TSDB en
    volumen Docker) y Grafana (dashboards y preferencias).
-   [x] Incorporar métricas por flujo OpenFlow, latencia de la API REST
    y tasa de `Packet-In` del controlador.
-   [x] Integrar webhooks de Alertmanager hacia FastAPI para reflejar
    alertas de Prometheus directamente en el panel web.
-   [x] Añadir paneles de SLA y disponibilidad histórica en Grafana.
-   [x] Validar persistencia de métricas tras reinicio de contenedores.

#### Prueba de salida

Las métricas y alertas persisten tras reiniciar los servicios y las
alertas disparadas por Prometheus aparecen en el módulo de eventos de
NETCONTROL.

### Etapa 12 --- Autenticación y roles avanzados

#### Tareas

-   [x] Migrar el directorio de usuarios a base de datos persistente
    (SQLite o PostgreSQL) con gestión CRUD desde API.
-   [x] Implementar flujo de `refresh token` y revocación de sesiones.
-   [x] Añadir interfaz de administración de usuarios y cambio de
    contraseñas para el rol `administrador`.
-   [x] Incorporar roles granulares o permisos por operación (ej.
    operador de red vs. auditor de solo lectura).
-   [x] Ampliar pruebas automatizadas de ciclo de vida de usuarios y
    expiración de tokens.

#### Prueba de salida

Un administrador puede crear, deshabilitar y cambiar roles de usuarios
desde el panel sin reiniciar el backend, quedando cada cambio auditado.

## 13.2. Ampliaciones opcionales

### Etapa 13 --- Detección de anomalías

#### Tareas

-   [x] Recolectar series temporales de tráfico (bytes/s, paquetes/s,
    `Packet-In`/s y descartes) en ventanas deslizantes.
-   [x] Implementar detector estadístico de anomalías (media móvil /
    z-score o detección de escaneos y ráfagas inusuales).
-   [x] Generar eventos y alertas clasificadas por severidad en
    `/api/v1/events`.
-   [x] Proponer reglas de mitigación sugeridas para aprobación manual
    del administrador (sin bloqueo autónomo no autorizado).
-   [x] Probar el detector con tráfico anómalo controlado (`iperf3` /
    ráfagas ICMP) sin afectar el plano de datos normal.

#### Prueba de salida

Ante tráfico anómalo controlado, el sistema genera una alerta
identificable con marca temporal y propone una política de mitigación
aprobable por el administrador.

### Etapa 14 --- Múltiples controladores

#### Tareas

-   [x] Desplegar una segunda instancia del controlador Ryu en Docker
    Compose (`controller-1` y `controller-2`).
-   [x] Configurar Open vSwitch para conectarse simultáneamente a ambos
    controladores (`ovs-vsctl set-controller`).
-   [x] Implementar negociación de roles OpenFlow 1.3 (`MASTER`,
    `SLAVE`, `EQUAL`) entre controladores.
-   [x] Sincronizar estado lógico de políticas entre ambos controladores.
-   [x] Ejecutar prueba de fallo (*failover*) deteniendo el controlador
    primario y midiendo el tiempo de recuperación.

#### Prueba de salida

Al detener el controlador primario, el controlador secundario asume el
rol `MASTER` y los hosts mantienen conectividad verificable.

### Etapa 15 --- Gestión distribuida

#### Tareas

-   [ ] Ampliar la topología Mininet a múltiples switches OVS
    interconectados (ej. `s1`---`s2`---`s3`) y hosts distribuidos.
-   [ ] Adaptar el backend FastAPI para orquestar políticas transversales
    en múltiples `dpid` en una sola operación atómica.
-   [ ] Representar enlaces inter-switch y rutas activas en el diagrama
    SVG del frontend React.
-   [ ] Incorporar verificación distribuida en todos los switches
    involucrados antes de confirmar una política.
-   [ ] Documentar pruebas de conectividad y reversión en topología
    multi-switch.

#### Prueba de salida

Una política aplicada desde el panel se instala y verifica de forma
coordinada en múltiples switches OVS, y su reversión restaura la
conectividad extremo a extremo.

## 14. Orden de implementación recomendado

No desarrollar todos los módulos simultáneamente. El orden crítico es:

1.  Compatibilidad del entorno.
2.  Topología Mininet/Open vSwitch.
3.  Controlador y OpenFlow.
4.  FastAPI conectado al controlador.
5.  Aplicación y verificación de políticas.
6.  Frontend.
7.  Monitorización.
8.  Seguridad y auditoría.
9.  Experimentos.
10. Documentación final.
11. Prometheus y Grafana avanzados (ampliación recomendada).
12. Autenticación y roles avanzados (ampliación recomendada).
13. Detección de anomalías (ampliación opcional).
14. Múltiples controladores (ampliación opcional).
15. Gestión distribuida (ampliación opcional).

## 15. Priorización por alcance

### Obligatorio para una primera versión funcional

-   Laboratorio de red reproducible.
-   Controlador SDN.
-   Open vSwitch y OpenFlow.
-   FastAPI.
-   Consulta de topología.
-   Creación y eliminación verificable de políticas.
-   Pruebas de conectividad.

### Ampliación recomendada

-   Frontend React.
-   Prometheus y Grafana.
-   Autenticación y roles.
-   Auditoría.
-   QoS.

### Ampliación opcional

-   Detección de anomalías.
-   Machine Learning.
-   Alta disponibilidad.
-   Múltiples controladores.
-   Gestión distribuida.

## 16. Hitos de control

  Hito   Condición para aprobar
  ------ ---------------------------------------
  H1     Entorno de ejecución validado
  H2     Hosts conectados mediante OVS
  H3     Controlador conectado por OpenFlow
  H4     API consulta datos reales
  H5     Política aplicada y verificada
  H6     Panel administra la política
  H7     Métricas visibles
  H8     Experimentos comparativos completados
  H9     Documentación reproducible
  H10    Prometheus/Grafana persistentes y alertas en UI
  H11    Gestión dinámica de usuarios y refresh JWT
  H12    Detección de anomalías validada con tráfico controlado
  H13    Failover entre múltiples controladores OpenFlow
  H14    Orquestación distribuida en topología multi-switch

## 17. Riesgos y mitigaciones

  -----------------------------------------------------------------------
  Riesgo                  Impacto                 Mitigación
  ----------------------- ----------------------- -----------------------
  Limitaciones de red de  Alto                    Validar antes de
  WSL2                                            desarrollar; usar Linux
                                                  compatible si es
                                                  necesario

  Incompatibilidad de     Alto                    Fijar y documentar
  versiones OpenFlow                              versiones compatibles

  Consumo excesivo de RAM Alto                    Topología mínima y
                                                  servicios opcionales

  API del controlador     Medio                   Crear adaptador propio
  insuficiente                                    y probar operaciones
                                                  tempranamente

  Métricas incompletas    Medio                   Definir fuentes e
                                                  indicadores antes de
                                                  crear dashboards

  Resultados no           Alto                    Automatizar pruebas y
  reproducibles                                   registrar configuración

  Reglas que dejan el     Medio                   Mantener acceso de
  laboratorio inaccesible                         administración separado
                                                  y procedimiento de
                                                  reversión
  -----------------------------------------------------------------------

## 18. Definición de terminado

Una funcionalidad se considera terminada cuando:

-   Está implementada y documentada.
-   Tiene pruebas relevantes.
-   Maneja errores.
-   No informa éxito sin verificación.
-   Respeta los permisos definidos.
-   Puede demostrarse en el laboratorio.
-   Sus cambios son reproducibles.
