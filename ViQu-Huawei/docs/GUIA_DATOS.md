# Guía de datos: qué descargar, de dónde y cómo cargarlo

Paso a paso para conseguir los datos que el modelo necesita (docs/DATOS_MODELO.md). Los enlaces marcados ✓ se
comprobaron el 2026-11-06; los marcados ⚠ no se pudieron abrir de forma automática y hay que confirmarlos en el
navegador. El programa analiza solo lo que se carga (capa 2 → «Análisis histórico»).

## Paso 1 · Solicitudes por Ley de Transparencia (día 1; respuesta en 20 días hábiles, prorrogable 10)

Se hacen en el Portal de Transparencia ⚠ (https://www.portaltransparencia.cl → «Solicitud de información» → elegir el
organismo). Enlaces del organismo que aparecen en sus propios sitios:
- DGA (MOP): https://www.portaltransparencia.cl/PortalPdT/directorio-de-organismos-regulados/?org=AM006 ⚠
- SENAPRED: https://www.portaltransparencia.cl/PortalPdT/directorio-de-organismos-regulados/?org=AB004 ⚠

**Texto para la DGA:**
> Solicito, en formato digital (Excel o CSV), la altura limnimétrica y el caudal **horarios** (o instantáneos) de las
> estaciones fluviométricas automáticas de la Región de Coquimbo, desde 2004 hasta hoy, indicando qué datos están
> validados y cuáles son provisorios, y el área de la cuenca de cada estación: Río Turbio en Varillar (04308001-6), Río
> Claro en Rivadavia (04314002-7), Río Toro antes Junta Río La Laguna (04302001-3), Río Elqui en Algarrobal
> (04320001-1), Río Grande en Las Ramadas (04511002-8), Río Cogotí entrada Embalse Cogotí (04531002-7), Río Cogotí en
> Fraguita (04530001-3), Río Illapel en Las Burras (04721001-1), Río Illapel en Huintil (04723001-2), Río Illapel en El
> Peral (04726001-9), Río Chalinga en La Palmilla (04712001-2), Río Choapa en Salamanca (04711001-7), Río Cuncumén antes
> Junta Choapa (04704001-9), Estero Pupío en El Romeral (04810001-5) y Río Choapa en Cuncumén (04703002-1). Uso:
> trabajo de título (INACAP La Serena), sin fines de lucro, citando la fuente.

**Texto para SENAPRED:**
> Solicito, en formato digital, el registro de eventos de remoción en masa, aluviones, activación de quebradas y
> crecidas en la Región de Coquimbo desde 2004 hasta hoy, con fecha, hora, comuna, lugar (quebrada o sector) y,
> si existe, coordenadas, y las alertas declaradas por esos eventos. Uso: trabajo de título (INACAP La Serena).

Hacer lo mismo con **SERNAGEOMIN** (catastro de remociones en masa de la región) si su geoportal no responde.

## Paso 2 · Caudal de la DGA que ya se puede bajar (mientras llega la respuesta)

- BNA Consultas ✓: https://snia.mop.gob.cl/BNAConsultas/reportes
  1. Región de Coquimbo → cuenca (Elqui, Limarí o Choapa) → estación de la lista del paso 1.
  2. Reporte fluviométrico de **alturas y caudales instantáneos** (u horarios). Si solo hay caudales medios diarios,
     bajarlos igual, pero el análisis de crecidas necesita datos horarios: esos llegan por Transparencia.
  3. Rango de fechas por año (los reportes largos suelen fallar) → exportar a Excel.
  4. Guardar todo en una carpeta, p. ej. `D:\Datos\DGA\`, sin cambiar el contenido.
- Datos recientes en línea ✓ (últimos días, provisorios): https://dga.mop.gob.cl/sistema-hidrometrico-en-linea/

**Cargar en el programa:**
```
cd prototipo_crea
.venv\Scripts\python -m herramientas.descarga_dga D:\Datos\DGA\
```
Para Excel hace falta la librería `openpyxl` en `.venv`; si no está, abrir el archivo en Excel y «Guardar como» CSV.
Si un archivo no dice la estación, agregar `--codigo 04320001-1`. Si la DGA dice que están validados, `--validado`.

**Área de cada cuenca:** capa 2 → «Análisis histórico» → «Estaciones fluviométricas automáticas de la DGA» → completar
«Área (km²)» con la ficha de la estación (o la respuesta de Transparencia) → «Guardar áreas y volver a analizar».

## Paso 3 · Eventos documentados (continuo; la meta es tener al menos 5 en el entorno del piloto)

Fuentes: respuesta de SENAPRED, informes y redes de la Municipalidad de La Serena, prensa regional (diario El Día,
Biobío, Meganoticias), Delegación Presidencial. Por cada aluvión, crecida o activación de quebrada: fecha, quebrada o
sector, comuna, ubicación aproximada y el enlace a la fuente.

**Cargar:** capa 2 → «Análisis histórico» → «Eventos documentados» → formulario → «Registrar y volver a analizar»
(solo con la app abierta en este equipo). Nunca registrar un evento sin fuente.

## Paso 4 · Análogos y etiquetas satelitales (opcional, cuando lo anterior esté en marcha)

El programa todavía **no** lee estas fuentes. Bajarlas a `prototipo_crea/datos/externos/<fuente>/` sin modificar;
la herramienta de carga se escribe cuando se decida usarlas (DATOS_MODELO.md §6).

| Fuente | Enlace | Qué bajar |
|---|---|---|
| CAMELS-CL (atributos de cuencas chilenas, incluida el área) | https://camels.cr2.cl ✓ (explorador; la descarga completa estaría en PANGAEA ⚠) | atributos de cuenca y caudal diario de las estaciones de Coquimbo |
| CR2, Explorador Climático | https://explorador.cr2.cl ✓ | lluvia diaria de estaciones DMC y DGA de la región (CSV, a mano) |
| Walnut Gulch, Arizona (USDA-ARS) | https://www.tucson.ars.ag.gov/dap/ ✓ | precipitación y escorrentía de subcuencas pequeñas (formulario) |
| Flujos de detritos tras incendios (USGS) | https://www.sciencebase.gov ⚠ (buscar «postfire debris-flow», Staley) | base de lluvia cada 15 min con resultado (hubo o no flujo) |
| Ramblas de España (SAIH Segura) | https://www.chsegura.es/es/cuenca/redes-de-control/saih/ ✓ | precipitación horaria y nivel (iVisor, estadísticas) |
| iMHEA, microcuencas andinas | artículo https://doi.org/10.1038/sdata.2018.80 ⚠ (el repositorio de datos figura en el artículo) | lluvia y caudal de alta resolución |
| Sentinel-1 (evento del 17–18-07-2026) | https://dataspace.copernicus.eu ✓ (cuenta gratuita) o https://search.asf.alaska.edu ✓ | imágenes antes y después del evento sobre Elqui y Limarí |
| Sismómetros del CSN (señal del aluvión del 18-07-2026) | https://ds.iris.edu/mda/C1 ✓ (red C1) | formas de onda de las estaciones cercanas a La Serena, 18-07-2026 |

## Paso 5 · Revisar lo que el programa calculó

`Abrir app.exe` → capa 2 → «Análisis histórico»: crecidas y calibración con caudal real, umbrales con sus falsas alarmas
y el simulador frente a los eventos documentados. Con datos nuevos, «Regenerar la historia y entrenar» en la ventana
del lanzador vuelve a entrenar el modelo con ellos.
