# Cómo funciona el sistema, paso a paso

Secuencia completa, desde que la lluvia cae en la quebrada hasta que el operador del COGRID ve la alerta, y qué
corre en cada equipo. Al final, la revisión frente a la simplificación que pidió el diagnóstico (sobreingeniería).

```
 NODO SENSOR (×2)           REPETIDOR             GATEWAY (terreno)                         CENTRAL (INACAP)
 mide, arma 24 B ──LoRa──▶ reenvía ──LoRa──▶ verifica → Kalman + reglas → registro ──HTTPS──▶ Silver/Gold → modelo
 powerTimer, LiFePO4       escucha siempre     del operador (< 1 ms)        mTLS 1.3     PostgreSQL → panel / API
                                               Bronze + cola persistente
```

En el piloto, el gateway y la central son el mismo notebook de INACAP. En terreno, el gateway es un mini-PC de 5 a 12 W
en un recinto cerrado y la central es un servidor.

**Carpetas:** `firmware/` (nodos), `gateway/`, `central/`, `visualizacion/`, `simulacion/` y `comun/`. **Una sola base
de datos:** PostgreSQL, en la central. La app se abre con `Abrir app.exe`.

**Mientras no haya hardware (corrida en vivo):** los pasos 1 a 16 (nodos, repetidor y gateway) corren simulados en
`simulacion/en_vivo.py`, con la misma lógica del firmware, el mismo modelo de enlace y el mismo código del gateway
(`gateway/ingesta.py`, `gateway/capa_critica.py`, `gateway/reenvio.py`); la entrega a la central llama a la misma función
que `POST /central/bronze`. Los pasos 17 a 22 corren de verdad en este equipo (`python -m central.pipeline vivo
--desde …`): Silver y Gold se recalculan solo desde el inicio de la corrida, cada 10 s. `simulacion/control.py` inicia,
pausa y detiene ambos procesos; la hora del escenario empieza dos días después de la historia de entrenamiento.

## 0. Antes de operar (una vez)

| Paso | Qué | Dónde |
|---|---|---|
| 0.1 | Generar la clave maestra (solo en el gateway) y la clave derivada de cada nodo; obtener el hash del gateway | `python -m gateway.aprovisionar` |
| 0.2 | Grabar el firmware con `NODE_ID`, `HASH_GATEWAY` y `CLAVE_NODO` | `pio run -e sensor_supreme -t upload` |
| 0.3 | Calibrar el umbral del radar con el radomo puesto; calibrar el SEN0193 con muestras del suelo del sitio | HARDWARE.md §3 |
| 0.4 | Grabar el firmware RNode en el T-Beam del gateway | `rnodeconf --autoinstall` |
| 0.5 | Emitir los certificados (CA del proyecto, central, gateway) y fijar la huella de la central | RETICULUM.md §4 |
| 0.6 | Entrenar el modelo en la central con la historia simulada + tormentas reales de CEAZA-Met | `python -m central.pipeline historia` |

## 1. Nodo sensor: un ciclo (cada 5 min en seco, cada 1 min en modo rápido)

1. **Despertar.** El RTC RV-3028-C7 de la powerTimer cumple su cuenta y conecta la batería al T-Beam. También despierta
   antes si se corta el cable de ruptura o cae un pulso del pluviómetro (`EXT_INT`).
2. **Arranque** (`HalEsp32::iniciar`):
   - deja `PWR_OFF` en bajo (que no se corte mientras trabaja);
   - lee la marca del temporizador del RTC para saber por qué despertó;
   - toma la hora del RTC;
   - si fue un pulso de lluvia, lo cuenta.
3. **Medir** (`NodoApp::ciclo_sensor`), unos 5 s en total:
   - nivel con el radar HLK-LD2413: 2,5 s de estabilización y la mediana del segundo siguiente. Si no hay eco, el
     JSN-SR04T compensado por el DS18B20, con su flag;
   - lluvia (pulsos × 0,2 mm), humedad (SEN0193), batería y cable;
   - 1 s de geófono, comparado con los umbrales amarillo y rojo.
4. **Decidir el ritmo.** Pasa a modo rápido por 30 min si el nivel cambió más de 4 cm, si llovió en el intervalo, si
   hay vibración o si se acaba de cortar el cable.
5. **Armar la trama** de 24 B: `node_id | seq | timestamp | batería | distancia | lluvia | humedad | flags | MAC`. El
   `seq` sale de la reserva en NVS, así que nunca se repite. La trama va a la cola de pendientes (TRAMA.md).
6. **Enviar por Reticulum:**
   - si no tiene la ruta guardada, la pide al gateway;
   - espera entre 0 y 2 s al azar y envía un paquete cifrado a `edgeiot.telemetria` (131 B, 1,35 s en el aire con
     SF10);
   - las tramas críticas (cable cortado o vibración fuerte) piden prueba de entrega y se reintentan hasta 3 veces.
7. **Dormir.** Guarda el estado en NVS.
   - En seco: programa el RTC y levanta `PWR_OFF`; el nodo queda en ~50 nA.
   - En modo rápido: deep sleep (~0,6 mA), con el pluviómetro contando pulsos.

## 2. Repetidor (siempre escuchando)

8. Recibe el paquete del sensor y, como nodo de **transporte** de Reticulum, lo reenvía hacia el gateway sin
   descifrarlo (147 B, 1,48 s). Cada 15 min envía su propio latido (`FLAG_REPETIDOR`), con la batería.

## 3. Gateway: decisión local en menos de 1 ms, sin Internet

9. **Recibir.** El T-Beam con firmware RNode entrega el paquete por USB. Reticulum lo descifra y llama a
   `Gateway.al_recibir` con el RSSI, el SNR y los saltos.
10. **Verificar** (`gateway/ingesta.py`). Se rechaza, a cuarentena con el motivo, si:
    - el largo no es 24 B o el nodo no está registrado;
    - el MAC del nodo no calza;
    - usa bits reservados;
    - la hora está en el futuro;
    - el `seq` no avanza sobre el último aceptado. Se toleran 64 tramas desordenadas medidas hace menos de 1 h. El
      último `seq` de cada nodo se guarda en disco.

    Las copias que llegan por dos rutas de la malla se descartan en silencio.
11. **Decidir** (`gateway/capa_critica.py`):
    - filtro de Kalman del nivel; un salto brusco se acepta de inmediato solo con respaldo del geófono o el cable, y si
      no, cuando se mantiene 3 lecturas;
    - subida en 15 min y lluvia de la última hora;
    - reglas del semáforo (verde / amarillo / rojo / gris), con histéresis para bajar;
    - umbral regional de lluvia (Mardones, 2019) con la lluvia del día y del anterior. Su isoterma 0 °C ya no es fija
      (2.500 m): la central baja al gateway la isoterma **pronosticada** (Open-Meteo, modelo) en la respuesta de cada
      envío, y el gateway usa la mayor de las horas a ±12 h. Sin pronóstico vigente usa una **conservadora** de
      3.000 m; recorta a 3.500 m (tope de calibración) y no evalúa el umbral con menos de 10 mm entre los dos días.
      Informa P con su rango según la banda de isotermas posibles (`comun/isoterma.IsotermaOperativa`). Motivo: la
      lectura completa de la literatura mostró que la isoterma varía de ≈ 600 m a ≈ 4.000 m entre tormentas y con
      el coeficiente de Mardones cambia P de 0,08 a 0,52 con 30 mm (pieza U12). Es la única información externa en
      operación, y el gateway no depende de ella.
12. **Coherencia del rojo.** Si un rojo no tiene ni respaldo físico, ni lluvia en la quebrada, ni un vecino en amarillo
    o más, queda como **«ROJO sin confirmar»** (posible sensor dañado o manipulado). Se confirma cuando aparece la
    evidencia.
13. **Registrar para el operador.** Cada cambio de estado va al registro de alertas encadenado con HMAC, con el
    mensaje y la acción sugerida:
    - rojo: «informar al encargado comunal de emergencias (COGRID): evaluar la activación del protocolo del Plan
      Comunal de Emergencia»;
    - sin confirmar: «verificar el sensor».

    **No hay difusión a la población** (Ley 21.364).
14. **Prueba de entrega.** Si la trama era crítica, el gateway devuelve la prueba de entrega (`PROVE_APP`).
15. **Volcar** (cada 5 s):
    - Bronze en Parquet, por fecha;
    - la misma tanda a la cola persistente hacia la central;
    - el último `seq` de cada nodo;
    - el estado del gateway (`estado_gateway.json`).

## 4. Gateway → central: almacenar y reenviar (un solo camino)

16. **Enviar.**
    - Un hilo vacía la cola por lotes de 500 por HTTPS con TLS 1.3, certificado de cliente (mTLS) y huella fijada de
      la central (`gateway/reenvio.py`).
    - Si no hay enlace, reintenta con espera creciente, hasta 10 min. El cursor solo avanza cuando la central confirma.
    - Es el **único** camino de datos: Reticulum solo corre en la malla LoRa.
17. **Recibir en la central.** `POST /central/bronze` (`central/api.py`) inserta el lote directo en PostgreSQL
    (`bronze_trama`, clave `(node_id, seq)`), así que un lote repetido no duplica nada. En el piloto (un solo
    notebook), `python -m central.pipeline procesar` carga el Bronze local del gateway.

## 5. Central: analítica sobre PostgreSQL (cada 5 min con `python -m central.pipeline vivo`)

18. **Silver** (`central/silver.py`):
    - lee `bronze_trama`;
    - valida rangos y deduplica por `(node_id, seq)` y `(node_id, timestamp)`;
    - aplica el mismo Kalman del gateway, para que el histórico dé lo mismo que en línea;
    - escribe `silver_lecturas` y `silver_estado_nodos`.
19. **Gold** (`central/gold.py`): serie de 5 min por sensor, semáforo recalculado, eventos y estado de la red
    (`gold_serie_5min`, `gold_eventos`, `gold_red`).
20. **Predicción** (`central/modelo.py`), **un modelo por horizonte** (15, 30, 60 y 120 min):
    - nivel proyectado con XGBoost y su explicación SHAP;
    - pre-alerta roja cuando el nivel proyectado supera el umbral elegido para precisión ≥ 90 % (`gold_predicciones`).
21. **Registro de alertas** (`central/carga.py`): el del gateway entra a `gold_alerta` solo si su cadena HMAC verifica
    completa.

## 6. Lo que ve el operador

22. **App Streamlit por capas** (`Abrir app.exe` → `visualizacion/abrir.py` → `visualizacion/app.py`), una por
    público, con componentes nativos y las pautas de `visualizacion/ui.py`:
    - **Inicio:** estado de la simulación y de la quebrada, y una tarjeta por vista.
    - **1 · Red y equipos** (equipo técnico): simulación en vivo de cada equipo (desconectar equipos, cortar el enlace
      con la central), topología, conectar nodos nuevos con su código, manual de la trama y decodificador.
    - **2 · Datos y modelo** (ingeniería de datos): camino del dato en vivo de los nodos a las alertas, últimas filas de
      cada etapa, calidad y validación frente a los criterios del informe.
    - **3 · Operación** (operadores COGRID / SENAPRED): mapa con la red por estado y panel con estado, predicción con
      SHAP y alertas; nivel con umbrales, lluvia, humedad, K y P del Kalman; reproducción de eventos.
    - **4 · Resumen para la autoridad** (jefatura del COGRID): semáforo «¿hay que actuar?» y pasos del protocolo.
    - **Costos y gasto** (gestión): inversión, operación y total a 1, 5 y 10 años por fase (docs/COSTOS.md).
23. **API REST** (`uvicorn central.api:app`) para otros sistemas.

## 7. Entrenamiento (en la central, fuera de línea)

24. `python -m herramientas.descarga_ceaza` (lluvia de CEAZA-Met, 67 estaciones, 2004–2026, con control de calidad) y
    el **análisis histórico** que hace el programa (`central/historico.py`, capa 2 → «Análisis histórico»): tormentas,
    eventos regionales, Gumbel y Mann-Kendall, umbral de lluvia frente a los eventos documentados (detección y falsas
    alarmas) y la elección de las tormentas reales para entrenar.
25. `python -m central.pipeline historia` (vuelve a correr el análisis histórico):
    - 180 días sintéticos + una tormenta real por evento regional del entorno del piloto (hasta 60) → escenario
      físico (sin base, los 16 hietogramas de `herramientas/historial_lluvia.py`);
    - simulación por lotes con la misma lógica del nodo, la malla y el gateway;
    - Silver/Gold → validación anidada por eventos → modelos y `metricas.json`;
    - los modelos entrenados se copian al equipo que predice.

---

## Revisión frente al diagnóstico: ¿se cumplió la simplificación?

El diagnóstico (pp. 8, 26 y 29) calificó la arquitectura de datos del borde como **«severa sobre-ingeniería»**: MinIO +
PostgreSQL/PostGIS + DuckDB + Delta Lake + Arrow + Airflow + Docker en el gateway (4–6 GB de RAM, 35–90 W). Pidió un
gateway de 5–12 W sin servidores de base de datos y sacar los exploratorios del camino productivo.

| Recomendación del diagnóstico | Estado | Dónde |
|---|---|---|
| Sin MinIO, sin Delta Lake | ✅ no existen | — |
| Sin Airflow | ✅ un orquestador de ~70 líneas (`central/pipeline.py`) o cron | `central/pipeline.py` |
| Gateway sin servidores de base de datos | ✅ el gateway guarda Parquet y su cola en archivos; no corre ninguna base | `gateway/` |
| **Una sola base de datos** | ✅ PostgreSQL en la central (sin DuckDB ni SQLite, sin copias Parquet de Silver/Gold). PostGIS opcional | `comun/almacen.py`, `central/sql/` |
| Docker no obligatorio | ✅ opcional (`docker-compose.yml`) | — |
| Gateway de 5–12 W | ⚠️ diseñado para eso (Python + Reticulum + archivos), **sin medir** | `config.GATEWAY` |
| Exploratorios fuera: método racional, Sentinel-2, IMERG, ALOS | ✅ eliminados del código | — |
| Gumbel y Mann-Kendall fuera del camino productivo | ✅ solo en el análisis histórico fuera de línea; Mann-Kendall sobre el nivel en vivo, apagado (`config.EXPLORATORIO`) | `central/historico.py`, `central/gold.py` |
| Sin canal abierto de radioaficionados en la malla | ✅ eliminado | — |
| Una sola herramienta de visualización (Streamlit) | ✅ con componentes nativos; se eliminaron el visor web de 4 capas y la página HTML/JS propia | `visualizacion/` |
| Alcance núcleo | ✅ de ~29.500 a ~8.000 líneas de código | — |

**Simplificaciones aplicadas** (2026-11-06), que antes figuraban como pendientes:

| Antes | Ahora |
|---|---|
| Regresión + clasificador por horizonte; la alerta usaba el que detectaba más (siempre la regresión) | **Un modelo por horizonte**: la alerta sale del nivel proyectado. El entrenamiento toma la mitad del tiempo |
| Dos caminos a la central: Reticulum por TCP con IFAC y HTTPS con mTLS | **Un camino**: HTTPS con mTLS 1.3 y huella fijada. Reticulum solo en la malla LoRa |
| DuckDB en el pipeline + PostgreSQL en la central + copias Parquet de Silver y Gold | **Una base**: PostgreSQL 17 (servicio de Windows). El gateway solo guarda archivos |
| Panel operativo en HTML/JS propio (592 líneas) embebido en Streamlit | **Componentes nativos** de Streamlit (`visualizacion/operativo.py`) |
| Carpetas `simulador/`, `pipeline/`, `analitica/`, `api/`, `dashboard/`, `panel/` | **`simulacion/`, `central/`, `visualizacion/`** (más `gateway/`, `firmware/` y `comun/`) |

**Qué corre en cada equipo:**

| Equipo | Qué corre |
|---|---|
| Nodo sensor / repetidor | firmware C++ (microReticulum, sensores, powerTimer) |
| Gateway | Reticulum (Python) + verificación + capa crítica + Parquet + cola; **sin base de datos** |
| Central | PostgreSQL + Silver/Gold + modelo + API + app Streamlit |
| Solo desarrollo (no va a terreno) | simulación por lotes, firmware en PC, aire LoRa virtual |

**Lo que todavía queda por cerrar:** medir el consumo real del gateway (5–12 W) en terreno.

**Lo que no es sobreingeniería, aunque sume piezas.** Todo lo siguiente lo pidió el diagnóstico como mitigación de
riesgos, no como funcionalidad extra:
- powerTimer, geófono, cable y DS18B20;
- registro HMAC, mTLS y `seq` monotónico;
- coherencia del rojo.

La simulación y el firmware en PC son herramientas de prueba que no se instalan en terreno.
