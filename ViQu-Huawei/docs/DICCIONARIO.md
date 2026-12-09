# Diccionario del prototipo

Índice de términos, archivos, parámetros, tablas y comandos de la versión simplificada (informe 8 + diagnóstico). Para
el detalle de cada tema, ver el documento enlazado. El grafo de Obsidian (`../grafo_crea/`) se genera desde este
archivo y el código: `python -m herramientas.generar_grafo`.

## Glosario

| Término | Significado en este proyecto |
|---|---|
| **Orden de Strahler** | jerarquía de un cauce. Un afluente de ladera es de orden 1, y al juntarse dos cauces del mismo orden, el orden sube en 1. |
| **Tiempo de concentración (Tc)** | cuánto tarda el agua desde el punto más lejano de la cuenca hasta su salida (fórmula de California). |
| **Razón de Melton** | desnivel de la cuenca sobre la raíz de su área. Indica si la cuenca tiende a flujos de detritos (Wilford et al., 2004). |
| **Red compartida** | fase en que el mismo gateway y los mismos repetidores sirven a sensores de clientes privados. |
| **Quebrada** | Cauce pequeño, seco casi todo el año, que puede crecer en minutos con lluvia intensa. El piloto vigila una: «Quebrada A». |
| **Aluvión / flujo de detritos** | Mezcla de agua, barro y piedras que baja por una quebrada. Hace vibrar el suelo antes de llegar y puede cortar el cable de ruptura. |
| **Nodo sensor** | T-Beam Supreme (ESP32-S3 + LoRa) con radar de nivel, respaldo ultrasónico, pluviómetro, cable de ruptura, geófono y humedad. Mide cada 5 min (1 min en modo rápido) y se apaga entre mediciones ([HARDWARE.md](HARDWARE.md)). |
| **Repetidor** | T-Beam en un cerro que reenvía las tramas de la malla sin descifrarlas (transporte Reticulum). Envía un latido cada 15 min. |
| **Gateway Edge** | Equipo que recibe la malla, verifica cada trama, aplica Kalman y reglas, registra las alertas y las reenvía a la central. No tiene base de datos. En el piloto es el notebook de INACAP. |
| **Central** | Servidor con PostgreSQL, Silver/Gold, el modelo, la API y la app. En el piloto es el mismo notebook. |
| **Capa crítica** | Lógica del gateway que decide el semáforo en menos de 1 s, sin red ni modelo (`gateway/capa_critica.py`). |
| **Semáforo** | Estado de un sensor: VERDE (normal), AMARILLO (atención) o ROJO (peligro), con histéresis (`comun/reglas.py`). |
| **Histéresis** | Para bajar de estado, el nivel debe bajar un margen y mantenerse; evita que la alerta parpadee. |
| **ROJO sin confirmar** | Rojo por un salto de nivel sin respaldo del geófono, del cable ni de un vecino coherente: se avisa al operador para verificar, sin escalar. |
| **Filtro de Kalman (K, P)** | Estima el nivel real desde lecturas ruidosas. K = ganancia (cuánto se confía en la medición); P = varianza (incertidumbre). Si P > 25 se avisa al operador (`comun/kalman.py`). |
| **Geófono** | Sensor de vibración del suelo (SM-24 por ADS1115). Llega como `vib_nivel` 0/1/2. Por sí solo nunca da rojo: da amarillo y respalda un salto de nivel. |
| **Cable de ruptura** | Lazo de alambre en el cauce; si un flujo lo corta, despierta al nodo y se envía al instante con reintentos. |
| **powerTimer** | Placa que corta la energía del nodo entre mediciones (~50 nA) y la devuelve con su RTC RV-3028-C7 o con una interrupción externa. |
| **Modo rápido** | Durante 30 min el nodo mide cada minuto y no se apaga; lo activa una subida de nivel, la lluvia, el geófono o el cable. |
| **Trama** | Mensaje binario de 24 B que envía el nodo ([TRAMA.md](TRAMA.md)). |
| **MAC** | Firma de 4 B de cada trama: HMAC-SHA256 con la clave propia del nodo, derivada de la clave maestra del gateway. |
| **seq** | Contador de 4 B de cada nodo. El gateway rechaza uno repetido o que retrocede (protección contra repeticiones). Se reserva en NVS por bloques de 16. |
| **Banderas (flags)** | 13 bits de la trama con el estado del nodo: modo rápido, cable cortado, geófono, nivel de respaldo, reinicio, despertar externo, repetidor… |
| **Reticulum (RNS), microReticulum** | Pila de red cifrada para mallas sobre LoRa. RNS en Python (gateway), microReticulum en C++ (nodos). Solo corre en la malla ([RETICULUM.md](RETICULUM.md)). |
| **RNode** | Firmware que convierte un T-Beam en la radio Reticulum del gateway, por USB. |
| **LoRa, SF, BW, CR** | Modulación de radio de largo alcance. SF = factor de dispersión (10); BW = ancho de banda (125 kHz); CR = tasa de codificación (4/5). |
| **Tiempo en el aire** | Lo que tarda una trama en transmitirse: ~1,35 s para los 131 B que salen al aire a SF10. |
| **RSSI / SNR** | Potencia recibida (dBm) y relación señal/ruido (dB). A SF10, LoRa demodula hasta −15 dB de SNR. |
| **PDR** | Tasa de entrega: tramas recibidas / esperadas. |
| **p.i.r.e.** | Potencia irradiada: 17 dBm + 3 dBi − 0,5 dB = 19,5 dBm, bajo el límite de 27 dBm de SUBTEL. |
| **Almacenar y reenviar** | El gateway guarda en una cola en disco lo que la central no ha confirmado y lo reenvía cuando vuelve el enlace (`gateway/reenvio.py`). |
| **mTLS** | TLS 1.3 con certificado de cliente y huella fijada: el único enlace entre gateway y central. |
| **Registro firmado** | Registro de alertas del gateway encadenado con HMAC: alterar una entrada rompe la cadena (`comun/auditoria.py`). |
| **Bronze / Silver / Gold** | Capas de datos en PostgreSQL: tramas tal como llegan → lecturas válidas filtradas → series, eventos, predicciones y métricas. |
| **Horizonte** | Cuánto adelante predice el modelo: 15, 30, 60 y 120 min. |
| **Pre-alerta roja** | El modelo proyecta un nivel sobre el umbral que maximiza F1 (equilibrio entre precisión y detección), elegido en pliegues internos de la validación (`central/modelo.py`, `umbral_f1`). |
| **Umbral regional de lluvia** | Probabilidad de un flujo de detritos en Coquimbo según la lluvia del día, la del día anterior y la isoterma 0 °C (Mardones, 2019; `config.UMBRAL_REGIONAL`). Es variable del modelo y umbral de referencia en el análisis histórico. |
| **SHAP** | Explicación de cada predicción: cuánto aporta cada variable (en cm) al nivel proyectado. |
| **Persistencia** | Predicción de referencia: «el nivel seguirá igual». El modelo debe superarla. |
| **Validación por eventos** | GroupKFold: se separan tormentas completas para validar, nunca minutos sueltos. |
| **NSE / KGE / PBIAS** | Métricas hidrológicas del nivel predicho (informe §10.1). |
| **Precisión / detección** | De las pre-alertas, cuántas acertaron; de las crecidas reales, cuántas se anticiparon. |
| **Capa (de la app)** | Vista de la app para un público: 1 Red y equipos, 2 Datos y modelo, 3 Operación, 4 Resumen para la autoridad, y Costos y gasto. |
| **Perfil de enlace** | Cota del terreno entre dos antenas con la línea de vista y la zona de Fresnel; da la pérdida por terreno (ITU-R P.526). |
| **Quebrada Santa Gracia** | Quebrada del piloto (La Serena, 60 km de cauce); se activó el 18-07-2026. Sensores en Islón (km 3,1) y Valle Lambert (km 10,1). |
| **Esquema historico** | Tablas de datos externos (CEAZA-Met) para entrenar, separadas de la operación, con su procedencia (SHA-256). |
| **Corrida en vivo** | Terreno simulado (2 sensores, repetidor y gateway) al ritmo de un reloj, con la central real en este equipo (`simulacion/control.py`). |
| **Hora del escenario** | Reloj de la corrida en vivo: empieza dos días después de la historia de entrenamiento y avanza ×1 a ×300. |
| **Situación** | Escenario de la corrida en vivo: tiempo seco, lluvia moderada o tormenta con aluvión (`simulacion/escenario.py`). |
| **Medallón incremental** | En vivo, Silver y Gold se recalculan solo desde el inicio de la corrida; la historia no se toca. |
| **Nodo registrado** | Equipo conectado después del piloto (`datos/nodos_registrados.json`): el gateway acepta sus tramas desde su reinicio. |
| **Paquete de firmware** | .zip con el código del nodo y un `platformio.ini` con su id, su clave y el hash del gateway (`gateway/aprovisionar.py`). |
| **Fase de implementación** | 1 piloto (una quebrada), 2 comuna, 3 comuna y aledañas, 4 región; cada una con sus supuestos de costo ([COSTOS.md](COSTOS.md)). |
| **Costo total a 1, 5 y 10 años** | Inversión + operación + recambios acumulados en ese plazo (`central/costos.py`). |
| **Apoyo a la decisión** | Encuadre legal (Ley 21.364): el sistema informa al COGRID y SENAPRED; no avisa a la población ni ordena evacuar ([NORMATIVA.md](NORMATIVA.md)). |

## Mapa de archivos

| Carpeta | Archivo | Qué hace |
|---|---|---|
| raíz | `config.py` | Todos los parámetros (abajo) |
| | `Abrir app.exe`, `lanzador/` | Lanzador con ventana (botones, avance y mensajes; `lanzador/ventana.py`) |
| | `lanzador/Abrir en consola.cmd`, `abrir_app.sh` | Lanzadores en consola (Windows y Linux): menú, preparan Python y abren la app |
| | `instalar.sh`, `lanzador/preparar_python.sh` | Instalación en Linux: Python ≥ 3.12 (del sistema o con uv), librerías y luego `lanzador/instalar.py` |
| | `../Instalar ViQu-Huawei.cmd`, `../instalar_huawei.sh`, `lanzador/verificar.py`, `lanzador/instalar.py` | Instalación en un equipo nuevo: Python, librerías, PostgreSQL 17, `credenciales.json` con claves al azar, usuario y bases, y carga de `paquete/` ([INSTALACION.md](../INSTALACION.md)) |
| | `paquete/`, `lanzador/empaquetar.py` | Historia procesada (copia de la base) y modelo YA ENTRENADO que trae el repositorio; `empaquetar` lo rehace tras reentrenar |
| `firmware/` | `src/NodoApp.cpp`, `src/ConfigNodo.h` | Ciclo del nodo: medir, decidir modo, armar la trama, enviar |
| | `src/main_esp32.cpp`, `src/main_native.cpp` | Arranque en la placa y en el PC |
| | `lib/hal/Hal.h`, `lib/hal_esp32/`, `lib/hal_sim/` | Acceso al hardware (real o simulado) |
| | `lib/sensores/` | Radar HLK-LD2413, ultrasonido, humedad, mediana |
| | `lib/telemetria/` | Trama de 24 B en C++ (idéntica a `comun/telemetria.py`) |
| | `lib/radio_lora/`, `lib/radio_virtual/` | Radio SX1262 y radio virtual del PC |
| | `platformio.ini`, `CMakeLists.txt`, `SEGURIDAD.md` | Compilación (placa / PC) y Secure Boot |
| `comun/` | `telemetria.py` | Arma, firma, verifica y desglosa la trama |
| | `kalman.py`, `reglas.py` | Filtro de Kalman y semáforo con histéresis |
| | `auditoria.py` | Registro firmado con HMAC encadenado |
| | `almacen.py` | Acceso a PostgreSQL (la única base) y archivos Parquet del gateway |
| | `credenciales.py`, `abrir.py` | Lectura de `credenciales.json`; abrir archivos con el programa del sistema |
| | `proceso.py` | ¿Sigue vivo un proceso? (los de la corrida en vivo terminan si se cierra quien los lanzó); hora de creación para no confundir un PID reciclado |
| | `archivos.py` | Escritura atómica de los JSON de estado de la corrida en vivo, que aguanta lectores concurrentes en Windows |
| | `enlace_lora.py` | Presupuesto de enlace LoRa y pérdida por terreno (Deygout, ITU-R P.526) |
| | `usuarios.py` | Usuarios y roles de la app (claves PBKDF2); cada rol entra solo a su área |
| `gateway/` | `rns_gateway.py` | Programa del gateway: Reticulum + ingesta + capa crítica + cola |
| | `ingesta.py` | MAC, `seq` monotónico, deduplicación |
| | `capa_critica.py` | Kalman, reglas, coherencia del rojo, mensaje al operador |
| | `reenvio.py` | Cola en disco y envío HTTPS con mTLS |
| | `aprovisionar.py`, `rns_interfaces/` | Registro de nodos nuevos, claves y paquete de firmware; interfaz LoRa virtual |
| `central/` | `sql/`, `carga.py` | Esquema y carga de Bronze y del registro de alertas |
| | `silver.py`, `gold.py` | Capas Silver y Gold |
| | `modelo.py`, `validacion.py` | XGBoost por horizonte, SHAP, umbral de alerta y métricas |
| | `pipeline.py` | Orquestador: `historia`, `procesar`, `vivo` (con `--desde`, la corrida en vivo) |
| | `costos.py` | Lista de materiales con vida útil y costos por fase a 1, 5 y 10 años |
| | `api.py` | API REST (FastAPI) |
| `visualizacion/` | `app.py`, `ui.py` | App por capas y pautas de UX/UI |
| `docs/` | `DISENO_UX_UI.md`, `GUIA_ESTILO.md` | Diseño del visor anterior y guía para aplicarlo (tokens claro/oscuro, componentes, revisor) |
| | `inicio.py`, `red_trama.py`, `datos.py`, `operativo.py`, `autoridad.py`, `costos.py` | Portada, capas 1 a 4 y costos |
| | `mapa.py`, `geo/sitio.json` | Mapa con la geografía real (2D y relieve 3D) y perfil de cada enlace |
| | `abrir.py` | Pasos del lanzador |
| `central/` | `historico.py` | Análisis histórico de la lluvia: tormentas, eventos regionales, Gumbel, Mann-Kendall, umbrales frente a eventos documentados y tormentas para entrenar (tablas `gold_hist_*`) |
| `visualizacion/` | `historico.py` | Capa 2 → «Análisis histórico» y registro de eventos documentados |
| `simulacion/` | `escenario.py`, `hidrologia.py` | Lluvia y nivel sintéticos + tormentas reales |
| | `red.py`, `lote.py` | Modelo de enlace LoRa; la red paso a paso (`RedSimulada`) y la simulación por lotes |
| | `en_vivo.py`, `control.py` | Terreno simulado en vivo y control de la corrida (iniciar, pausar, detener) |
| | `lanzar.py`, `medio_lora.py` | Red con el firmware real en el PC |
| `herramientas/` | `historial_lluvia.py`, `descargar_fuentes.py` | 16 tormentas de CEAZA-Met en caché (respaldo sin base) |
| | `descarga_ceaza.py` | Descarga completa de la lluvia de CEAZA-Met (67 estaciones) al esquema `historico` |
| | `descarga_dga.py` | Carga caudal y altura de la DGA (BNA o Transparencia, Excel o CSV) al esquema `historico` |
| | `geografia.py` | Sitio real: INACAP, cauce de la quebrada (OSM), perfiles de enlace (Copernicus DEM), estaciones CEAZA |
| | `generar_qr_subtel.py`, `generar_grafo.py` | QR de SUBTEL; grafo de Obsidian |
| `herramientas/` | `hidrografia.py` | Red hidrográfica con el relieve real: cuencas, afluentes (Strahler), Río Elqui, Tc y Melton → `visualizacion/geo/hidro.json` |
| `herramientas/` | `reanalisis.py` | ERA5 en los eventos documentados: lluvia horaria, isoterma 0 °C estimada y umbral de Mardones con ella |
| `visualizacion/` | `fase.py` | Cambiar la fase de la red (piloto, zona, red compartida) desde la app |
| `visualizacion/` | `autoridad.py` | Protocolo y registro: pasos del Plan Comunal y acta firmada del COGRID |
| `pruebas/` | `test_*.py` | 94 pruebas, contra la base `red_alerta_prueba` |

## Parámetros (`config.py`)

| Parámetro | Valor | Para qué |
|---|---|---|
| `NODOS` | N01 cabecera (sensor), N02 repetidor, N03 salida (sensor) | Equipos, posición, rol, orden en el cauce |
| `GATEWAY` | notebook en INACAP, `consumo_w` 5–12 | Gateway del piloto |
| `LORA` | 915 MHz, 125 kHz, SF10, CR 4/5, 17 dBm, antena 3 dBi | Radio |
| `NORMA_RADIO`, `verificar_potencia()` | p.i.r.e. ≤ 27 dBm | Cumplimiento SUBTEL |
| `ENCUADRE` | aviso y acciones sugeridas por estado | Ley 21.364 |
| `INTERVALO_NORMAL_S` / `INTERVALO_RAPIDO_S` | 300 / 60 s | Ciclo del nodo |
| `ALERTA` | amarillo 40 cm, rojo 80 cm, subidas por 15 min | Umbrales del semáforo |
| `VIBRACION` | amarillo 40 µm/s, rojo 250 µm/s | Geófono |
| `KALMAN` | ruido de proceso y de medición, `p_alerta` 25 | Filtro |
| `TRIP_ACTIVO_S` | 7.200 s | Cuánto cuenta un corte del cable |
| `FASES`, `FASE_RED`, `FASE_ARCHIVO` | piloto, zona, compartida; `EDGE_RED` o `datos/fase_red.json` | Fase de despliegue de la red |
| `CLIENTES` | público + privados A y B (ilustrativos) | Clientes de la red compartida; un privado ve solo sus sensores |
| `HORIZONTES_MIN` | 15, 30, 60, 120 | Modelo |
| `UMBRAL_REGIONAL`, `prob_flujo_regional()` | ln(P/(1−P)) = −17,094 + 0,005·I0 + 0,072·Pd + 0,209·Pac1; isoterma de referencia 2.500 m; corte 0,5 | Umbral de lluvia de Mardones (2019) para flujos de detritos en Coquimbo |
| `HISTORICO` | radios, umbrales publicados (Caine, 1980; Guzzetti et al., 2008), `regla_simulador_mm_1h` 9 | Análisis histórico de la lluvia (`central/historico.py`) |
| `EXPLORATORIO` | `mann_kendall: False` | Análisis fuera del camino productivo |
| `DB_URL` | `EDGE_DB_URL` o `credenciales.json` → `postgres.url` | Base de datos |
| `DATOS`, `BRONZE`, `MODELOS`, `CUARENTENA` | `datos/…` | Archivos del gateway y modelos |

## Tablas de la base (PostgreSQL)

| Tabla | Capa | Contenido |
|---|---|---|
| `nodo` | — | Equipos (de `config.NODOS`) |
| `bronze_trama` | Bronze | Cada trama aceptada, clave `(node_id, seq)` |
| `silver_lecturas`, `silver_estado_nodos` | Silver | Lecturas válidas con Kalman; estado de radio y batería |
| `gold_serie_5min` | Gold | Serie por sensor con semáforo y variables del modelo |
| `gold_eventos`, `gold_red`, `gold_bateria_1h` | Gold | Crecidas detectadas, enlaces medidos, batería |
| `gold_predicciones`, `gold_predicciones_hist` | Gold | Predicción vigente e histórica |
| `gold_metricas_modelo`, `gold_validacion_alertas`, `gold_shap_global` | Gold | Validación del modelo |
| `gold_alerta` | Gold | Registro firmado del gateway (cadena verificada) |
| `migracion` | — | Scripts de `central/sql/` aplicados |

## API (`central/api.py`)

`/salud`, `/nodos`, `/red`, `/serie?node_id=&desde=&hasta=`, `/alertas/estado`, `/alertas/registro`, `/alertas/eventos`,
`/predicciones`, `/modelo/metricas`, `/modelo/shap_global` y `POST /central/bronze` (lote del gateway, por mTLS).
Documentación interactiva en `/docs`.

## Comandos

| Qué | Comando |
|---|---|
| Abrir la app | doble clic en `Abrir app.exe` (ventana con botones; en consola, `lanzador/Abrir en consola.cmd` con opciones: `--capa costos`, `--sin-simulacion`, `--situacion lluvia`, `--velocidad 60`, `--red`, `--actualizar-modelo`, `--acceso-directo`) |
| Instalar en un equipo nuevo | Windows: doble clic en `Instalar ViQu-Huawei.cmd` · Linux: `./instalar_huawei.sh` (los dos en la raíz) |
| Revisar que no falte nada | `python -m lanzador.verificar` (enlaces de descarga para lo que falte) |
| Simular en modo 1:1 o una catástrofe | capa 1 → «Iniciar una corrida» · `python -m simulacion.control iniciar --modo real` o `--modo catastrofe --evento 2026-07-santa-gracia` |
| Llevar el modelo reentrenado a otros equipos | `python -m lanzador.empaquetar` y commit de `paquete/` |
| Corrida en vivo | `python -m simulacion.control iniciar --situacion tormenta --factor 60` · `estado` · `detener` |
| Paquete de un nodo | `python -m gateway.aprovisionar --zip 4 nodo_04.zip` |
| Generar historia y entrenar | `python -m central.pipeline historia` |
| Operación (cada 5 min) | `python -m central.pipeline vivo` |
| Gateway en terreno | `python -m gateway.rns_gateway terreno --puerto COM5` |
| API | `uvicorn central.api:app --port 8000` |
| Pruebas | `.venv/Scripts/python -m pytest pruebas` |
| Firmware en el PC | `cmake -S firmware -B firmware/build && cmake --build firmware/build` (WSL) |
| Firmware en la placa | `pio run -t upload` en la carpeta del paquete del nodo (o `pio run -e sensor_supreme -t upload`) |
| Grafo | `python -m herramientas.generar_grafo` |
