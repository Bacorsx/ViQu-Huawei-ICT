# Fuentes oficiales: acceso y permisos

Revisión del 28-10-2026 de cómo obtener los datos de cada institución y qué permiso hace falta. **Lo marcado como
"por confirmar" no se encontró publicado y debe consultarse a la institución antes de usarlo en producción.** En la
demo todas estas fuentes se simulan con su formato real (`medallon/fuentes.py`); en el servidor se cambian a "en línea"
cuando exista el acceso.

| Fuente | Qué aporta | Cómo se accede | Permiso / licencia | Estado en el prototipo |
|---|---|---|---|---|
| **CEAZA-Met** (CEAZA, La Serena) | 57 estaciones automáticas en Coquimbo, datos horarios desde la costa a la cordillera | Datos públicos en [ceazamet.cl](https://ceazamet.cl/lluvia.html); red publicada en el [geoportal de CEAZA](https://geoportal-ceaza.hub.arcgis.com/datasets/9022f8c14edf46c68668a2c1ea99ab7d). Servicio web `https://www.ceazamet.cl/ws/pop_ws.php` (documentación en `pop_ws_doc.php`); usuario solicitado a ceazamet@ceaza.cl y crédito obligatorio | Por confirmar: no hay política de datos publicada; CEAZA tiene un *Reglamento de propiedad intelectual* ([legal](https://www.ceaza.cl/legal-ceaza/)). Pedir convenio de uso y forma de citar a info@ceaza.cl | Simulada. Es el socio natural para el servidor 24/7 |
| **DMC** (Dirección Meteorológica de Chile) | Red de estaciones automáticas (EMA), normales y avisos | Servicios JSON/GeoJSON de [climatología](https://climatologia.meteochile.gob.cl/application/index/menuTematicoJson); la [documentación](https://climatologia.meteochile.gob.cl/application/documentacion/getDocumento/0) muestra URL con parámetros `usuario` (correo) y `token` (clave personal), p. ej. `getEstacionesRedEma` | Requiere usuario y token (registro por confirmar en el mismo sitio). Productos comerciales con [tarifa](https://www.chileatiende.gob.cl/fichas/4472-servicios-comerciales-de-la-direccion-meteorologica-de-chile), gratuitos para instituciones del Estado | Simulada; en línea al configurar usuario y token |
| **DGA** (Dirección General de Aguas, MOP) | Caudal, nivel, lluvia, nieve: ~1.330 estaciones en línea, en su mayoría cada 1 h | [Sistema hidrométrico en línea](https://dga.mop.gob.cl/sistema-hidrometrico-en-linea/), datos satelitales en snia.mop.gob.cl (dgasat), reportes históricos en [estadísticas](https://dga.mop.gob.cl/estadisticas-estaciones-dga/) (máx. 10 estaciones, 4 años diarios por consulta); ubicación de estaciones en el [servicio ArcGIS](https://rest-sit.mop.gob.cl/arcgis/rest/services/DGA/Red_Hidrometrica/MapServer) | Públicos; el dato en línea es **provisorio**. Las 15 estaciones automáticas de la región (código y coordenadas) se tomaron del [listado de la DMC](https://climatologia.meteochile.gob.cl/application/informacion/estacionesEnGrupo/EstacionesDGAConvenio) y la ficha de cada una (2026-11-03): `regional/estaciones_oficiales.py`. Datos oficiales por solicitud en SIAC (siac.mop.gob.cl), con desfase de unos 6 meses. No se encontró API documentada: confirmar con la DGA (División de Hidrología) | Simulada |
| **NASA GPM IMERG** | Lluvia satelital cada 30 min, grilla 0,1° (Early ~4 h, Late ~14 h, Final ~3,5 meses) | GES DISC: HTTPS, OPeNDAP, THREDDS o Earthdata Search ([ficha](https://catalog.data.gov/dataset/gpm-imerg-final-precipitation-l3-1-day-0-1-degree-x-0-1-degree-v06-gpm-3imergdf-at-ges-dis)) | Cuenta gratuita de **Earthdata Login** y autorizar "NASA GESDISC DATA ARCHIVE". [Política de datos](https://www.earthdata.nasa.gov/earth-observation-data/data-use-policy): acceso abierto, sin restricciones de uso; se pide citar el conjunto de datos | Simulada; en línea con usuario de Earthdata |
| **NASA MODIS (MOD10A1)** | Cobertura de nieve diaria (NSIDC) | Earthdata (NSIDC DAAC) | Igual que GPM: abierto, citar | Simulada |
| **CSN** (Centro Sismológico Nacional, U. de Chile) | Sismos: hora, epicentro, profundidad, magnitud | [csn.uchile.cl](https://www.csn.uchile.cl) y sismologia.cl (tabla web). No se encontró API oficial; existen lectores no oficiales de la tabla | Datos de interés público; licencia formal por confirmar con el CSN | Simulada; se usa USGS como alternativa en línea |
| **USGS** (FDSN) | Sismos del catálogo mundial | API pública `earthquake.usgs.gov/fdsnws/event/1/` | Dominio público (EE. UU.) | **En línea real** |
| **Open-Meteo** | Pronóstico horario de lluvia | API pública sin clave | CC BY 4.0 (citar Open-Meteo) | **En línea real** |
| **CR2 / CR2MET** (Centro de Ciencia del Clima y la Resiliencia) | Explorador Climático: ~700 estaciones diarias de DMC, DGA y otras; CR2MET: lluvia y temperatura diaria en grilla de 0,05° desde 1960 | [Explorador](https://www.cr2.cl/wp-content/uploads/2018/08/Explorador2018.pdf) (exporta CSV, Excel, JSON); CR2MET en [ftp.cr2.cl](https://ftp.cr2.cl/download/cr2met/readme.pdf) y [Zenodo](https://zenodo.org/records/7529682) | Licencia por confirmar en la ficha de Zenodo / readme. Base para umbrales climatológicos en todo Chile | Candidata (se carga como archivo) |
| **INIA Agromet** | Red Agroclimática Nacional: ~409 estaciones automáticas en comunas agrícolas | [agromet.inia.cl](https://agromet.inia.cl) / agrometeorologia.cl ([ficha CEPAL](https://agriculturadigital.cepal.org/sites/default/files/2023-11/AGROMET.pdf)) | Por confirmar con INIA (existe una librería no oficial que usa su API pública) | Candidata |
| **Copernicus ERA5-Land** | Reanálisis horario (lluvia, temperatura, nieve, humedad del suelo) para todo Chile | Climate Data Store con `cdsapi` y token personal | CC-BY; aceptar los términos de cada conjunto y citar (DOI 10.24381/cds.e2161bac) | Candidata |
| **Catastro de flujos de detritos de Coquimbo** (Mardones, 2019, sobre el catastro de remociones en masa del SERNAGEOMIN, Alfaro et al., 2018) | 7 eventos con flujos 1992–2017 (fechas, lugares y fuente primaria de cada uno) y el umbral regional de lluvia: regresión logística con lluvia del día, del día anterior e isoterma 0 °C (224 casos, 95,1 % bien clasificados) | Memoria de título, Departamento de Geología, Universidad de Chile (PDF en la raíz del repositorio): tabla 5.1 (p. 44), eventos (pp. 33–35), ecuaciones 5.2 y 7.1 (pp. 76 y 89) | Publicación académica: citar. Las coordenadas de los eventos son las de la localidad (aproximadas) | **Cargada**: eventos en `central/sql/024_eventos_regionales_mardones.sql`; umbral en `config.UMBRAL_REGIONAL` |
| **SENAPRED** | Alertas vigentes por comuna | No se encontró API ni datos abiertos documentados | Por confirmar (senapred.cl, datos.gob.cl) | Candidata |
| **SHOA / SERNAGEOMIN** | Tsunami y marejadas / volcanes (amenazas de otras regiones) | Sitios institucionales | Por confirmar | Candidatas (perfiles territoriales) |

## Cómo pedir los permisos

1. **Convenio de colaboración** (recomendado con CEAZA, DGA regional y DMC): carta del proyecto (INACAP La Serena)
   indicando el uso (alerta temprana sin fines de lucro), qué estaciones y variables, frecuencia y cómo se citará la
   fuente. Permite acceso automatizado y continuo.
2. **Registro en línea**: Earthdata Login (NASA), Copernicus CDS, usuario y token de la DMC.
3. **Ley 20.285 de acceso a la información pública** (para organismos del Estado: DMC, DGA, SENAPRED, SHOA,
   SERNAGEOMIN): solicitud por el formulario de transparencia del organismo; plazo de respuesta de **20 días hábiles**,
   prorrogable por 10; si no responde o lo niega, reclamo ante el Consejo para la Transparencia en 15 días hábiles. Solo
   puede cobrarse el costo de reproducción.

## Cómo se guarda el origen

Todo lo que entra (respuesta de una API, archivo subido o lote simulado) se guarda **sin modificar** en
`bronze/_crudo/` nombrado por su SHA-256 y se anota en el libro `bronze/_procedencia.ndjson` con fuente, origen (URL o
archivo), método, licencia, fecha de extracción y hash, encadenado con la entrada anterior. `python -m
herramientas.verificar_procedencia <medallón>` comprueba que nada fue alterado, y cada exportación incluye
`procedencia.json` con la licencia y la cita de cada fuente usada.
