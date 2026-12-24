# Objetivos y requerimientos de NETCONTROL

## 1. Objetivo general

Desarrollar una plataforma centralizada para la administración,
monitorización y automatización de una red virtualizada mediante APIs
REST y tecnologías SDN, que permita gestionar políticas de comunicación,
observar el comportamiento de la infraestructura y comparar
experimentalmente la gestión tradicional con la gestión definida por
software.

## 2. Objetivos específicos

1.  Diseñar una arquitectura de laboratorio reproducible con Docker,
    Mininet y Open vSwitch, condicionada a la compatibilidad del entorno
    Linux.
2.  Implementar un backend REST con FastAPI que centralice las
    operaciones de administración.
3.  Integrar un controlador SDN mediante una interfaz programática y el
    protocolo OpenFlow.
4.  Representar gráficamente la topología, los dispositivos y sus
    estados.
5.  Permitir la creación, consulta y eliminación controlada de políticas
    de comunicación.
6.  Recopilar métricas de tráfico y disponibilidad para analizar el
    comportamiento de la red.
7.  Incorporar autenticación, autorización y auditoría de las
    operaciones administrativas.
8.  Diseñar experimentos que comparen el procedimiento tradicional con
    el enfoque SDN mediante indicadores medibles.
9.  Documentar la instalación, configuración, pruebas y limitaciones del
    laboratorio.

## 3. Requerimientos funcionales

  -----------------------------------------------------------------------
  ID                      Requerimiento           Prioridad
  ----------------------- ----------------------- -----------------------
  RF-01                   El sistema debe         Alta
                          permitir iniciar sesión 
                          de forma autenticada.   

  RF-02                   El sistema debe         Media
                          diferenciar al menos    
                          los roles administrador 
                          y observador.           

  RF-03                   La API debe consultar   Alta
                          el estado del           
                          controlador SDN.        

  RF-04                   La API debe obtener la  Alta
                          topología disponible    
                          del laboratorio.        

  RF-05                   El panel debe           Alta
                          representar hosts,      
                          switches y enlaces.     

  RF-06                   El sistema debe mostrar Alta
                          el estado de los        
                          dispositivos y enlaces  
                          cuando la fuente lo     
                          proporcione.            

  RF-07                   El administrador debe   Alta
                          poder crear una         
                          política de             
                          comunicación.           

  RF-08                   El administrador debe   Alta
                          poder consultar las     
                          políticas instaladas.   

  RF-09                   El administrador debe   Alta
                          poder eliminar una      
                          política previamente    
                          creada.                 

  RF-10                   El sistema debe         Alta
                          verificar el resultado  
                          de la operación en el   
                          plano de datos.         

  RF-11                   El sistema debe         Media
                          recopilar estadísticas  
                          disponibles de los      
                          switches.               

  RF-12                   El panel debe mostrar   Media
                          métricas históricas y/o 
                          recientes.              

  RF-13                   El sistema debe         Alta
                          registrar las           
                          operaciones             
                          administrativas.        

  RF-14                   El sistema debe generar Media
                          eventos ante fallos de  
                          comunicación con el     
                          controlador.            

  RF-15                   El sistema debe         Alta
                          documentar y ejecutar   
                          pruebas comparativas    
                          tradicional vs. SDN.    

  RF-16                   El sistema debe         Media
                          permitir consultar la   
                          documentación de la API 
                          mediante                
                          OpenAPI/Swagger.        
  -----------------------------------------------------------------------

## 4. Requerimientos no funcionales

  -----------------------------------------------------------------------
  ID                      Requerimiento           Criterio
  ----------------------- ----------------------- -----------------------
  RNF-01                  Reproducibilidad        El laboratorio debe
                                                  desplegarse mediante
                                                  instrucciones y
                                                  archivos versionados.

  RNF-02                  Rendimiento             Las consultas del panel
                                                  deben ser razonables
                                                  para una topología
                                                  pequeña.

  RNF-03                  Seguridad               Las operaciones que
                                                  modifican la red
                                                  requieren autenticación
                                                  y autorización.

  RNF-04                  Trazabilidad            Toda modificación
                                                  administrativa debe
                                                  generar un registro.

  RNF-05                  Mantenibilidad          Backend, frontend,
                                                  controlador y
                                                  configuración de
                                                  laboratorio deben estar
                                                  separados.

  RNF-06                  Portabilidad            Las dependencias y
                                                  versiones deben quedar
                                                  documentadas.

  RNF-07                  Uso eficiente de        El laboratorio debe
                          recursos                funcionar dentro de los
                                                  límites de hardware
                                                  disponibles o declarar
                                                  un modo reducido.

  RNF-08                  Integridad              Los errores del
                                                  controlador no deben
                                                  reportarse como
                                                  operaciones exitosas.

  RNF-09                  Usabilidad              La interfaz debe
                                                  mostrar mensajes
                                                  comprensibles y estados
                                                  de operación.

  RNF-10                  Recuperación            Debe existir un
                                                  procedimiento
                                                  documentado para
                                                  reiniciar y reconstruir
                                                  la topología.
  -----------------------------------------------------------------------

## 5. Reglas de negocio

-   RB-01: solo usuarios con rol administrador pueden crear o eliminar
    políticas.
-   RB-02: una política debe incluir origen, destino, acción y
    prioridad.
-   RB-03: el sistema debe validar los parámetros antes de enviarlos al
    controlador.
-   RB-04: una política se considera aplicada únicamente después de
    verificar su instalación en el plano de datos.
-   RB-05: cada cambio debe registrar usuario, fecha, operación, recurso
    y resultado.
-   RB-06: ante pérdida de conexión con el controlador, la API debe
    informar el fallo y no confirmar la operación.
-   RB-07: las pruebas deben ejecutarse en una topología aislada y
    autorizada.
-   RB-08: las reglas de prueba deben tener un procedimiento de
    reversión para recuperar el estado inicial.

## 6. Requerimientos de integración

-   FastAPI debe comunicarse con el controlador mediante una interfaz
    documentada.
-   El controlador debe comunicarse con Open vSwitch mediante una
    versión compatible de OpenFlow.
-   El colector de métricas debe utilizar fuentes verificables, por
    ejemplo estadísticas del switch o herramientas de sistema.
-   Prometheus debe recolectar métricas de servicios/exportadores
    configurados.
-   Grafana debe consultar las fuentes de métricas sin convertirse en el
    mecanismo de control de red.
-   La base de datos debe almacenar usuarios, políticas lógicas, eventos
    y auditoría; el estado operativo del switch debe consultarse en el
    plano de datos.

## 7. Requerimientos de prueba

-   Pruebas unitarias de validación de políticas y servicios.
-   Pruebas de integración entre FastAPI y el controlador.
-   Pruebas de instalación y eliminación de reglas.
-   Pruebas de conectividad antes, durante y después de aplicar una
    política.
-   Pruebas de fallo del controlador.
-   Pruebas de autorización por roles.
-   Pruebas de carga moderada y medición de latencia, si los recursos lo
    permiten.
-   Experimentos comparativos con condiciones iniciales equivalentes.

## 8. Indicadores de evaluación

  -----------------------------------------------------------------------
  Indicador                           Método
  ----------------------------------- -----------------------------------
  Tiempo de aplicación de política    Medir desde solicitud hasta
                                      confirmación verificable

  Tiempo de recuperación              Medir desde la reversión hasta
                                      recuperar conectividad

  Latencia de red                     Medir con herramienta de
                                      diagnóstico en condiciones
                                      controladas

  Pérdida de paquetes                 Enviar una cantidad definida de
                                      paquetes y registrar pérdidas

  Throughput                          Medir transferencia en un intervalo
                                      definido

  Disponibilidad de componentes       Registrar sondeos exitosos y
                                      fallidos

  Trazabilidad                        Verificar que cada cambio tenga
                                      evento de auditoría
  -----------------------------------------------------------------------

No se deben presentar valores esperados como resultados. Los resultados
se obtendrán mediante experimentos repetibles y se acompañarán de la
configuración utilizada.
