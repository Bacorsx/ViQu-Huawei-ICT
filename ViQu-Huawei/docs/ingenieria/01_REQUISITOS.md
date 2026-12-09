# 01 · Especificación de requisitos

Parte de la [documentación de ingeniería de software](../INGENIERIA_SOFTWARE.md) de ViQu-Huawei.

## 1. Propósito y alcance

ViQu-Huawei (Vigía de Quebrada) es una plataforma de monitoreo hidrometeorológico y apoyo a la decisión ante crecidas
repentinas y aluviones en quebradas de respuesta rápida, con pronóstico de IA en el borde sobre tecnología Huawei
(MindSpore, Ascend y Huawei Cloud). Es la versión de ViQu para Huawei ICT Competition 2026-2027. El piloto es la
Quebrada Santa Gracia (La Serena, Región de Coquimbo).

- **Dentro del alcance:** recibir telemetría de la red de campo, decidir el semáforo en el gateway, consolidar los
  datos en capas Bronce → Plata → Oro, predecir el nivel a 15, 30, 60 y 120 min en la central y el rojo en el propio
  gateway, explicar cada pronóstico, copiar el estado a Huawei Cloud de forma opcional y presentar la información por
  rol, en español o inglés.
- **Fuera del alcance:** avisar a la población y emitir órdenes de evacuación. ViQu apoya al COGRID y a SENAPRED
  (Ley 21.364); la decisión es de la autoridad.
- **Estado:** TRL 3, validación en simulación. Los sensores, el repetidor y el gateway son simulados; el servidor, el
  visualizador y el modelo de borde (en CPU) funcionan de verdad. La ruta Ascend no se ha probado en una placa.

## 2. Origen de los requisitos

| Sigla | Fuente | Dónde está |
|---|---|---|
| INF | Informe técnico de tesis, versión (8) | (documento interno del equipo, no publicado) |
| DIA | Diagnóstico del especialista Edge-IoT | (documento interno del equipo, no publicado) |
| LED | Evaluación de un evaluador externo (noviembre de 2026) | documento interno del equipo, no publicado |
| NEG | Reunión con el especialista de negocios (2026-11-12) | (documento interno del equipo, no publicado) |
| MAE | Documento maestro del rediseño ViQu (2026-11-15) | plan de la sesión; resumen en el registro interno del equipo |
| HUA | Huawei ICT Competition 2026-2027, línea Innovation: tecnología Huawei y criterios del jurado | `docs/HUAWEI.md`; análisis en `Investigacion/08_Huawei/` |
| EQU | Decisiones del equipo durante el desarrollo | el registro interno del equipo, mensajes de commit |
| LEY | Normativa: Ley 21.364, Ley 21.459, norma SUBTEL de 915 MHz | `docs/NORMATIVA.md` |

## 3. Usuarios

| Usuario | Pregunta que responde su vista | Necesidad principal |
|---|---|---|
| Jefatura institucional | ¿Hay que actuar? | Estado, tasa de ascenso y tiempo de llegada, sin detalle técnico |
| COGRID | ¿Dónde y cómo evoluciona? | Mapa operativo, protocolo y acta |
| Científico (climatólogo o hidrólogo) | ¿Qué está pasando físicamente? | Hidrogramas sincronizados y perfil |
| Analista de datos | ¿Se puede confiar en el dato? | Fuentes, transporte, calidad y trazabilidad |
| Tesista | ¿Qué hace cada parte? | Datos internos en vivo de cada componente; ve todas las vistas en solo lectura |
| Operador del gateway (maqueta o terreno) | ¿Qué decide y pronostica el borde? | Semáforo, pronóstico y explicación en la pantalla del gateway |
| Jurado de la competencia | ¿Funciona y usa tecnología Huawei? | Pitch de 5 minutos, interfaz en inglés y guía para reproducir |
| Administrador del equipo | — | Instalar, iniciar, simular y publicar |
| Sistema externo | — | Datos por URL, al estilo de CEAZA-Met |

## 4. Requisitos funcionales

**Prioridad:** A = sin esto no hay sistema · M = importante · B = deseable.
**Verificación:** nombre del archivo de `pruebas/` · «manual» = comprobado a mano y registrado en el registro interno del equipo ·
«pendiente» = sin verificar todavía.

### 4.1 Campo: trama, ingesta y alerta

| Id | Requisito | Prior. | Origen | Verificación |
|---|---|---|---|---|
| RF-01 | Codificar y decodificar la trama de 24 B (`node_id`, `seq`, hora, batería, distancia, lluvia, humedad, flags, MAC) | A | INF §3.1, DIA | `test_telemetria` |
| RF-02 | Rechazar una trama con cualquier byte alterado, otra clave, otro largo o flags reservados | A | DIA | `test_telemetria` |
| RF-03 | Autenticar cada nodo con una clave propia derivada de la maestra | A | DIA | `test_telemetria`, `test_aprovisionar` |
| RF-04 | Exigir `seq` monotónico por nodo, persistido, tolerando tramas desordenadas recientes y descartando copias de la malla | A | DIA | `test_ingesta` |
| RF-05 | Rechazar tramas con hora en el futuro y dejar las rechazadas en cuarentena con su motivo | M | DIA | `test_ingesta` |
| RF-06 | Filtrar el nivel con Kalman: un salto brusco se acepta de inmediato solo con respaldo del geófono o del cable | A | DIA, EQU | `test_kalman` |
| RF-07 | Evaluar el semáforo (gris, verde, amarillo, rojo) con umbrales de nivel, subida en 15 min y lluvia en 1 h, con histéresis para bajar | A | INF §3.2 | `test_reglas` |
| RF-08 | Un sensor sin dato confiable se muestra gris, nunca verde | A | DIA | `test_reglas`, `test_oro_robusto` |
| RF-09 | Marcar «ROJO sin confirmar» cuando el rojo no tiene respaldo físico, lluvia ni vecino coherente | A | DIA | `test_coherencia` |
| RF-10 | Registrar cada cambio de alerta en un registro encadenado con HMAC que detecte alteración, borrado y reorden | A | DIA, LEY | `test_normativa` |
| RF-11 | Guardar lo recibido en una cola persistente y reenviarlo a la central por HTTPS con mTLS 1.3 y huella fijada | A | DIA | `test_reenvio` |
| RF-12 | Con el 4G caído, enviar por Iridium SBD los cambios de alerta y un resumen cada 15 min, en mensajes de hasta 340 B | M | NEG, EQU | `test_red_lora` |
| RF-13 | Registrar un nodo nuevo y generar su paquete de firmware con su clave | M | EQU | `test_aprovisionar` |
| RF-14 | Planificar la red con presupuesto de enlace y pérdida por terreno, agregando repetidores donde no cierra | M | NEG | `test_red_lora` |

### 4.2 Servidor: Medallón, modelo y fuentes

| Id | Requisito | Prior. | Origen | Verificación |
|---|---|---|---|---|
| RF-20 | Recibir lotes de los gateways en `POST /central/bronze` de forma idempotente por `(node_id, seq)` | A | DIA | `test_central_pg` |
| RF-21 | Cargar el registro de alertas del gateway solo si su cadena HMAC verifica completa | A | DIA | `test_central_pg` |
| RF-22 | Construir Plata (validación, duplicados, Kalman) y Oro (serie de 5 min, eventos, red) de forma incremental sin tocar lo anterior | A | INF §7 | `test_en_vivo` |
| RF-23 | Predecir el nivel a 15, 30, 60 y 120 min con un modelo por horizonte y explicar la predicción | A | INF §6.4, DIA | `test_umbral_alerta`, `test_validacion` |
| RF-24 | Elegir el umbral de la pre-alerta roja con una regla explícita y medible | A | DIA | `test_umbral_alerta` |
| RF-25 | Calcular las métricas de validación del informe (NSE, KGE, PBIAS, AUC) | A | INF §10 | `test_validacion` |
| RF-26 | Llevar un registro auditable de versiones del modelo, con puerta de regresión, firma y vuelta atrás | M | EQU | `test_registro_modelos` |
| RF-27 | Entregar el modelo ya entrenado en el paquete y reentrenar solo si hay información nueva | M | LED, EQU | manual (instalador) |
| RF-28 | Analizar la lluvia histórica: tormentas, eventos regionales, Gumbel y umbrales frente a eventos documentados | M | INF §6.2 | `test_historico` |
| RF-29 | Leer caudales de la DGA y analizar crecidas (retardo, recesión) | B | EQU | `test_dga` |
| RF-30 | Mostrar el estado real de cada fuente externa, sin conectores fingidos | M | MAE | `test_api_v1`, `test_credenciales` |
| RF-31 | Calcular en el servidor la severidad, las tasas, la saturación, la frescura y el tiempo de llegada a los puntos de impacto, solo aguas abajo | A | MAE | `test_api_v1` |
| RF-32 | No caerse por datos faltantes: filas con `None` o `NaN` y base vacía entregan gris | A | EQU (fallo del 2026-11-15) | `test_oro_robusto` |

### 4.3 Visualizador por rol

| Id | Requisito | Prior. | Origen | Verificación |
|---|---|---|---|---|
| RF-40 | Publicar un contrato único `/api/v1` del que se generan los tipos del frontend | A | MAE | `test_api_v1` |
| RF-41 | Vista Jefatura: severidad con nomenclatura SENAPRED, tasa máxima, tiempo de llegada, previsión y protocolo | A | LED, MAE | manual (capturas) |
| RF-42 | Vista COGRID: mapa operativo con capas, detalle por estación, protocolo y línea de tiempo | A | MAE | manual (capturas) |
| RF-43 | Registrar acciones en un acta firmada que detecta cambios | A | LEY, EQU | `test_hidro_fases` |
| RF-44 | Vista Científico: hidrogramas sincronizados y perfil longitudinal | M | MAE | manual (capturas) |
| RF-45 | Vista Analista: fuentes, transporte, calidad, tabla auditable y trazabilidad de una trama por las tres capas | M | MAE | `test_api_v1` |
| RF-46 | Vista Tesista: datos internos en vivo de la simulación, el Medallón y la visualización | B | EQU | `test_tesista_velocidad` |
| RF-47 | Área Gestión para Jefatura (y Tesista en solo lectura): costos y mantención, beneficio por habitante y por activo, y calculadora a 1, 3, 5 y 10 años | M | NEG, EQU | `test_gestion`, `test_costos` |
| RF-48 | Modo demo con 3 escenarios grabados (normal, intermedio, catastrófico) que funcione sin servidor | M | LED | `test_fixtures_contrato` |
| RF-49 | Avisar cuando un dato es viejo y no afirmar un estado si supera 6 ciclos | A | MAE | `test_api_v1` |
| RF-50 | Rotular siempre los datos simulados y la demo; nunca mezclar datos reales con simulados | A | MAE, EQU | manual (capturas) |
| RF-51 | Tema oscuro y tema claro para proyector | B | LED | manual (capturas) |

### 4.4 Simulación y operación del equipo

| Id | Requisito | Prior. | Origen | Verificación |
|---|---|---|---|---|
| RF-60 | Simular la red en vivo con la misma lógica del gateway real | A | EQU | `test_en_vivo` |
| RF-61 | Tres modos de simulación: escenario, 1:1 con CEAZA-Met y catástrofe documentada con fuente | M | EQU | `test_simulacion_modos` |
| RF-62 | Cambiar la velocidad (×0,5 a ×600) y pausar sin reiniciar la corrida | B | EQU | `test_tesista_velocidad` |
| RF-63 | Iniciar, pausar y detener la corrida de forma segura ante procesos caídos o PID reciclados | M | EQU | `test_control_vivo` |
| RF-64 | El fin de la historia de entrenamiento sale del paquete, nunca del máximo global de la base | A | EQU (fallo del 2026-11-15) | `test_fin_historia` |
| RF-65 | Iniciador con ventana propia que muestre el estado de la base, el modelo, el servidor y el terreno | M | EQU | manual (captura) |
| RF-66 | El servidor sigue funcionando al cerrar el iniciador | M | EQU | manual |
| RF-67 | API pública de datos de solo lectura, en CSV o JSON, con clave y límite de consultas | M | EQU | `test_seguridad` |

### 4.5 Borde con IA y tecnología Huawei

| Id | Requisito | Prior. | Origen | Verificación |
|---|---|---|---|---|
| RF-70 | Pronosticar en el gateway el rojo a 15, 30, 60 y 120 min con un modelo propio del borde, sin depender de la central | A | HUA | `test_huawei` |
| RF-71 | Ejecutar el modelo de borde en Ascend (MindSpore Lite), en CPU o en numpy, eligiendo el mejor disponible, con el mismo resultado | A | HUA | `test_huawei` (numpy y CPU; Ascend **pendiente** de placa) |
| RF-72 | Explicar cada pronóstico del borde por grupos de variables, con atribuciones que suman la predicción | M | HUA, DIA | `test_huawei` |
| RF-73 | Entrenar el modelo de borde con MindSpore o con scikit-learn y exportar `borde.mindir` y `borde.npz` | A | HUA | `test_huawei` (scikit-learn); MindSpore manual |
| RF-74 | Validar el modelo de borde por bloques de eventos, con el umbral elegido sin ver el pliegue medido (validación anidada) e IC 95 % | A | HUA, LED | `test_borde_anidada` |
| RF-75 | Alertar por pérdida de señal: rojo si hay riesgo, aviso de mantención si no, y «sin confirmar» si también calló el repetidor | A | EQU | `test_vigilancia_silencio` |
| RF-76 | Copiar el estado a Huawei Cloud IoTDA y recibir la configuración del sitio desde la sombra del dispositivo, validándola antes de aplicarla | M | HUA | `test_huawei`, `test_iotda_sombra` |
| RF-77 | Compartir el estado del gateway en una caché (DCS for Redis o archivos) | B | HUA | `test_iotda_sombra` |
| RF-78 | Usar el mismo modelo en la quebrada y en la maqueta mediante perfiles de sitio con escalas y calibración propia | M | HUA, LED | `test_perfiles_maqueta` |
| RF-79 | Configurar las variables del sitio en un archivo validado, sin cambiar el código | M | EQU | `test_sitio` |
| RF-80 | Calcular la probabilidad del umbral regional de lluvia con la isoterma pronosticada, o con una conservadora si no hay pronóstico | M | INF §6.2 | `test_isoterma_operativa` |
| RF-81 | Mostrar el semáforo en un LED local y en la pantalla del gateway (`#/gateway`) | M | LED, HUA | `test_terreno`, `test_perfiles_maqueta` |
| RF-82 | Franja de decisión del COGRID: ahora, 15, 30 y 60 min, 120 min como tendencia y «SIN SEÑAL desde HH:MM» | A | LED | manual (capturas) |
| RF-83 | Interfaz en español e inglés y modo «Pitch 5 min» con guion en pantalla | M | HUA, LED | manual (capturas) |
| RF-84 | Medir el desfase de la crecida entre sensores y usar una sola celeridad para el simulador y el tiempo de llegada | M | EQU | `test_desfase` |
| RF-85 | Una sola matriz de vistas por rol, igual en el servidor y en el frontend | A | EQU | `test_permisos_roles` |
| RF-86 | Herramientas de banco y terreno: radar, enlace (PDR y margen), energía, geófono, humedad y umbrales del sitio | M | EQU | `test_terreno` |

## 5. Requisitos no funcionales

| Id | Categoría | Requisito | Origen | Verificación |
|---|---|---|---|---|
| RNF-01 | Seguridad | El servidor y PostgreSQL escuchan solo en la interfaz local; no se abre ningún puerto de entrada | EQU | manual (`lanzador.verificar`) |
| RNF-02 | Seguridad | Toda solicitud remota exige sesión; documentación, recepción de gateways y control del equipo son solo locales; la pantalla del gateway se ve sin sesión solo en el propio equipo | EQU | `test_seguridad` |
| RNF-03 | Seguridad | Bloqueo de 15 min tras 5 ingresos fallidos; tokens de 12 h revocables | EQU | `test_seguridad` |
| RNF-04 | Seguridad | Las cabeceras del túnel solo se creen si la conexión nace en el propio equipo | EQU | `test_seguridad` |
| RNF-05 | Seguridad | Las credenciales no van al repositorio y su estado no muestra la clave | EQU, LEY | `test_credenciales` |
| RNF-06 | Seguridad | Enlace gateway → central con TLS 1.3, autenticación mutua y huella fijada | DIA, LEY 21.459 | `test_reenvio` |
| RNF-07 | Auditoría | Registros de alertas, acta, accesos y modelos encadenados con HMAC | DIA, LEY | `test_normativa`, `test_registro_modelos` |
| RNF-08 | Legal | El mensaje al operador sugiere el protocolo y no ordena evacuar | LEY 21.364 | `test_normativa` |
| RNF-09 | Legal | La radio cumple la norma SUBTEL: p.i.r.e. ≤ 27 dBm y antena ≤ 5 dBi | LEY | `test_normativa` |
| RNF-10 | Rendimiento | La decisión de alerta en el gateway no depende de Internet ni de la base de datos | INF §3.2, DIA | `test_coherencia` (sin red ni base) |
| RNF-11 | Rendimiento | La respuesta de `/estado` es liviana y se entrega por SSE cuando cambia la hora del dato | MAE | `test_api_v1` |
| RNF-12 | Disponibilidad | Si cae el enlace o el gateway, no se pierde ninguna trama: se retoma desde el cursor | DIA | `test_reenvio` |
| RNF-13 | Disponibilidad | Con un repetidor apagado, la malla sigue por otra ruta si existe | EQU | `test_en_vivo` |
| RNF-14 | Portabilidad | Funciona en Windows 10/11 y en Linux; también por Docker; se instala sola desde un clon de la rama | EQU, HUA | manual: clon limpio en Windows 11 sin PostgreSQL (2026-12-05: pruebas y validación anidada); instalación completa en un equipo nuevo y `instalar_huawei.sh` en Linux **sin probar** |
| RNF-15 | Usabilidad | Menos información a simple vista: datos secundarios plegados y vistas en pestañas | LED, NEG | manual (capturas) |
| RNF-16 | Usabilidad | La severidad siempre va con color, ícono y texto; objetivos táctiles de 44 px o más | MAE | manual |
| RNF-17 | Mantenibilidad | El frontend no define a mano un tipo que el servidor ya tenga | MAE | `npm run contrato` + `tsc --noEmit` |
| RNF-18 | Mantenibilidad | Versiones fijadas de las librerías de las que depende el modelo entrenado | EQU | `requirements.txt` |
| RNF-19 | Costo | La electrónica usa componentes de bajo costo; los topes del equipo se informan aunque se excedan | DIA, EQU | `test_costos` |
| RNF-20 | Veracidad | Solo se usan eventos y fuentes con respaldo; nada se inventa; las cifras del modelo se informan con el número de crecidas | EQU | `test_simulacion_modos`, `test_historico` |
| RNF-21 | Seguridad | Los secretos de Huawei Cloud (IoTDA) van solo en variables de entorno; sin configurarlos no se publica nada | HUA | `test_huawei` |
| RNF-22 | Rendimiento | La inferencia del borde tarda menos de 1 ms en CPU (0,27 ms con MindSpore, 0,011 ms con numpy) | HUA | manual: `herramientas/benchmark_borde.py` → `benchmark_cpu.json`; Ascend **pendiente** |
| RNF-23 | Portabilidad | Todo funciona sin las dependencias de Huawei (MindSpore, paho-mqtt, redis) ni cuenta de Huawei Cloud | HUA | `test_huawei`, `test_iotda_sombra` |

## 6. Restricciones

- **Tecnología:** Python 3, FastAPI y PostgreSQL 17 (o RDS / GaussDB) en el servidor; MindSpore y MindSpore Lite en el borde; React 19, TypeScript, MapLibre GL y ECharts en el
  visualizador; C++ con microReticulum en el firmware.
- **Hardware:** no hay equipos físicos todavía, tampoco la Orange Pi AIpro. El firmware compila en sus 4 variantes (verificado el 2026-12-07), pero no se ha probado en banco.
- **MindSpore:** no se instala en el Python 3.15 del PC de desarrollo; se entrena en un entorno aparte (Python 3.9–3.11), en ModelArts o en la placa.
- **Datos:** el nivel es simulado; la lluvia viene de CEAZA-Met. Solo hay un evento documentado en el entorno del
  piloto, lo que limita la validación del modelo.
- **Cuentas:** sin cuenta de Huawei Cloud ni cupones de la competencia, sin cuenta de Cloudflare, sin convenio con la DGA ni con SENAPRED, y sin cuenta Earthdata.
- **Entorno de desarrollo:** el control de aplicaciones de Windows bloquea ejecutables compilados en el equipo, por
  lo que el lanzador usa el ejecutable de `pip` con un ícono propio.

## 7. Supuestos rotulados

Viven en `config.py` y en las variables de sitio (`sitios/`), y se muestran como supuestos en la interfaz.

| Supuesto | Valor | Qué falta para dejar de suponerlo |
|---|---|---|
| Celeridad de la onda (`ONDA.celeridad_m_s` = `VELOCIDAD_FLUJO_MS`) | 5 m/s (la del simulador) | Medir el desfase N01 → N03 en un evento (`herramientas/desfase.py`) |
| Humedad de saturación (`SUELO.theta_sat_pct`) | 44 % | Calibrar el SEN0193 con suelo del sitio |
| Ciclo del servidor (`CICLO_S`) | 300 s | — |
| Isoterma 0 °C | Open-Meteo | Es un modelo, no una medición |

## 8. Requisitos pendientes

Están en la lista de el registro interno del equipo. Los principales:

- Decidir si el pronóstico de borde puede confirmar por sí solo un rojo por pérdida de señal (hoy lo confirma; ver
  el documento maestro §2.2).
- Latencia del modelo de borde medida en Ascend y validación anidada repetida con MindSpore.
- Calibración de la celeridad con un evento medido.
- Clases de pendiente como capa del mapa.
- Escalamiento a las fases 2 a 4, con más quebradas.
- Probar el instalador completo en un equipo nuevo con Windows y con Linux.
- Publicación en Internet y creación de los usuarios reales.

## 9. Trazabilidad

La matriz requisito → prueba está en [03_PLAN_PRUEBAS.md](03_PLAN_PRUEBAS.md) §6. Resumen de la cobertura:

| Verificación | Requisitos funcionales | Requisitos no funcionales |
|---|---|---|
| Con prueba automática (`pytest`) | 54 de 64 | 16 de 23 |
| Manual o por inspección, registrada | 10 | 7 |
| Pendiente | parte de RF-71: ruta Ascend sin placa | parte de RNF-14 (instalador de Linux sin probar) y de RNF-22 (latencia en Ascend) |
