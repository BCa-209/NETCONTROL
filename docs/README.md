# NETCONTROL

## Plataforma de administración, monitorización y automatización de redes mediante APIs y SDN

**Curso:** Administración de Sistemas de Comunicación de Datos\
**Versión del documento:** 1.0\
**Entorno objetivo:** Windows 11 + Docker Desktop + WSL2, sujeto a
validación de compatibilidad del laboratorio SDN.

## 1. Descripción

NETCONTROL es una plataforma académica para administrar una
infraestructura de red virtualizada desde una interfaz centralizada.
Utiliza una API REST como punto de integración entre el panel de
administración, el controlador SDN y los componentes de monitorización.

El laboratorio permitirá comparar procedimientos de gestión tradicional
con un enfoque SDN, demostrando la configuración programática de
políticas de comunicación, la consulta de estadísticas y la auditoría de
cambios.

## 2. Alcance

### Incluido

-   Despliegue reproducible de servicios mediante Docker Compose.
-   Emulación de topologías y hosts con Mininet, cuando el entorno Linux
    lo permita.
-   Switches Open vSwitch y controlador SDN compatible con OpenFlow.
-   Backend REST con FastAPI.
-   Panel web para consultar topología, dispositivos, políticas y
    eventos.
-   Aplicación de reglas de comunicación controladas.
-   Recolección de métricas y visualización.
-   Registro de operaciones administrativas.
-   Pruebas comparativas entre gestión tradicional y SDN.

### Fuera del alcance inicial

-   Gestión de equipos físicos de producción.
-   Alta disponibilidad empresarial del controlador.
-   Automatización autónoma sin aprobación del administrador.
-   Detección de intrusiones de nivel productivo.
-   Machine Learning como requisito obligatorio.
-   Multi-sitio o gestión de redes geográficamente distribuidas.

## 3. Arquitectura lógica

1.  **Presentación:** aplicación web.
2.  **API:** FastAPI, validación, autenticación y coordinación.
3.  **Control SDN:** controlador compatible con OpenFlow.
4.  **Plano de datos:** Open vSwitch dentro de la topología emulada.
5.  **Emulación:** Mininet para crear hosts, switches y enlaces.
6.  **Observabilidad:** Prometheus y Grafana, si los recursos lo
    permiten.
7.  **Persistencia:** PostgreSQL o SQLite para usuarios, políticas y
    auditoría.
8.  **Despliegue:** Docker Compose para servicios compatibles.

> Nota técnica: Docker Desktop en Windows utiliza WSL2. La
> disponibilidad de módulos del kernel, interfaces virtuales y permisos
> de red condiciona la ejecución de Mininet/Open vSwitch. Antes de
> implementar el sistema completo se debe realizar una prueba de
> compatibilidad. Si WSL2 no ofrece las capacidades necesarias, el plano
> de datos se ejecutará en una distribución Linux compatible o en una VM
> Linux única. No se debe asumir que un contenedor privilegiado resuelve
> por sí solo las limitaciones del kernel.

## 4. Restricciones del entorno

Equipo disponible:

-   Windows 11.
-   8 GB de RAM.
-   4 hilos de CPU.
-   50 GB de espacio libre.

Criterios de dimensionamiento:

-   Mantener el consumo total de Docker/WSL2 controlado, con un límite
    inicial aproximado de 4 GB de RAM.
-   Ejecutar primero una topología pequeña: un controlador, un switch y
    dos hosts.
-   Incorporar Prometheus y Grafana solo después de validar el plano de
    control.
-   Evitar ejecutar simultáneamente herramientas pesadas.
-   Utilizar imágenes ligeras y limpiar imágenes/volúmenes que no se
    necesiten.

## 5. Tecnologías propuestas

  Componente             Tecnología
  ---------------------- ---------------------------------------
  Backend                Python + FastAPI
  Frontend               React
  Controlador            Ryu o alternativa compatible validada
  Protocolo SDN          OpenFlow
  Switch virtual         Open vSwitch
  Emulación              Mininet
  Contenedores           Docker + Docker Compose
  Métricas               Prometheus
  Dashboards             Grafana
  Persistencia           PostgreSQL o SQLite
  Pruebas de API         pytest + HTTPX
  Control de versiones   Git

La selección definitiva del controlador se confirmará durante la etapa
de viabilidad técnica. Debe verificarse compatibilidad entre versión de
OpenFlow, controlador y Open vSwitch.

## 6. Entregables

-   Código fuente del backend y frontend.
-   Archivos Dockerfile y Docker Compose.
-   Definición reproducible de la topología.
-   Documentación de endpoints.
-   Casos de uso y pruebas.
-   Evidencias de experimentos.
-   Comparación tradicional vs. SDN.
-   Manual de instalación y ejecución.
-   Informe final y presentación.

## 7. Criterios generales de aceptación

El proyecto se considerará funcional cuando:

1.  El entorno pueda desplegarse siguiendo la documentación.
2.  La API consulte el estado del controlador y de la topología.
3.  Se visualicen los hosts, switches y enlaces del laboratorio.
4.  Una política autorizada pueda instalarse y verificarse en el switch.
5.  Una política pueda retirarse y el comportamiento esperado se
    restaure.
6.  Las métricas y eventos relevantes queden registrados.
7.  Las pruebas comparativas sean reproducibles y documenten sus
    condiciones.
