# De la simulación al terreno: protocolo TRL 4 → TRL 6

Rama `ViQu-Huawei`. Sale del análisis de madurez (`Investigacion/10_Madurez/ANALISIS_MADUREZ_Y_FALENCIAS.md`).

El software está en TRL 4 y el sistema en TRL 3, porque **no hay ningún equipo real**. Este documento dice qué medir,
con qué herramienta y con qué criterio de aceptación para subir cada nivel. Todas las herramientas escriben en
`datos/sitio/`.

## 0. Modo de operación

| | `VIQU_MODO=simulacion` (por omisión) | `VIQU_MODO=terreno` |
|---|---|---|
| Datos | escenario simulado | solo el gateway real (RNode por USB) |
| Franja del visualizador | «SIMULACIÓN · DATOS SIMULADOS» | «TERRENO · EQUIPOS REALES · MODELO EXPERIMENTAL» |
| API `/estado` | `origen_datos: "simulacion"` | `origen_datos: "terreno"` |

En terreno no se lanza la simulación. El gateway se arranca con el puerto del RNode
(`python -m gateway.rns_gateway --puerto COM7`, o `/dev/ttyACM0` en Linux).

## 1. TRL 4: un nodo y el gateway en la mesa (≈ $250.000; dic 2026 – feb 2027)

| # | Prueba | Herramienta | Criterio de aceptación |
|---|---|---|---|
| 1 | Radar solo, por USB-serie, sin grabar la placa; calibrar el umbral (§9.5 del manual) | `python -m herramientas.banco.radar --puerto COM5 --altura-cm 100` | menos de 1 % sin eco; desviación < 3 mm sobre un blanco fijo |
| 2 | Radar contra huincha a 5 distancias (0,3–2 m) | `herramientas.banco.radar` + `herramientas.banco.contraste` | \|sesgo\| ≤ 1 cm; RMSE ≤ 2 cm |
| 3 | Firmware grabado; una trama real llega a Bronze; una falsificada o repetida va a cuarentena | gateway real + `datos/cuarentena/` | 100 % de las falsas rechazadas |
| 4 | Reposo con amperímetro (powerTimer) | — | ≈ 50 nA (T-Beam + powerTimer) |
| 5 | Descarga con el panel tapado, más de 48 h | `python -m herramientas.banco.energia --csv banco.csv` | `cumple_48h: true` con `prueba_suficiente: true` |
| 6 | Corte de energía a mitad de un ciclo | — | el `seq` nunca se repite (`FLAG_REINICIO`) |
| 7 | **Pérdida de señal**: apagar el nodo con lluvia simulada en el pluviómetro (balde) | registro de alertas del gateway | «ROJO por pérdida de señal» antes de 5 min en modo rápido; sin lluvia, solo «verificar equipo» |
| 8 | Prueba cruzada C++ ↔ Python de la trama | `pruebas/test_telemetria.py` con el firmware de PC compilado | la prueba omitida pasa |

**Evidencia para declarar TRL 4:** una trama real en Bronze, la tabla del contraste del radar y la curva de descarga.

## 2. TRL 5: instalación temporal en la quebrada (mar – abr 2027, sin necesidad de lluvia)

Propuesta del evaluador externo (P14): se sube con equipos portátiles, se mide durante días y se desmonta.

| # | Prueba | Herramienta | Criterio |
|---|---|---|---|
| 1 | RSSI, SNR y PDR de cada salto (Valle Lambert → repetidor → Cerro Grande) | `python -m herramientas.banco.enlace` | PDR ≥ 95 %; margen p10 ≥ 10 dB (`cerrado: true`); comparar con `geo/red_piloto.json` |
| 2 | ¿N03 llega al gateway sin repetidor? (punto único de falla) | ídem, con el repetidor apagado | si cierra, ruta de respaldo |
| 3 | Ruido de fondo del geófono, 2–4 semanas (tránsito de la D-201) | `python -m herramientas.banco.geofono --csv ruido.csv --escribir` | umbrales nuevos en `datos/sitio/umbrales.json` **y** en `firmware/src/ConfigNodo.h` |
| 4 | Sección del cauce bajo cada sensor y cota del punto a proteger | `python -m herramientas.umbrales_sitio --nodo 3 --seccion s.csv --cota-dano 112.4 --escribir` | umbrales de nivel del sitio (la API muestra la fuente) |
| 5 | Humedad: 3–5 muestras gravimétricas por sonda | `python -m herramientas.banco.humedad --csv h.csv --nodo 1` | RMSE ≤ 3 % de humedad volumétrica |
| 6 | Caja IP67 al sol varios días | — | sin condensación; temperatura interna anotada |

## 3. TRL 6: piloto en la temporada de lluvias (may – ago 2027)

| # | Qué | Cómo |
|---|---|---|
| 1 | Nivel real con verdad de terreno | regla limnimétrica y cámara con hora sincronizada en la sección del radar; `herramientas.banco.contraste` en cada evento |
| 2 | Reentrenar con datos reales | `VIQU_MODO=terreno`; métricas separadas por origen (real / simulado); los datos reales **nunca** entran al conjunto de entrenamiento de su propio evento |
| 3 | Falsas alarmas y omisiones reales | registro de alertas firmado + bitácora del COGRID + etiquetas Sentinel-1 (DATOS_MODELO §6) |
| 4 | Desfase N01 → N03 | celeridad real de la onda (`config.ONDA`) y velocidad del frente (`VELOCIDAD_FLUJO_MS`) |
| 5 | Lluvia contra la estación CEAZA vecina | sesgo del pluviómetro de balancín en intensidades altas |

## 4. Calibración de la humedad (detalle)

Cilindro de volumen conocido (p. ej. 100 cm³) junto a la sonda. Se pesa húmedo, se seca 24 h a 105 °C y se pesa seco:
θv = (m_húmeda − m_seca) / V. Se anota la lectura cruda del sensor en el mismo momento. Hacen falta muestras con suelo
seco, intermedio y húmedo (regar el sitio).

## 5. Trama V2 (pendiente, requiere firmware)

La isoterma 0 °C (falencia C3) necesita la temperatura del **aire** a la cota del nodo: un DS18B20 en un protector de
radiación, aparte del que compensa el ultrasónico. La trama V1 (24 B) no tiene campo libre. La V2 debe:
- agregar `temp_aire` (2 B, décimas de °C con signo);
- subir la versión del formato;
- actualizar a la vez `firmware/lib/telemetria/`, `comun/telemetria.py` y `docs/TRAMA.md`.

El modelo ya usa `temp_aire_c` si la serie la trae (`central/modelo.py` → `comun/isoterma.py`). Mientras no exista,
puede cargarse la temperatura de la estación CEAZA vecina, fuera de línea.
