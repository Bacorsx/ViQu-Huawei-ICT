# 03 · Plan de pruebas

Parte de la [documentación de ingeniería de software](../INGENIERIA_SOFTWARE.md) de ViQu-Huawei. Los resultados de la última
corrida están en [04_RESULTADOS_PRUEBAS.md](04_RESULTADOS_PRUEBAS.md).

## 1. Objetivo

Comprobar que ViQu-Huawei cumple los requisitos de [01_REQUISITOS.md](01_REQUISITOS.md) y que un cambio no rompe lo que ya
funcionaba. La prioridad es la capa que decide la alerta: trama, ingesta, Kalman, reglas, pérdida de señal y registro firmado.
Luego, el pronóstico de borde y su validación, que son el aporte de la versión para la competencia.

## 2. Alcance

| Se prueba | No se prueba todavía |
|---|---|
| Lógica de campo en Python (trama, ingesta, capa crítica, pérdida de señal, reenvío, respaldo satelital) | Hardware físico: sensores, radio LoRa real, consumo y autonomía |
| Modelo de borde: inferencia en CPU y numpy, explicación, entrenamiento con scikit-learn y validación anidada | Inferencia en una NPU Ascend (no hay placa) |
| IoTDA, sombra y caché, sin conexión real (cliente simulado) | Conexión real a Huawei Cloud (no hay cuenta) |
| Perfiles de sitio, maqueta virtual y variables de sitio | Maqueta física con agua |
| Servidor: carga, Plata, Oro, modelo, contrato, seguridad, gestión | Carga con muchos usuarios simultáneos |
| Simulación: modos, control de la corrida y velocidad | Publicación real por túnel (no hay cuenta) |
| Fixtures de la demo contra el contrato | Componentes React con pruebas unitarias propias |
| Compatibilidad de la trama C++ ↔ Python (si el firmware está compilado) | Usabilidad con usuarios finales del COGRID |

## 3. Niveles de prueba

| Nivel | Qué cubre | Cómo |
|---|---|---|
| Unitario | Una función o clase aislada: `codificar`, `KalmanNivel.paso`, `reglas.evaluar`, `gumbel` | `pytest`, sin red ni base |
| Integración | Varias piezas juntas: gateway → central → PostgreSQL, Medallón incremental, mTLS de extremo a extremo | `pytest` contra la base `viqu_huawei_prueba` y un servidor HTTPS local |
| Contrato | Cada respuesta de `/api/v1` y cada fixture de la demo se valida contra su modelo Pydantic | `test_api_v1`, `test_fixtures_contrato` |
| Sistema | Corridas completas de la simulación: tormenta y catástrofe a alta velocidad | `python -m herramientas.probar_corrida` |
| Interfaz | Las vistas por rol, la pantalla del gateway, la feria, el pitch, el inglés y el tema claro se abren y muestran datos | Capturas con Chrome sin interfaz por CDP |
| Tipos | El frontend compila contra los tipos generados del contrato | `npm run build` (`tsc --noEmit`) |
| Firmware | Parser de sensores y trama en C++ | `firmware/pruebas/` compilado con CMake en Linux |
| Regresión | Toda la batería antes de cada commit de etapa | `pytest pruebas -q` |

## 4. Entorno

| Elemento | Valor |
|---|---|
| Base de datos | PostgreSQL 17, base `viqu_huawei_prueba` (`credenciales.json` → `postgres.url_prueba`). Nunca la de operación `viqu_huawei` |
| Python | Entorno en `%LOCALAPPDATA%\ViQu-Huawei\venv` (unión `.venv`) |
| Comando | `.venv\Scripts\python -m pytest pruebas -q` desde `ViQu-Huawei/` |
| Datos | Generados por cada prueba o tomados de `paquete/` (incluido el parquet de entrenamiento del borde); sin acceso a Internet ni a Huawei Cloud |
| Preparación | `pruebas/conftest.py` apunta la configuración a la base de prueba y a carpetas temporales |

Las pruebas que necesitan la base se omiten solas si no hay PostgreSQL. La de compatibilidad con el firmware se omite
si no existe `firmware/build/prueba_telemetria`.

## 5. Casos de prueba por módulo

40 archivos y 244 funciones de prueba, que `pytest` expande a 294 casos porque algunas son paramétricas
(`test_telemetria`, `test_almacen_pg`, `test_fixtures_contrato`, `test_monitoreo` y `test_permisos_roles`).

### 5.1 Campo

| Archivo | Funciones | Qué comprueba |
|---|---|---|
| `test_telemetria.py` | 11 | Ida y vuelta de la trama, campos sin dato, tamaño en el aire, rechazo de bytes alterados, de otra clave y de flags reservados, topes, vector cruzado con el firmware y tramas críticas con prueba de entrega |
| `test_ingesta.py` | 6 | Orden, copia de la malla, repetición de una trama vieja, trama desordenada reciente, `seq` tras reiniciar y hora del futuro |
| `test_kalman.py` | 8 | Salto con y sin respaldo, ráfaga de ecos, eco aislado, sentidos opuestos y frente de aluvión con vibración |
| `test_reglas.py` | 4 | Semáforo con geófono, cable de ruptura y dato faltante (gris) |
| `test_coherencia.py` | 4 | «ROJO sin confirmar» y sus tres formas de confirmarse |
| `test_reenvio.py` | 4 | Cola persistente y cursor, línea a medio escribir, reintento con la central caída y mTLS 1.3 con huella fijada |
| `test_red_lora.py` | 8 | Presupuesto de enlace, pérdida por terreno, planificador de repetidores, sensor sin cobertura, mensaje satelital de 340 B |
| `test_aprovisionar.py` | 3 | Registro, validación y paquete de firmware de un nodo |
| `test_normativa.py` | 5 | Potencia y antena SUBTEL, registro encadenado y mensaje que no ordena evacuar |
| `test_vigilancia_silencio.py` | 7 | Pérdida de señal: mantención sin riesgo, rojo sin confirmar con lluvia, confirmado por el vecino o por el pronóstico de borde, repetidor callado, señal recuperada y modo rápido |
| `test_terreno.py` | 8 | Herramientas de banco y terreno: radar, contraste con regla, enlace (PDR y margen), autonomía, geófono, humedad, umbrales del sitio y semáforo LED |

### 5.2 Servidor

| Archivo | Funciones | Qué comprueba |
|---|---|---|
| `test_almacen_pg.py` | 3 | Lectura que rechaza escrituras, nombre de tabla validado y tipos conservados |
| `test_central_pg.py` | 3 | Migración y carga idempotente, alertas solo con cadena válida y recepción de lotes |
| `test_en_vivo.py` | 4 | Rutas de respaldo de la malla y Medallón incremental |
| `test_oro_robusto.py` | 3 | `None` y `NaN` no tumban el estado, base vacía da gris, alerta desconocida |
| `test_api_v1.py` | 6 | Contexto y territorio, estado liviano y coherente, tiempo de llegada solo aguas abajo, perfil, series y capas, operación y analista, sesión firmada y roles |
| `test_seguridad.py` | 10 | Local frente a remoto, cabecera falsificada, rutas solo locales, token revocado, bloqueo, modo prototipo desde afuera, claves de API, límite y salida CSV o JSON |
| `test_umbral_alerta.py` | 4 | Reglas de elección del umbral de la alerta roja |
| `test_validacion.py` | 3 | KGE, AUC contrastada con scikit-learn y criterios del informe |
| `test_registro_modelos.py` | 7 | Versión vigente firmada, candidata si empeora, promoción y vuelta atrás, detección de alteraciones |
| `test_historico.py` | 12 | Tormentas, eventos regionales, Gumbel, máximos anuales, etiquetas, umbrales, entrenamiento por evento y representatividad de la lluvia |
| `test_desfase.py` | 6 | Tiempos de concentración, desfase de la crecida entre sensores y una sola celeridad |
| `test_isoterma_operativa.py` | 8 | Isoterma del umbral regional: pronosticada, conservadora, vencida, fija, y cómo la central la baja al gateway |
| `test_dga.py` | 5 | Lector de planillas de caudal y análisis de crecidas |
| `test_gestion.py` | 5 | Horizontes, partes y nodos editables, valores inválidos y beneficio |
| `test_costos.py` | 3 | Lista de materiales, proyección por fase y escalamiento |
| `test_hidro_fases.py` | 10 | Red hidrográfica, fases, cliente privado, acta firmada y reanálisis |
| `test_credenciales.py` | 7 | Lectura de claves, plantilla sin completar, estado sin mostrar la clave y descarga sin clave |
| `test_tesista_velocidad.py` | 3 | Rol Tesista en contrato y permisos, y control de velocidad |
| `test_permisos_roles.py` | 10 | Matriz de vistas por rol: tesista en solo lectura, cada rol en su área, Gestión solo Jefatura y Tesista, la misma matriz en servidor y frontend, ingreso con usuarios |
| `test_monitoreo.py` | 11 | Monitoreo y análisis: simulación en vivo para Analista y Tesista y el resto solo Tesista, decodificador (vector del manual, MAC válido y alterado, entradas inválidas), manuales, topología, forma del estado en vivo y camino del dato completo con su salud |

### 5.3 Simulación y demo

| Archivo | Funciones | Qué comprueba |
|---|---|---|
| `test_simulacion_modos.py` | 8 | Terreno, suelo saturado, continuar una corrida, catástrofes con fuente, clima 1:1 y mover la historia |
| `test_control_vivo.py` | 7 | Escritura atómica con lectores concurrentes, estado parcial, PID reciclado y candado de inicio |
| `test_fin_historia.py` | 1 | El fin de la historia sale del paquete |
| `test_fixtures_contrato.py` | 2 | Las fixtures de la demo cumplen el contrato |

### 5.4 Borde y Huawei

| Archivo | Funciones | Qué comprueba |
|---|---|---|
| `test_huawei.py` | 10 | Umbral F-beta, isoterma, umbral regional en el semáforo, ida y vuelta del perceptrón en numpy, pronosticador en la capa crítica, entrenamiento con scikit-learn, credenciales y carga de IoTDA, sin IoTDA configurado no se publica, completitud de los gradientes integrados y explicación en el borde |
| `test_borde_anidada.py` | 4 | Validación anidada: umbral interno sin rojo, crecidas repartidas entre pliegues, no entrena con el pliegue que mide, corrida de punta a punta |
| `test_iotda_sombra.py` | 4 | Propiedades deseadas desde `properties/set` y la sombra, respuesta al set, validación antes de aplicar y caché Redis compartida |
| `test_perfiles_maqueta.py` | 12 | Perfiles y escalas, la quebrada da lo mismo que sin perfil, la maqueta en unidades de la quebrada, calibración, física de la poza, guion de la demo, pantalla del gateway y semáforo por USB |
| `test_sitio.py` | 4 | Variables de sitio válidas, errores detectados, regla regional apagada sin umbral y crecida sin lluvia solo en sitios glaciares |

### 5.5 Pruebas de sistema e interfaz (manuales)

| Caso | Procedimiento | Resultado esperado |
|---|---|---|
| PS-01 Corrida de tormenta | Iniciador → escenario «tormenta» a ×60 | El servidor muestra el dato como fresco y las vistas cambian de severidad |
| PS-02 Catástrofe a alta velocidad | `python -m herramientas.probar_corrida` | Termina sin errores en la consola ni en `/estado` |
| PS-03 Corte del 4G | Iniciador → «Cortar 4G» durante una corrida | La troncal pasa a Iridium y la cola crece; al reponer, se vacía |
| PS-04 Vistas por rol | Abrir las 5 vistas, la pantalla del gateway, la feria y el tema claro; capturar por CDP | Todas cargan con datos y sin errores de consola |
| PS-05 Cierre del iniciador | Cerrar la ventana con una corrida activa | El servidor sigue; no quedan procesos huérfanos al apagar |
| PS-06 Puertos | `python -m lanzador.verificar` | «Puertos de ViQu solo en este equipo» en verde |
| PS-07 Demo sin servidor | Abrir `frontend/dist/index.html` como archivo | Franja «DEMO» y 3 escenarios reproducibles |
| PS-08 Instalación desde un clon | Clonar la rama `ViQu-Huawei-competencia` y ejecutar `Instalar ViQu-Huawei.cmd` / `./instalar_huawei.sh` | Python, librerías, base, historia, modelo y modelo de borde listos; `pytest` y todas las vistas funcionan |
| PS-09 Pitch e inglés | Modo feria → «Pitch 5 min»; menú «⋯» → English | Normal → intermedio → catastrófico con el guion; textos en inglés sin claves sueltas |
| PS-10 Latencia del borde | `python -m herramientas.benchmark_borde` | Inferencia de menos de 1 ms en CPU y la misma salida que numpy |
| PS-11 Reproducir la validación | `python -m central.modelo_borde --anidada --datos paquete/datos/borde_export/borde_entrenamiento.parquet` | Las cifras de `metricas_anidada.json` |

## 6. Matriz de trazabilidad requisito → prueba

| Requisito | Prueba |
|---|---|
| RF-01, RF-02, RF-03 | `test_telemetria` |
| RF-04, RF-05 | `test_ingesta` |
| RF-06 | `test_kalman` |
| RF-07, RF-08 | `test_reglas`, `test_oro_robusto` |
| RF-09 | `test_coherencia` |
| RF-10 | `test_normativa` |
| RF-11 | `test_reenvio` |
| RF-12, RF-14 | `test_red_lora`; PS-03 |
| RF-13 | `test_aprovisionar` |
| RF-20, RF-21 | `test_central_pg` |
| RF-22 | `test_en_vivo` |
| RF-23, RF-24, RF-25 | `test_umbral_alerta`, `test_validacion` |
| RF-26 | `test_registro_modelos` |
| RF-27 | manual (instalador con el paquete) |
| RF-28, RF-29 | `test_historico`, `test_dga` |
| RF-30 | `test_api_v1`, `test_credenciales` |
| RF-31, RF-40, RF-45, RF-49 | `test_api_v1` |
| RF-32 | `test_oro_robusto` |
| RF-41, RF-42, RF-44, RF-50, RF-51 | PS-04 |
| RF-43 | `test_hidro_fases` |
| RF-46, RF-62 | `test_tesista_velocidad` |
| RF-47 | `test_gestion`, `test_costos` |
| RF-48 | `test_fixtures_contrato`; PS-07 |
| RF-60 | `test_en_vivo`; PS-01 |
| RF-61 | `test_simulacion_modos`; PS-02 |
| RF-63 | `test_control_vivo` |
| RF-64 | `test_fin_historia` |
| RF-65, RF-66 | PS-05 |
| RF-67 | `test_seguridad` |
| RF-70, RF-71, RF-72, RF-73 | `test_huawei`; PS-10 |
| RF-74 | `test_borde_anidada`; PS-11 |
| RF-75 | `test_vigilancia_silencio` |
| RF-76, RF-77 | `test_iotda_sombra`, `test_huawei` |
| RF-78 | `test_perfiles_maqueta` |
| RF-79 | `test_sitio` |
| RF-80 | `test_isoterma_operativa` |
| RF-81 | `test_terreno`, `test_perfiles_maqueta` |
| RF-82 | PS-04 |
| RF-83 | PS-09 |
| RF-84 | `test_desfase` |
| RF-85 | `test_permisos_roles` |
| RF-86 | `test_terreno` |
| RNF-01 | PS-06 |
| RNF-02, RNF-03, RNF-04 | `test_seguridad` |
| RNF-05 | `test_credenciales` |
| RNF-06, RNF-12 | `test_reenvio` |
| RNF-07, RNF-08, RNF-09 | `test_normativa`, `test_registro_modelos` |
| RNF-10 | `test_coherencia`, `test_kalman` (sin red ni base) |
| RNF-11 | `test_api_v1` (`/estado` < 10 kB) |
| RNF-13 | `test_en_vivo` |
| RNF-14 | manual: clon limpio sin PostgreSQL (PS-08, parcial); instalación completa e `instalar_huawei.sh` sin probar |
| RNF-15, RNF-16 | PS-04 |
| RNF-17 | `npm run build` |
| RNF-19 | `test_costos` |
| RNF-20 | `test_simulacion_modos`, `test_historico` |
| RNF-21, RNF-23 | `test_huawei`, `test_iotda_sombra` |
| RNF-22 | PS-10 |

## 7. Criterios

- **De entrada:** el código compila, la base `viqu_huawei_prueba` existe y las migraciones se aplican.
- **De aceptación de una etapa:** 0 pruebas fallidas. Las omitidas deben tener un motivo conocido.
- **De la capa crítica:** un cambio en `comun/kalman.py`, `comun/reglas.py`, `gateway/capa_critica.py` o `gateway/inferencia_borde.py` exige además
  volver a correr la historia completa y compararla con la línea base, no solo las pruebas unitarias.
- **Del modelo:** una versión nueva que empeora queda como candidata y no reemplaza a la vigente
  (`central/registro_modelos.py`).
- **Del modelo de borde:** las cifras que se presentan son las de la validación anidada y van con el número de crecidas.

## 8. Validación del modelo

No es una prueba de software sino la validación científica del informe. Los criterios están en
`central/validacion.py` y los resultados en [DATOS_MODELO.md](../DATOS_MODELO.md). El modelo es **experimental**:
se entrenó con nivel simulado y lluvia real de CEAZA-Met, con pocos eventos documentados. El modelo de borde se valida
con la validación anidada por bloques de eventos ([HUAWEI.md](../HUAWEI.md) §4).

## 9. Riesgos de las pruebas

| Riesgo | Efecto | Mitigación |
|---|---|---|
| No hay hardware | El comportamiento de radio y sensores no está comprobado | La simulación usa el mismo código del gateway; pruebas en banco previstas para 2027 |
| No hay NPU Ascend | La ruta MindSpore Lite en Ascend no está probada | El gateway vuelve a CPU o numpy con la misma salida; medir en ModelArts o en la placa |
| No hay cuenta de Huawei Cloud | IoTDA, DCS y RDS solo se prueban con clientes simulados | Las pruebas cubren el formato de los mensajes y la validación; la conexión real queda para cuando haya cupones |
| Validación con datos simulados | Riesgo de validación circular | Lluvia real de CEAZA-Met, catástrofes con fuente y regla de no usar análogos en la validación final |
| Sin pruebas unitarias de React | Un error de presentación puede pasar | El frontend no calcula nada del negocio; tipos generados y capturas por CDP |
| El control de aplicaciones de Windows bloquea a veces una DLL de SciPy | Fallo intermitente al iniciar | Reintentar la corrida |

## 10. Pruebas pendientes

- Inferencia y latencia en Ascend (ModelArts o Orange Pi AIpro) y validación anidada con MindSpore.
- Conexión real a IoTDA, DCS for Redis y RDS.
- Pruebas en banco del firmware (TRL 4) y en maqueta con agua (TRL 5).
- Medición del alcance real de cada enlace LoRa.
- Prueba de carga del servidor.
- Prueba de usabilidad con personal del COGRID.
- Prueba del túnel con Cloudflare Access.
