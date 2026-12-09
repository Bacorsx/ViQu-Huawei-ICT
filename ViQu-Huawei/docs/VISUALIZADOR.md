# Visualizador ViQu y contrato /api/v1

## Principio

El visualizador es solo presentación, interacción y vista por rol. Todo lo que es un cálculo lo hace el servidor:
la fusión de fuentes, la severidad, las tasas, el ETA, la previsión, la frescura y la estación que gobierna cada
bajada. El frontend no tiene reglas de negocio. Lo que sí hace en el cliente es geometría de presentación: el encuadre
del mapa y la posición del cursor en el perfil.

## Contrato

- **Fuente única:** `central/contrato.py` (Pydantic) → `/openapi.json` → `frontend/src/types/api.gen.ts` (`npm run contrato`).
- **Nombres del documento maestro:** están en `frontend/src/types/dominio.ts`, que reexporta `Quebrada`, `Tramo`, `Estacion`, `TransporteEnlace`, `CapaMedallonRef`, `FuenteExternaAPI`, `PuntoImpacto`, `LecturaTelemetria` y `AlertaOperativa`.

| Endpoint | Qué entrega |
|---|---|
| `GET /api/v1/contexto` | Modo (operativo, simulación o demo), despliegue (local o nube), TRL, fase, ciclo y ámbitos del drill-down |
| `GET /api/v1/quebradas[/{id}]` | Tramos, estaciones con umbrales y Tc, y puntos de impacto (OSM) |
| `GET /api/v1/quebradas/{id}/capas` | GeoJSON: cuencas, subcuencas, cauce, tramos, bajadas, río, estaciones, enlaces, CEAZA e impactos |
| `GET /api/v1/quebradas/{id}/perfil` | Cota vs. km (GLO-30), estaciones, impactos y frente estimado de la onda |
| `GET /api/v1/estado` | Por estación: nivel, cm/min, lluvia, saturación, severidad + SENAPRED, previsión, ETA, frescura y transporte |
| `GET /api/v1/stream` | SSE: `estado` cuando cambia la hora del dato (con respaldo de consulta cada 10 s) |
| `GET /api/v1/series` | Series en columnas para los hidrogramas |
| `GET /api/v1/alertas`, `/eventos` | Registro de alertas (HMAC) y eventos |
| `GET /api/v1/protocolo`, `POST /protocolo/acta` | Pasos sugeridos y acta firmada del COGRID |
| `GET /api/v1/fuentes` | Estado real de cada fuente externa: `en_vivo`, `referencia`, `caida` o `sin_configurar` |
| `GET /api/v1/transporte` | PDR, RSSI/SNR y latencias por nodo, enlaces, troncal (Internet o Iridium), cola y mensajes SBD |
| `GET /api/v1/calidad` | Brechas, flags, cuarentena, atípicos e inválidas (24 h) |
| `GET /api/v1/auditoria` | Plata con su origen en Bronce (rol analista o científico) |
| `GET /api/v1/trazabilidad` | La misma trama en Bronce, Plata y Oro (rol analista o científico) |
| `POST /api/v1/sesion` · `/sesion/salir` | Token HMAC con el rol (modo prototipo solo desde este equipo; desde afuera, usuario y clave). Salir revoca el token |
| `GET /api/v1/catalogo` | Catálogo de fuentes chilenas e internacionales con su estado en vivo (docs/FUENTES_DATOS.md) |
| `GET /api/v1/accesos` | Registro de accesos firmado con HMAC (rol analista) |
| `/api/v1/gestion/*` | Costos, beneficio y calculadora (roles jefatura y analista; docs/GESTION.md) |
| `/api/datos/v1/*` | API pública de datos de solo lectura con clave (docs/PUBLICACION.md) |

## Supuestos rotulados (config.py)

- **`SUELO.theta_sat_pct = 44`:** saturación = humedad SEN0193 / 44 %, el tope del modelo de suelo de la simulación.
- **`ONDA.celeridad_m_s = 5`** (la misma `VELOCIDAD_FLUJO_MS` del simulador): ETA = distancia por el cauce ÷ 5 m/s, del lado seguro (si el frente es más lento llega después de lo anunciado). Se calibra con el desfase N01 → N03 medido en terreno: `python -m herramientas.desfase --escribir`.
- **`CICLO_S = 300`:** un dato es viejo si supera 2 ciclos. Si supera 6, la estación pasa a «Sin dato» y no se afirma un estado.
- **Isoterma 0 °C:** viene de Open-Meteo (`freezing_level_height`): es un modelo, no una medición.

## Modos

- **Operativo:** servidor real, sin franja.
- **Simulación:** el servidor detecta una corrida de `simulacion/control.py`, o el sistema está en TRL < 4. Aparece la franja morada «SIMULACIÓN · DATOS SIMULADOS, NO REALES».
- **Demo:** `?demo` en la URL, `#/demo`, o el archivo abierto sin servidor. Usa `MockFuente` con `public/demo/*.json`, grabado por `herramientas/grabar_contrato.py` con `central/oro.py`. Lleva la franja naranja «DEMO». `pruebas/test_fixtures_contrato.py` valida esas fixtures contra el contrato.

La fuente se elige una vez al arrancar: nunca se mezclan datos reales con simulados.

## Mapa

- **Base:** MapLibre GL 5 con el mapa gris de Esri (sin clave), el relieve terrarium de AWS y el sombreado propio `geo/sombra.png`, que sirve sin Internet.
- **Etiquetas:** son marcadores HTML, para no depender de fuentes remotas en una feria sin red.
- **Estado:** se aplica con `setFeatureState` y `setPaintProperty`, sin recrear el mapa.
- **Colores:** cada bajada y tramo trae su `node_id` desde el servidor (`central/capas.py`: la subcuenca más chica que la contiene) y se pinta con la severidad de esa estación.

## Estilo

Tactical Operational Dark UI: tokens en `frontend/src/app/tema.css`, con variante clara para proyector. La severidad
siempre va con color, ícono y texto. Los números son tabulares y los objetivos táctiles miden 44 px o más. Los datos
viejos se atenúan y avisan «DATO VIEJO · hace N».

## Licencias nuevas

- MapLibre GL JS: BSD-3.
- Apache ECharts: Apache-2.0.
- React, Zustand, TanStack Query y Table, lucide-react: MIT.
- Turf: MIT.
- Tailwind CSS: MIT.
- pywebview: BSD-3.
