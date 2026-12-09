# Datos para mejorar el modelo: qué base necesitamos y cómo conseguirla

El modelo ya cumple la precisión pedida (≥ 90 % en la alerta roja), pero tiene dos límites que no se resuelven con
algoritmos. Este documento dice qué información falta, para qué sirve cada dato, cómo construir la base y cómo
obtenerla. En operación el sistema no usa información externa: estos datos son para **entrenar, calibrar y validar**.
Única excepción, acotada: la **isoterma 0 °C pronosticada** del umbral regional (`config.ISOTERMA_OPERACION`). La
central se la baja al gateway cuando hay enlace; sin ella el gateway decide igual con una isoterma conservadora
(3.000 m), más prudente que la de referencia. Ver `docs/FUNCIONAMIENTO.md` §3.

## 1. Por qué el modelo no mejora más con lo que tiene

**Experimentos del 2026-11-05.** Validación anidada por eventos, misma meta de precisión ≥ 90 %, alerta roja.

| Variante | 60 min (precisión / detección) | 120 min (precisión / detección) |
|---|---|---|
| Modelo actual | 92,2 % / 88,3 % | 94,4 % / 36,5 % |
| Sobreponderar instantes de crecida (datos inflados en cero) | 91,0 % / 89,5 % | 93,7 % / 26,7 % |
| Regresión por cuantil 0,8 | 95,4 % / 84,3 % | 89,7 % / 35,2 % |
| Regresión por cuantil 0,9 | 94,7 % / 82,7 % | 85,9 % / 9,9 % |
| Dinámica de la tormenta (lluvia acumulada, horas de lluvia, tendencias) | 93,4 % / 87,6 % | 94,7 % / 30,8 % |
| **Cabecera a 25 km en vez de 7 km** (simulado) | 93,4 % / 89,8 % | 94,0 % / 33,7 % |

**Con la lluvia real del entorno del piloto (2026-11-06, Etapa 11).** El programa elige la lluvia de entrenamiento:
54 secuencias de CEAZA-Met a ≤ 25 km del piloto (antes, 16 tormentas fijas de estaciones del interior, más intensas).
Con lluvia representativa hay menos aluviones y la detección baja; la precisión se mantiene cerca de la meta.

> **Corrección (2026-12-05, pieza U17 de la lectura completa).** «Representativa» era demasiado: en tormentas
> convectivas la lluvia de una estación vale para un punto solo a ≈ 2–3 km, y a 10–11 km el pico de caudal puede
> errar hasta −70 %. La estación CEAZA más cercana está a ≈ 7 km, así que esta lluvia es **contexto regional**: sirve
> para totales y para la frecuencia de tormentas, no para el pico en la quebrada. Ahora cada tormenta real lleva la
> distancia de su estación y una banda (local ≤ 3 km, cercana ≤ 10 km, regional; `config.HISTORICO`), y las métricas
> de la alerta se informan también por banda (`historicas_ceaza_cercana`, `historicas_ceaza_regional`). Las de abajo
> no cambian hasta reentrenar. Lo que resuelve la brecha es medir: un pluviómetro por nodo (N01 y N03 como mínimo),
> que es la lluvia con que el gateway decide en operación. Matiz: la región llueve sobre todo en temporales frontales,
> más uniformes que las tormentas convectivas de esos estudios.


| Horizonte | Antes (16 tormentas del interior): precisión / detección | Ahora (54 del entorno del piloto) |
|---|---|---|
| 15 min | 92,7 % / 99,1 % | 90,0 % / 93,3 % |
| 30 min | 93,3 % / 97,8 % | 89,4 % / 81,8 % |
| 60 min | 92,2 % / 88,3 % | 92,9 % / 63,2 % |
| 120 min | 94,4 % / 36,5 % | 78,3 % / 13,4 % |

El simulador reproduce el único evento documentado de la zona (Santa Gracia, 18-07-2026) y no simula aluviones sin
registro con las otras 53 lluvias reales. Los números de antes eran más altos porque el modelo veía tormentas que no
corresponden al clima del piloto. Lo que sigue limitando es la información: un evento real documentado.

Ningún cambio de algoritmo ni de variables mueve la detección a 120 min. La información para anticipar 2 h no está
en lo que miden hoy los nodos, por dos razones:

1. **Física:** a 2 h el nivel depende de lluvia que todavía no cae (diagnóstico pp. 9–10). Con la cabecera a 7 km,
   la crecida tarda unos 23 min en llegar a la salida, y en la simulación la mayoría de los rojos de la salida se
   forman con la lluvia de su propia subcuenca.
2. **Datos:** el nivel con que se entrena es **simulado**. Las 16 tormentas reales de CEAZA-Met aportan la lluvia,
   pero el nivel de esas tormentas lo calcula el modelo hidrológico del simulador. Las métricas miden qué tan bien el
   modelo aprende al simulador, no a la quebrada real.

Mejorar exige, en orden: nivel real (para que las métricas valgan), más tormentas reales (para que el modelo vea
variedad) y la geometría real de la quebrada (para que el simulador se parezca a ella).

## 1B. Umbral regional de lluvia y nueva regla del umbral de alerta (2026-11-11)

**Fuente regional.** Mardones, P. (2019). *Análisis estadístico de precipitaciones desencadenantes de flujos de detritos
en la Región de Coquimbo*. Memoria de Geología, Universidad de Chile (PDF en la raíz del repositorio). Sobre el
catastro de remociones en masa del SERNAGEOMIN (Alfaro et al., 2018) identifica 7 eventos con flujos (24-03-1992,
18-06-1997, 23-04-2004, 15-02-2006, 24/25-03-2015, 11/13-05-2017 y 26-06-2017; tabla 5.1, p. 44) y ajusta una
regresión logística con 224 casos (95,1 % bien clasificados; tabla 5.18, p. 74):

    ln(P / (1 − P)) = −17,094 + 0,005·I0 + 0,072·Pd + 0,209·Pac1          (ec. 5.2, p. 76; ec. 7.1, p. 89)

con I0 la isoterma 0 °C [m], Pd la lluvia del día y Pac1 la del día anterior [mm]. Con la isoterma de referencia
(2.500 m) y sin lluvia previa, P = 0,5 pide 64 mm en el día; con 18 mm el día anterior bastan 12 mm. Queda en
`config.UMBRAL_REGIONAL` y `config.prob_flujo_regional()`.

**Qué se hizo con ella.**

1. **Eventos documentados** (`central/sql/024_eventos_regionales_mardones.sql`): los 7 eventos (10 filas, porque el de
   mayo de 2017 afectó a 4 comunas), cada uno con la fuente primaria que cita la memoria. Coordenadas de la localidad
   (aproximadas). En `historico.evento` pasaron de 1 a 11 filas; 4 eventos regionales de la serie CEAZA (2004–2026)
   quedan con un evento documentado (2015, mayo y junio de 2017 y julio de 2026). Los de 2004 y 2006 no cruzan con
   ninguna estación a ≤ 25 km con tormenta catalogada (≥ 10 mm), y los de 1992 y 1997 son anteriores a la red.
2. **Umbral regional en el análisis histórico** (`central/historico.py`, capa 2 → «Análisis histórico»): se evalúa
   junto a los umbrales publicados y a la regla de disparo del simulador, en la zona del piloto y en toda la región.
   Resultado en la región (201 eventos regionales, 4 con evento documentado):

   | Umbral | Aciertos | Omisiones | Falsas alarmas |
   |---|---:|---:|---:|
   | **Mardones (2019), P ≥ 0,5** | 4 | 0 | **45** |
   | Regla del simulador (≥ 9 mm en 1 h) | 4 | 0 | 70 |
   | Guzzetti et al. (2008) | 4 | 0 | 192 |
   | Caine (1980) | 2 | 2 | 11 |

   El umbral regional es el que mejor separa la lluvia con y sin flujo documentado. Las «falsas alarmas» son cotas
   superiores: el catálogo está incompleto y un evento sin registro cuenta como falsa alarma. La regla del simulador
   dispara con más lluvias que el umbral regional; en la simulación la frena la condición de humedad del suelo, que
   el registro no tiene. Recalibrar el simulador sigue siendo decisión del equipo (§6, «Decisión sobre el simulador»).
3. **Dos variables nuevas en el modelo** (`central/modelo.py`): `lluvia_ant1d_mm` (lluvia de las 24 h anteriores a
   las últimas 24 h) y `prob_flujo_regional` (la ecuación de arriba con la lluvia del nodo). No es información externa:
   se calcula con lo que mide el pluviómetro del nodo. En SHAP se explican juntas como «Umbral regional de lluvia».
4. **Regla del umbral de alerta.** Antes: el menor umbral con precisión ≥ 90 % + 3 % de margen en pliegues internos.
   Esa regla era inestable (pocos rojos por pliegue) y otras reglas la superaban en precisión **y** detección a la vez.
   Ahora: el umbral que **maximiza F1** en los pliegues internos (`modelo.umbral_f1`). La meta de precisión ≥ 90 % se
   sigue informando en los criterios.

**Experimento** (validación anidada por eventos, mismos datos, 2026-11-11; precisión / detección de la alerta roja):

| Horizonte | Regla anterior, variables de antes | F1, variables de antes | F1 + variables regionales |
|---|---|---|---|
| 15 min | 89,4 % / 91,1 % | 98,8 % / 89,6 % | 98,0 % / 92,2 % |
| 30 min | 92,6 % / 79,6 % | 96,5 % / 81,0 % | 96,5 % / 81,8 % |
| 60 min | 91,1 % / 61,0 % | 95,2 % / 66,5 % | 94,2 % / 66,2 % |
| 120 min | 82,4 % / 15,6 % | 86,1 % / 34,6 % | 90,5 % / 35,3 % |

Las variables regionales bajan además el error del nivel en eventos en los 4 horizontes (MAE 0,477 → 0,461;
0,765 → 0,761; 1,522 → 1,500; 3,084 → 3,000 cm).

**Modelo reentrenado** (`datos/modelos/metricas.json`, 2026-11-11; solo la historia, sin las corridas en vivo):

| Horizonte | Antes: precisión / detección | Ahora: precisión / detección | Falsas alarmas (FP) | CSI antes → ahora |
|---|---|---|---|---|
| 15 min | 90,0 % / 93,3 % | **98,8 % / 90,3 %** | 28 → 3 | 0,845 → 0,893 |
| 30 min | 89,4 % / 81,8 % | **94,9 % / 82,9 %** | 26 → 12 | 0,746 → 0,794 |
| 60 min | 92,9 % / 63,2 % | **93,7 % / 65,8 %** | 13 → 12 | 0,603 → 0,630 |
| 120 min | 78,3 % / 13,4 % | **91,3 % / 35,3 %** | 10 → 9 | 0,129 → 0,342 |

La precisión cumple la meta (≥ 90 %) en los 4 horizontes (antes fallaba en 15, 30 y 120 min). A 15 min la detección
baja 3 puntos (8 omisiones más de 269 instantes en rojo): F1 pesa por igual falsas alarmas y omisiones. Si el equipo
prefiere priorizar la detección (las omisiones son lo más grave), basta con cambiar F1 por F2 en `umbral_f1`. La tasa
de falsos negativos sigue sobre el 5 % pedido en todos los horizontes, igual que antes. **Todo esto se mide contra el
simulador** (§1): el nivel de entrenamiento sigue siendo simulado.

**Referencias de esta sección**

- Alfaro et al. (2018). Catastro de remociones en masa de la Región de Coquimbo (SERNAGEOMIN), citado en Mardones (2019); referencia completa en su bibliografía (p. 91).
- Caine, N. (1980). The rainfall intensity-duration control of shallow landslides and debris flows. *Geografiska Annaler A*, 62(1–2), 23–27.
- Guzzetti, F., Peruccacci, S., Rossi, M. y Stark, C. P. (2008). The rainfall intensity–duration control of shallow landslides and debris flows: an update. *Landslides*, 5(1), 3–17.
- Mardones, P. (2019). *Análisis estadístico de precipitaciones desencadenantes de flujos de detritos en la Región de Coquimbo*. Memoria de Geología, Universidad de Chile.
- Fuentes primarias de cada evento, citadas en Mardones (2019) y anotadas en `historico.evento`: Hauser (2000, 2004), SERNAGEOMIN (2015), Naranjo y Landon (2006), Alfaro et al. (2017), Opazo y Velásquez (2015), Sepúlveda et al. (2017).

## 2. La base: qué datos hacen falta

| # | Dato | Para qué en el modelo | Resolución mínima | Período | Fuente | Cómo se obtiene | Estado |
|---|---|---|---|---|---|---|---|
| 1 | **Nivel y lluvia medidos en la quebrada piloto** (radar + pluviómetro del propio nodo) | La única serie de **nivel real** en una quebrada secundaria: entrenar y validar con datos de terreno | 5 min | desde la instalación (al menos una temporada de lluvias, mayo–agosto) | piloto del proyecto | instalar N01/N03 y el gateway; regla limnimétrica y fotos o video como referencia | falta (Etapa de terreno) |
| 2 | **Caudal y altura horarios de la DGA** en las estaciones fluviométricas de la región | Calibrar el modelo hidrológico (lluvia → nivel) con crecidas reales; transferencia a quebradas sin datos (Ma et al., 2021) | 1 h | 2004–2026 (todos los eventos con lluvia) | DGA (Elqui en Algarrobal desde 1948, Quebrada Larga en el Limarí, etc.) | [BNA Consultas](https://snia.mop.gob.cl/BNAConsultas/reportes) a mano (Excel), Ley de Transparencia o convenio con la DGA regional | **programa listo, faltan los datos**: `herramientas/descarga_dga.py` los carga (Excel o CSV) y `central/historico.py` §8 los analiza (§6) |
| 3 | **Lluvia horaria de CEAZA-Met, todas las estaciones y años** | Pasar de 16 a cientos de hietogramas reales para entrenar; tormentas convectivas cortas, no solo frontales | 1 h | 2004–2026 | CEAZA-Met (servicio web público) | `herramientas/descarga_ceaza.py` | **hecho** (67 estaciones, 2004–2026, con control de calidad; §4A) |
| 4 | **Lluvia diaria de estaciones, 1976–2025 (CR2)** | Frecuencia de tormentas y períodos de retorno del generador sintético; umbrales climatológicos | diaria | 1976–2025 | CR2 Explorador Climático / CR2MET | descarga manual en [explorador.cr2.cl](https://explorador.cr2.cl) (rechaza la descarga automática); CR2MET en Zenodo | falta (convertidor pendiente) |
| 5 | **Catastro de remociones en masa (SERNAGEOMIN)** | Días con y sin flujos de detritos reales: medir **falsas alarmas** y rotular eventos | por evento | 1991–2026 | SERNAGEOMIN (servicio ArcGIS) | consulta REST (no respondió desde la red de este PC: probar desde INACAP) o solicitud formal | **parcial**: los 7 eventos con flujo del catastro, vía Mardones (2019) (§1B); falta la capa completa con los días sin flujo |
| 6 | **Geometría de la quebrada piloto**: modelo de elevación, área, pendiente, largo del cauce, tiempo de concentración | Parámetros del modelo hidrológico y del tránsito cabecera → salida (`km_cauce`, velocidad del flujo) | 12,5–30 m | — | ALOS PALSAR 12,5 m (ASF) o Copernicus GLO-30 | descarga abierta; delimitar la cuenca con QGIS o `pysheds` | falta |
| 7 | **Suelo y cobertura** de la cuenca piloto | Coeficiente de escorrentía y capacidad de infiltración del modelo hidrológico | 1:50.000 | — | CIREN, IDE Chile | descarga abierta o solicitud | falta |
| 8 | **Humedad del suelo calibrada** (SEN0193 contra muestras gravimétricas) | Que la variable «humedad» del modelo sea humedad volumétrica real del sitio | puntual | al instalar | piloto | 3–5 muestras de suelo secadas al horno por sonda (diagnóstico p. 7) | falta |
| 9 | **Eventos reportados** (SENAPRED, municipios, prensa) | Fecha, hora y lugar de activaciones de quebradas para cruzar con los datos 2–5 | por evento | 1997–2026 | SENAPRED, municipios, prensa, Mardones (2019) | Ley de Transparencia a SENAPRED; recopilación manual | parcial: 11 filas en `historico.evento` (Santa Gracia 2026 + 7 eventos de Mardones, 2019) |
| 10 | **Quebradas activadas en un evento, mapeadas con radar satelital** (Sentinel-1, método de Cabré et al., 2023) | Etiquetas «corrió / no corrió» de decenas de quebradas en el mismo evento, con la lluvia CEAZA de esos días: detección **y falsas alarmas** con datos reales de la región | por quebrada | eventos 2015–2026 (primero 17–18-07-2026) | Copernicus / ASF (abierto) | descargar el par de imágenes antes y después del evento y medir la pérdida de coherencia por cauce (§6) | falta |
| 11 | **Lluvia y respuesta de cuencas chicas y empinadas análogas** (Walnut Gulch, USGS, iMHEA, ramblas SAIH) | **Calibrar el simulador** (`simulacion/hidrologia.py`): cuánto y qué tan rápido sube el nivel en cuencas con tiempo de concentración < 45 min. No sirve para la validación final (§6) | 1–15 min | según la fuente | ver §6 | descarga abierta o solicitud | falta |
| 12 | **Lluvia que produjo o no aluvión, evento por evento** (base del USGS de flujos tras incendios; NASA Global Landslide Catalog) | Entrenar y contrastar el umbral «¿esta lluvia produce aluvión?» con cientos de casos rotulados | 15 min / por evento | 2000–2026 | USGS ScienceBase, NASA (abiertos) | descarga | falta |
| 13 | **Señal de los sensores en flujos reales** (Illgraben, Gadria, Chalk Cliffs; sismómetros del CSN el 18-07-2026) | Umbral del geófono SM-24 y forma del salto de nivel en el radar: validan la **capa crítica**, no el modelo | segundos | por evento | WSL, USGS, CSN | publicaciones, solicitud o FDSN (⚠ por confirmar) | falta |

**Prioridad:** 1 y 2 (nivel real) > 10 (etiquetas reales de la región, automatizable ya) > 5 (falsas alarmas) >
11 y 12 (calibrar el simulador y el umbral) > 6 y 7 (física de la
cuenca) > 4, 8 y 9.

## 3. Dónde se guarda: esquema `historico` en la central

La base va en el PostgreSQL de la central (`central/sql/010_base.sql` ya tiene `bronze`, `silver` y `gold`). Se agrega un
esquema `historico`, separado de la operación:

| Tabla | Clave | Columnas principales |
|---|---|---|
| `historico.estacion` | `fuente, codigo` | nombre, lat, lon, cota, institución, variables |
| `historico.lluvia_horaria` | `fuente, codigo, ts` | mm, calidad (dato válido, faltante, acumulado) |
| `historico.caudal_horario` | `fuente, codigo, ts` | caudal_m3s, altura_cm, provisorio (bool) |
| `historico.evento` | `id` | fecha, hora aproximada, quebrada, comuna, tipo (crecida, flujo de detritos), daños, fuente |
| `historico.cuenca` | `quebrada` | área_km2, pendiente, largo_cauce_km, tc_min, geometría (PostGIS) |
| `historico.procedencia` | `sha256` | fuente, URL o archivo, licencia, fecha de descarga |

Reglas:
- Cada archivo descargado se guarda tal cual (hash SHA-256) antes de convertirlo.
- Cada fila apunta a su procedencia.
- El dato provisorio de la DGA se marca como tal.

## 4. Cómo se consigue (plan)

**A. Automático, ya (sin permisos especiales)**
- [x] **Hecha el 2026-11-06** con `python -m herramientas.descarga_ceaza` (67 estaciones de Elqui, Limarí y
      Choapa; mensual → diaria de los meses con lluvia → horaria de los días con ≥ 5 mm; reanudable; carga en el esquema
      `historico`, `central/sql/020_historico.sql`; avance en la capa 2 → «Fuentes externas»). Resultado: 6.842
      consultas en unas 2 h; 46 estaciones con pluviómetro (21 sin él); 49.605 días y 73.131 horas de lluvia,
      2004–2026. **Control de calidad** (`central/sql/021_historico_calidad.sql`, vistas `historico.lluvia_*_valida`):
      se excluye FJEDDY (entrega el acumulado del pluviómetro: hasta 543.068 mm «diarios» y negativos al reiniciarse) y
      los valores negativos, sobre 200 mm/día o sobre 60 mm/h (solo 1 día: INIA229, 299 mm el 11-05-2017). Quedan
      48.778 días y 67.796 horas de 45 estaciones. Los días más lluviosos de la red son el 11-05-2017 (30 estaciones,
      media 75,5 mm) y el **17–18-07-2026** (39 estaciones, hasta 135,7 mm: el evento que activó Santa Gracia).
      Las usa el programa: análisis histórico y entrenamiento (§6, «Qué hace ya el programa»). Plan original:
      ampliar `herramientas/historial_lluvia.py` a todas las estaciones CEAZA-Met de la región, 2004–2026:
  1. serie **diaria** por estación (24 días por consulta: unas 2.700 consultas) para encontrar los días con lluvia;
  2. serie **horaria** solo de esos días (unas 4.000 consultas).

  A 1 consulta por segundo, son unas 2 horas en una sola pasada, con caché. Antes conviene avisar a CEAZA
  (ceazamet@ceaza.cl) y citar la fuente, como pide su política.
- [~] Cuenca piloto: **Quebrada Santa Gracia** (se activó el 18-07-2026 y cortó la ruta D-201). Cauce de OpenStreetMap
      y cotas del Copernicus GLO-90 en `herramientas/geografia.py` (perfiles de enlace). Falta delimitar el área de la
      cuenca con un DEM de 12,5–30 m.

**B. Con trámite (2 a 6 semanas)**
- [ ] DGA: solicitud por Ley de Transparencia (Ley 20.285, 20 días hábiles) del caudal y la altura horarios de las
      estaciones fluviométricas de Elqui, Limarí y Choapa, 2004–2026, en formato digital. En paralelo, la carta de
      INACAP para un convenio con la DGA regional.
- [ ] SERNAGEOMIN: capa del catastro de remociones en masa de la región (o correr la consulta REST desde otra red).
- [ ] CR2: descarga manual de las estaciones diarias por sector (lista en `grafo_crea/notas/Pendientes.md`).
- [ ] SENAPRED: registro de alertas y eventos por comuna (Ley de Transparencia).

**C. Terreno (la base que nadie más tiene)**
- [ ] Instalar el piloto en la quebrada elegida, al lado de una estación CEAZA-Met para contrastar la lluvia.
- [ ] Regla limnimétrica y cámara con hora sincronizada en la sección del radar, como verdad de terreno del nivel.
- [ ] Calibración gravimétrica del SEN0193 en el sitio.

## 5. Qué cambia en el modelo cuando llegue cada dato

| Dato | Cambio |
|---|---|
| Nivel del piloto (1) | Validación con datos de terreno: las métricas pasan de «aprende al simulador» a «predice la quebrada». Reentrenar con los datos simulados + reales (más peso a los reales) |
| Caudal DGA (2) | Calibrar `simulacion/hidrologia.py` (coeficiente de escorrentía, recesión) por evento; transferencia del modelo entrenado en cuencas con datos a la quebrada piloto |
| CEAZA completo (3) | Cientos de tormentas reales en el entrenamiento; métricas por tipo de tormenta (frontal / convectiva) |
| Catastro (5) | Tasa de falsas alarmas real por día de lluvia; ajuste del umbral de la alerta con eventos reales |
| Geometría (6, 7) | Tiempo de concentración y tránsito reales: horizontes y ubicación del sensor de cabecera bien elegidos |

**Sobre alejar la cabecera.** El diagnóstico sugiere un sensor 15–30 km aguas arriba para anticipar 1–3 h. En la
simulación, ponerlo a 25 km **no** mejoró los 120 min (33,7 % frente a 36,5 %): los rojos de la salida vienen sobre
todo de la lluvia en su propia subcuenca, y 25 km son ~83 min de tránsito, menos que 120. Eso depende de cómo es la
quebrada real: con la geometría (6), el caudal DGA (2) y la lluvia distribuida (3) se sabrá si en la quebrada piloto
la crecida baja desde la cabecera o se forma en la parte baja. Hasta entonces, la recomendación es **operar la alerta
con 15, 30 y 60 min** (detección de 99 %, 98 % y 88 %) y mostrar 120 min solo como tendencia.

## 6. Fuentes adicionales: análogos de otros países y revisión del informe (8)

Revisión del 2026-11-06. Se buscaron lugares con quebradas secas que crecen en minutos (costa de Perú, suroeste de
EE. UU., ramblas de España, uadis de Israel) y se revisaron las referencias y los 108 antecedentes del Anexo B del
informe (8). Lo marcado con ⚠ no se ha comprobado: confirmar el acceso y la licencia antes de usarlo o citarlo.

### Reglas para usarlas (diagnóstico del especialista)

1. **Separar dominios.** Estas fuentes entrenan, calibran y validan **fuera de línea**; el sistema en operación no
   depende de ninguna (por eso IMERG y Sentinel salieron del sistema).
2. **Sin validación circular.** La validación final del modelo se hace solo con datos chilenos reales: piloto (1), DGA
   (2), eventos rotulados (5, 9, 10). Los análogos de otros países calibran el simulador o pre-entrenan, y **nunca**
   entran al conjunto de prueba. Las métricas se informan por origen (Chile / otros países).
3. **Validación por eventos.** Se agrupa por evento y, con datos de varios lugares, también por cuenca (GroupKFold),
   para no aprender de la misma tormenta o la misma quebrada que se evalúa.
4. **Cuencas comparables.** Solo cuencas con tiempo de concentración menor a 45 min (los horizontes del diagnóstico);
   cada una se describe con atributos (área, pendiente, índice de Melton, aridez), no por su nombre, para trasladar lo
   aprendido según el parecido físico (Ma et al., 2021).
5. **Falsas alarmas.** Hacen falta también los casos «llovió y no pasó nada». Por eso se prefieren las fuentes que
   rotulan ambos (10 y 12).
6. **Sin infraestructura nueva.** Cada fuente es una herramienta en `herramientas/` que descarga a `datos/<fuente>/`
   (caché con SHA-256) y carga en el esquema `historico`, igual que `descarga_ceaza.py`.

### A. Etiquetas reales en Chile (validan el modelo)

| Fuente | Qué aporta | Acceso |
|---|---|---|
| **Sentinel-1 del 17–18-07-2026** (método de Cabré et al., 2023, que mapeó las crecidas de Atacama de 2022 con la coherencia del radar) | Qué quebradas de Elqui y Limarí corrieron y cuáles no en el mayor evento de la serie CEAZA (39 estaciones, hasta 135,7 mm/día) | Copernicus Data Space o ASF; abierto, citar |
| Sentinel-2, índice de agua NDWI (McFeeters, 1996) | Apoyo al anterior si no hay nubes | Copernicus; abierto |
| Wilcox et al. (2016): Atacama, marzo de 2015 | Evento extremo con caudal máximo (~1.000 m³/s en el Salado), para validar con la lluvia de esos días | Publicación |
| Aguilar et al. (2020): flujos de detritos en el sur de Atacama | Tamaño de los aluviones, para calibrar la magnitud simulada | Publicación |
| Vargas et al. (2000): aluviones históricos de Antofagasta y El Niño | Fechas de eventos antiguos para cruzar con lluvias históricas | Publicación |
| Scott et al. (2017): humedad del suelo con InSAR tras 2015 | Contrastar la humedad del suelo simulada | Publicación |
| PDF de la raíz sobre lluvias que desencadenan flujos de detritos en Coquimbo | Umbrales locales de intensidad y duración, para contrastar el umbral del modelo | En el repositorio |

### B. Análogos de otros países (calibran el simulador; no validan)

| Fuente | Por qué se parece | Qué aporta | Acceso |
|---|---|---|---|
| **Walnut Gulch, Arizona** (USDA-ARS) | Semiárido; crecidas por tormentas convectivas | Lluvia de ~90 pluviómetros y escorrentía de subcuencas chicas desde los años 50, cada pocos minutos | Portal de datos del USDA-ARS ⚠ |
| **Flujos de detritos tras incendios** (USGS, Staley et al.) | Cuencas chicas y empinadas | Cientos de tormentas con lluvia cada 15 min y el resultado (hubo o no flujo) | USGS ScienceBase ⚠ |
| **USGS NWIS**: cauces secos de Arizona, Nevada y Utah | Desierto con crecidas repentinas | Nivel y caudal cada 15 min | Servicio web abierto |
| **Red iMHEA** (Ochoa-Tocachi et al., 2018; Anexo B n.º 34) | Microcuencas andinas de cabecera (húmedas) | Lluvia y caudal de alta resolución | Datos abiertos de *Scientific Data* ⚠ |
| **Ramblas de España** (SAIH Segura y Júcar) | Mediterráneo semiárido; cauces efímeros | Lluvia y nivel cada 5 min | Portales SAIH ⚠ |
| **Huaicos de Perú**: IGP (Jicamarca, Huaycoloro, 5 quebradas de Áncash) y SENAMHI (El Niño Costero 2017) | Costa andina árida: el análogo más directo | Registros de huaicos y lluvia de los eventos | Solicitud al IGP; tesis de Valdez (2015) en su repositorio |
| Negev y Mar Muerto (Israel), uadis de Omán y Arabia Saudita | Árido extremo | Hidrogramas de crecidas repentinas | Publicaciones; datos difíciles de obtener |
| Unified Flash Flood Database (NOAA; Gourley et al., 2013), HYDRATE / EuroMedeFF, NASA Global Landslide Catalog | Eventos rotulados a gran escala | Caudales máximos y fechas de crecidas y remociones | Abiertas ⚠ |
| CAMELS-CL (Álvarez-Garretón et al., 2018) y Caravan | Cuencas chilenas y de otros países en un mismo formato | Atributos de cuenca para describir Santa Gracia; caudal diario | Abiertas |

### C. Señal de los sensores en eventos reales (validan la capa crítica, no el modelo)

| Fuente | Qué aporta | Acceso |
|---|---|---|
| Illgraben (Badoux et al., 2009) y Gadria (Comiti et al., 2014), del Anexo B; Chalk Cliffs (USGS); Rebaixader y Moscardo | Geófono, radar o ultrasónico y tiempo de llegada de flujos reales: umbral del SM-24 y forma del salto de nivel | Publicaciones o solicitud a cada grupo |
| **Sismómetros del CSN el 18-07-2026** (idea del trabajo de Ingeniería UC, 2026, Anexo B n.º 11) | Si alguna estación cercana a La Serena registró la vibración del aluvión de Santa Gracia: la señal real de esa quebrada | Formas de onda por FDSN ⚠ (la red nacional se publicaría en IRIS) |
| SIATA, Medellín (Anexo B n.º 18–20) | Nivel por radar y ultrasonido en quebradas que suben en minutos: ruido real para el filtro de Kalman y para detectar saltos | Portal de datos ⚠ |
| FloodNet, Nueva York (Mydlarz et al., 2024) | Ruido y fallas de ultrasónicos baratos en terreno (respaldo JSN-SR04T) | Datos abiertos ⚠ |

### D. Criterios que no son datos, sino cómo usarlos

- **Lluvia satelital en Chile** (Zambrano-Bigiarini et al., 2017; Rojas et al., 2021; da Silva et al., 2023): IMERG
  subestima en la cordillera e IMERG Early tiene errores grandes. Solo se usaría fuera de línea y corregido con las 45
  estaciones CEAZA válidas.
- **Umbrales y calidad del dato** (Nikolopoulos et al., 2014; Marc et al., 2022): el error de la lluvia mueve el umbral
  de aluvión; los umbrales se calculan con estaciones, no con satélite.
- **Manual de crecidas de la DGA (1995):** fórmulas para cuencas sin estación, para comprobar que la crecida simulada de
  Santa Gracia tenga un tamaño razonable para su área y pendiente.
- **Flash Flood Guidance System (HRC):** la lluvia necesaria para que una cuenca desborde, como método replicable por
  quebrada.

### Qué hace ya el programa (2026-11-06)

`central/historico.py` hace el análisis solo, al descargar CEAZA-Met, al regenerar la historia o con el botón de la capa 2 → «Análisis histórico»: cataloga las tormentas, las agrupa en eventos regionales, ajusta Gumbel y Mann-Kendall, etiqueta las tormentas con los eventos documentados (`historico.evento`, que se registran desde esa pestaña con su fuente) y mide detección y falsas alarmas de los umbrales. La historia de entrenamiento toma de ahí una tormenta real por evento regional del entorno del piloto (fila 3). Las fuentes 10–13 se sumarán con el mismo esquema: una herramienta de descarga y las etiquetas en `historico.evento`.

### Caudal de la DGA: qué hará el programa cuando lleguen los datos (Etapa 12)

`python -m herramientas.descarga_dga carpeta/` carga los archivos (BNA Consultas o Transparencia, Excel o CSV; lector
tolerante con la forma del archivo, guarda el original con su SHA-256 y marca el dato como provisorio). Luego
`central/historico.py` cruza, para cada evento regional y estación fluviométrica, la lluvia de las estaciones CEAZA a
≤ 30 km con el caudal: caudal base y máximo, retardo de la punta, recesión, coeficiente de escorrentía (con el área de
la cuenca, que se completa en la capa 2) y el ajuste del reservorio lineal del simulador con su NSE y KGE (§10.1).
Las 15 estaciones automáticas de la región ya están en `historico.estacion` (023).

**Decisión sobre el simulador:** sus parámetros (recesión, escorrentía, disparo de aluviones) se cambian **solo** cuando
haya varias crecidas de cuencas comparables a una quebrada (las estaciones DGA están en ríos de cientos de km²: su
recesión es mayor). Cambiarlos con un par de crecidas de ríos grandes empeoraría el simulador del piloto. El programa
muestra la comparación; el cambio lo decide el equipo y se registra aquí.

### Orden de trabajo propuesto

1. Sentinel-1 del 17–18-07-2026 (10): etiquetas reales de la región, con la lluvia CEAZA ya cargada.
2. Base del USGS de flujos tras incendios y Walnut Gulch (11, 12): calibrar el simulador y contrastar el umbral.
3. ✅ Tormentas CEAZA en el escenario y reentrenamiento (2026-11-06, `central/historico.py`).
4. iMHEA, SAIH e IGP / SENAMHI (11): más análogos, con trámite.
5. CSN, Illgraben y SIATA (13): umbrales de la capa crítica.
