# Fuentes de información para ViQu · Chile e internacional

**Consultado el 2026-11-15.**

- El catálogo estructurado está en `geo/catalogo_fuentes.json`.
- La app lo muestra en Analista → Fuentes, con el estado en vivo.
- La API pública lo publica en `/api/datos/v1/catalogo`.

**Regla:** nunca se declara un acceso que no se verificó. Cada fuente lleva uno de tres estados:
- **En vivo:** el servidor la consulta (`central/fuentes.py`).
- **Descarga:** hay una herramienta en `herramientas/`.
- **Catálogo:** se necesita un convenio o una cuenta, o la fuente no responde desde este equipo.

## Conectadas en vivo (verificadas desde este equipo)

| Fuente | Qué aporta a ViQu | Acceso |
|---|---|---|
| **CEAZA-Met** | Lluvia real (corrida 1:1), historia de 67 estaciones y entrenamiento | Servicio web abierto por URL (CSV) |
| **DMC · red EMA** | Lluvia de 6 h y 24 h de la EMA más cercana (La Florida, La Serena Ad., a 10,7 km de la cabecera) para contrastar los pluviómetros propios | Token personal ya configurado (`getDatosRecientesEma/{codigo}`, JSON) [1] |
| **Open-Meteo** | Isoterma 0 °C y lluvia pronosticada a 6 h en la cabecera. Es un modelo, no una medición | Abierto, sin clave |
| **GloFAS v4 (Copernicus) vía Open-Meteo Flood API** | Caudal simulado del río en la desembocadura, con pronóstico a 7 días. Es escala de río: no resuelve una quebrada de respuesta rápida, así que solo sirve de contexto | Abierto, sin clave [2] |
| **GDACS** | Inundaciones vigentes en Chile en 7 días (RSS y API JSON) | Abierto, con atribución [3] |

## Por descarga (herramientas existentes)

| Fuente | Uso | Herramienta |
|---|---|---|
| **DGA** (Sistema Hidrométrico en Línea, SNIA, BNA): ~650 estaciones en línea por satélite o GPRS | Calibrar el modelo hidrológico con crecidas reales | `herramientas/descarga_dga.py` (planillas BNA o Transparencia; no hay API pública documentada) [4] |
| **INE · Censo 2024**: base manzana-entidad (189 variables) y cartografía censal, publicadas el 16-12-2025 | Población expuesta por quebrada (Gestión → Beneficio) | `herramientas/poblacion.py` (CSV/Parquet + geoparquet) [5] |
| **ERA5** (ECMWF) | Reanálisis de los eventos documentados | `herramientas/reanalisis.py` |
| **Copernicus DEM GLO-30** | Cuencas, cauces (Strahler), perfil y enlaces LoRa | `herramientas/hidrografia.py`, `relieve.py` |
| **OpenStreetMap** | Puntos de impacto y activos críticos | `herramientas/impacto.py` |

## Solo en el catálogo (con lo que falta para conectarlas)

- **SENAPRED:** alertas, Visor Chile Preparado y puntos críticos.
  - No tiene API pública. Los visores de terceros (U. de Chile, Resiliencia Chile) hacen barridos de su sitio [6].
  - ViQu aplica su nomenclatura de alertas.
  - Falta un convenio.
- **SERNAGEOMIN:** catastro de remociones en masa desde el siglo XVI, en un servicio ArcGIS REST [7].
  - No respondió desde este equipo (tiempo agotado).
  - Sirve para validar umbrales con eventos documentados.
- **CR2MET v2.5 (CR2):** precipitación y temperatura diarias grilladas, 1960–2021, con licencia CC BY 4.0 [8].
  - Se descarga de Zenodo o FTP, o se extrae por punto en Mawun.
  - Sirve para la climatología donde no hay estación.
- **NASA GPM IMERG Early v07:** lluvia satelital cada 30 min a 0,1°, con unas 4 h de latencia [9].
  - Requiere una cuenta Earthdata (gratuita) y está pendiente de crear.
  - Es útil para las cabeceras sin pluviómetro en las fases 2–4.
- **IDE Chile:** límites y capas oficiales, para el escalamiento por fases.
- **ESA WorldCover:** cobertura del suelo, para los enlaces LoRa con vegetación.
- **PROMMRA (ULS):** embalses y visores, como contexto.

## Sistemas de referencia (método y presentación)

- **Flash Flood Guidance System (OMM, HRC):** compara la lluvia necesaria para una crecida según la humedad del suelo.
  - En Sudamérica funciona en Colombia, Ecuador y Perú; Chile no figura [10].
  - ViQu adopta la idea de un umbral que cambia con la condición antecedente.
- **EFAS (Copernicus):**
  - **ERIC:** escorrentía acumulada frente a un umbral, con humedad antecedente.
  - **TAMIR:** radar más ensamble.
  - Su evaluación reporta falsas alarmas y omisiones en verano [11]. Es el mismo problema que ViQu mide en `central/validacion.py`.
- **NOAA (MRMS/FLASH, NWPS):**
  - umbrales que cambian con la condición antecedente [12];
  - presentación con categorías por color, estado observado y previsto, e hidrograma al hacer clic, que ViQu ya sigue.

## Fuentes

1. Documentación DMC: <https://climatologia.meteochile.gob.cl/application/documentacion/getDocumento/2>
2. Open-Meteo Flood API: <https://open-meteo.com/en/docs/flood-api>
3. GDACS: <https://www.gdacs.org/xml/rss_fl_7d.xml>
4. ChileAtiende, Sistema hidrométrico DGA: <https://www.chileatiende.gob.cl/fichas/1207-sistema-hidrometrico-de-la-direccion-general-de-aguas-dga>
5. INE, bases del Censo 2024: <https://www.ine.gob.cl/sala-de-prensa/prensa/general/noticia/2025/12/04/ine-publica-base-de-datos-del-censo-de-poblaci%C3%B3n-y-vivienda-2024> · <https://www.radioagricultura.cl/noticias/nacional/ine-publica-bases-de-datos-a-nivel-de-manzana-y-cartografia-del-censo-de-poblacion-y-vivienda-2024_20251216/>
6. U. de Chile, puntos críticos: <https://uchile.cl/noticias/242318/visores-u-de-chile-identifican-15-mil-puntos-criticos-del-invierno> · El Dínamo: <https://www.eldinamo.cl/pais/2026/10/20/el-mapa-que-incluye-alertas-de-senapred-clima-y-riesgos-asociados-a-emergencias-como-funciona/>
7. SERNAGEOMIN MapServer: <https://sdngsig.sernageomin.cl/gissdng/rest/services/Remociones_en_masa_Chile/Remociones_en_Masa_Chile/MapServer>
8. CR2MET en Zenodo: <https://zenodo.org/records/7529682>
9. NASA GPM IMERG: <https://gpm.nasa.gov/data/IMERG> · <https://registry.opendata.aws/nasa-gpm3imerghhe>
10. OMM FFGS: <https://wmo.int/content/flash-flood-guidance-system-global-coverage-ffgs> · <https://community.wmo.int/en/node/186923>
11. EFAS, productos de crecidas repentinas: <https://european-flood.emergency.copernicus.eu/sites/default/files/AM/AM2024/Evolution%20of%20the%20EFAS%20Flash%20Flood%20Products.pdf>
12. NWS, umbrales con MRMS: <https://www.weather.gov/media/crh/publications/TA/TA_2303.pdf>
