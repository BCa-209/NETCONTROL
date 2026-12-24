# Casos de uso de NETCONTROL

## 1. Actores

  -----------------------------------------------------------------------
  Actor                               Descripción
  ----------------------------------- -----------------------------------
  Administrador                       Gestiona la infraestructura,
                                      usuarios y políticas de red.

  Observador                          Consulta topología, estados,
                                      métricas y eventos sin modificar la
                                      red.

  Controlador SDN                     Componente externo que gestiona el
                                      plano de datos mediante OpenFlow.

  Switch virtual                      Reenvía tráfico según las reglas
                                      instaladas.

  Servicio de monitorización          Recopila y almacena métricas para
                                      su consulta.
  -----------------------------------------------------------------------

## 2. Diagrama general

``` mermaid
flowchart LR
    Admin[Administrador]
    Obs[Observador]
    API[NETCONTROL API]
    UI[Panel web]
    Ctrl[Controlador SDN]
    SW[Open vSwitch]
    Mon[Monitorización]

    Admin --> UI
    Obs --> UI
    UI --> API
    API --> Ctrl
    Ctrl <-->|OpenFlow| SW
    API --> Mon
    Mon --> API
```

## 3. Catálogo de casos de uso

  -----------------------------------------------------------------------
  ID                Caso de uso       Actor principal   Prioridad
  ----------------- ----------------- ----------------- -----------------
  CU-01             Iniciar sesión    Administrador /   Alta
                                      Observador        

  CU-02             Consultar estado  Administrador /   Alta
                    del controlador   Observador        

  CU-03             Visualizar        Administrador /   Alta
                    topología         Observador        

  CU-04             Consultar         Administrador /   Alta
                    dispositivos y    Observador        
                    enlaces                             

  CU-05             Crear política de Administrador     Alta
                    comunicación                        

  CU-06             Consultar         Administrador /   Alta
                    políticas         Observador        

  CU-07             Eliminar política Administrador     Alta

  CU-08             Verificar         Administrador /   Alta
                    conectividad      Observador        

  CU-09             Consultar         Administrador /   Media
                    métricas de red   Observador        

  CU-10             Consultar eventos Administrador     Alta
                    y auditoría                         

  CU-11             Consultar alertas Administrador /   Media
                                      Observador        

  CU-12             Ejecutar          Administrador     Alta
                    experimento                         
                    comparativo                         
  -----------------------------------------------------------------------

## 4. Especificación de casos de uso

### CU-01 --- Iniciar sesión

**Actor:** Administrador u observador.\
**Objetivo:** acceder a las funciones autorizadas.

**Precondiciones:** - El usuario existe. - El servicio de autenticación
está disponible.

**Flujo principal:** 1. El usuario abre el panel. 2. Introduce sus
credenciales. 3. El frontend envía la solicitud de autenticación. 4. El
backend valida las credenciales. 5. El backend devuelve un token de
acceso. 6. El usuario accede a las funciones permitidas por su rol.

**Flujos alternativos:** - Credenciales incorrectas: se rechaza el
acceso. - Servicio no disponible: se muestra un error sin crear una
sesión.

**Postcondición:** sesión autenticada o acceso rechazado.

### CU-02 --- Consultar estado del controlador

**Actor:** Administrador u observador.

**Precondiciones:** backend desplegado.

**Flujo principal:** 1. El usuario abre el resumen del sistema. 2. El
frontend solicita el estado a la API. 3. La API consulta el controlador.
4. La API interpreta la respuesta. 5. El panel muestra conectado,
desconectado o estado desconocido.

**Alternativa:** si el controlador no responde, se registra el evento y
se muestra el error.

**Postcondición:** estado consultado sin modificar la red.

### CU-03 --- Visualizar topología

**Actor:** Administrador u observador.

**Precondiciones:** emulador y controlador disponibles.

**Flujo principal:** 1. El usuario abre la vista de topología. 2. El
frontend solicita los datos a la API. 3. La API obtiene switches, hosts
y enlaces desde las fuentes configuradas. 4. La API normaliza la
información. 5. El frontend representa los nodos y conexiones. 6. El
usuario puede seleccionar un elemento para consultar sus detalles.

**Alternativa:** si la topología no está disponible, se muestra el
último estado conocido claramente identificado como desactualizado o un
mensaje de indisponibilidad.

**Postcondición:** topología consultada.

### CU-04 --- Consultar dispositivos y enlaces

**Actor:** Administrador u observador.

**Flujo principal:** 1. El usuario abre el inventario. 2. La API
consulta los componentes conocidos. 3. El sistema obtiene
identificadores y estados disponibles. 4. El panel presenta la
información.

**Postcondición:** inventario visible; no se modifica la configuración.

### CU-05 --- Crear política de comunicación

**Actor:** Administrador.

**Precondiciones:** - Usuario autenticado con rol administrador. -
Controlador disponible. - Switch conectado. - Origen y destino válidos.

**Datos mínimos:** - Nombre o descripción. - Origen. - Destino. -
Acción: permitir o denegar. - Prioridad. - Protocolo o criterio
adicional, si corresponde.

**Flujo principal:** 1. El administrador abre la gestión de políticas.
2. Selecciona crear política. 3. Introduce los parámetros. 4. El
frontend envía la solicitud a FastAPI. 5. FastAPI valida los datos y
permisos. 6. La API solicita al controlador la operación
correspondiente. 7. El controlador programa la regla en el switch. 8. El
backend verifica el resultado. 9. Se registra la operación. 10. El panel
informa el resultado.

**Flujos alternativos:** - Parámetros inválidos: la API rechaza la
solicitud. - Falta de permisos: se devuelve acceso denegado. -
Controlador desconectado: no se confirma la operación. - Regla no
verificable: se registra como fallida o pendiente, nunca como exitosa.

**Postcondición:** política instalada y verificada, o solicitud
rechazada/fallida.

### CU-06 --- Consultar políticas

**Actor:** Administrador u observador.

**Flujo principal:** 1. El usuario abre la lista de políticas. 2. La API
consulta el registro lógico y el estado del switch. 3. El sistema
relaciona las políticas conocidas con las reglas verificadas. 4. El
panel muestra acción, prioridad, origen, destino y estado.

**Postcondición:** políticas visibles con su estado de verificación.

### CU-07 --- Eliminar política

**Actor:** Administrador.

**Precondiciones:** política identificada y usuario autorizado.

**Flujo principal:** 1. El administrador selecciona una política. 2. El
sistema solicita confirmación. 3. La API valida permisos y existencia.
4. El controlador elimina la regla correspondiente. 5. La API verifica
el cambio. 6. Se registra la operación. 7. El panel actualiza el estado.

**Alternativa:** si la regla no puede eliminarse, se informa el error y
se conserva el registro de auditoría.

**Postcondición:** regla eliminada y verificada, o error documentado.

### CU-08 --- Verificar conectividad

**Actor:** Administrador u observador.

**Flujo principal:** 1. El usuario selecciona origen y destino. 2. El
sistema ejecuta una prueba controlada desde el host correspondiente. 3.
Se registra el resultado, latencia y pérdidas disponibles. 4. El panel
muestra el resultado.

**Postcondición:** evidencia de conectividad obtenida.

### CU-09 --- Consultar métricas de red

**Actor:** Administrador u observador.

**Precondiciones:** recolector y fuente de métricas disponibles.

**Flujo principal:** 1. El usuario selecciona un dispositivo o
intervalo. 2. El frontend solicita las métricas. 3. La API consulta el
sistema de monitorización. 4. El panel representa tráfico, paquetes,
errores u otras métricas disponibles.

**Postcondición:** métricas consultadas con su intervalo temporal.

### CU-10 --- Consultar auditoría

**Actor:** Administrador.

**Flujo principal:** 1. El administrador abre el historial. 2.
Selecciona filtros por fecha, usuario u operación. 3. La API consulta
los registros. 4. El panel muestra actor, acción, recurso, fecha y
resultado.

**Postcondición:** operaciones administrativas trazables.

### CU-11 --- Consultar alertas

**Actor:** Administrador u observador.

**Flujo principal:** 1. El usuario abre el módulo de alertas. 2. El
sistema consulta eventos y reglas de umbral. 3. Se muestran alertas
activas e históricas. 4. El usuario revisa el detalle.

**Postcondición:** alertas consultadas; el reconocimiento de una alerta
no modifica el plano de datos.

### CU-12 --- Ejecutar experimento comparativo

**Actor:** Administrador.

**Precondiciones:** topología estable y procedimiento de prueba
documentado.

**Flujo principal:** 1. El administrador selecciona un experimento. 2.
El sistema verifica el estado inicial. 3. Se ejecuta el procedimiento de
gestión tradicional. 4. Se registran tiempos y resultados. 5. Se
restablece el estado inicial. 6. Se ejecuta el procedimiento equivalente
mediante SDN. 7. Se registran tiempos y resultados. 8. Se comparan los
resultados bajo las mismas condiciones.

**Postcondición:** experimento documentado y reproducible.

## 5. Matriz de permisos

  Función                                        Administrador   Observador
  -------------------------------------------- --------------- ------------
  Consultar topología                                       Sí           Sí
  Consultar dispositivos                                    Sí           Sí
  Consultar métricas                                        Sí           Sí
  Consultar alertas                                         Sí           Sí
  Crear políticas                                           Sí           No
  Eliminar políticas                                        Sí           No
  Consultar auditoría                                       Sí           No
  Administrar usuarios                                      Sí           No
  Ejecutar experimentos que modifican la red                Sí           No

## 6. Criterios de aceptación principales

-   CU-03: la topología debe representar los elementos realmente
    detectados, no datos ficticios.
-   CU-05: una política solo se marca como aplicada después de
    verificarla en el switch.
-   CU-07: eliminar una política debe producir el cambio esperado en la
    conectividad.
-   CU-09: las métricas deben indicar fuente e intervalo temporal.
-   CU-10: las operaciones deben conservar usuario, fecha, recurso y
    resultado.
-   CU-12: la comparación debe utilizar una topología y condiciones
    iniciales equivalentes.
