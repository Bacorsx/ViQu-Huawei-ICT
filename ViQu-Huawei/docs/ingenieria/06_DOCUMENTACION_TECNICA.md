# 06 · Documentación técnica

Parte de la [documentación de ingeniería de software](../INGENIERIA_SOFTWARE.md) de ViQu-Huawei. Reúne lo que necesita quien
mantiene o extiende el sistema, y enlaza los documentos que ya lo explican en detalle.

## 1. Tecnologías

| Parte | Tecnología | Versión |
|---|---|---|
| Servidor | Python, FastAPI, uvicorn, psycopg 3 | Python 3.12 o superior (probado con 3.15.1) |
| Base de datos | PostgreSQL (PostGIS opcional); en la nube, RDS for PostgreSQL o GaussDB | 17 |
| Modelo de referencia (central) | XGBoost, scikit-learn, SHAP | xgboost 3.4.1 y scikit-learn 1.9.1, fijadas |
| Modelo de borde | **MindSpore** (entrenamiento) y **MindSpore Lite** sobre **Ascend / CANN** (inferencia); numpy como respaldo | MindSpore 2.11.0 probado en CPU; MindSpore Lite según la imagen de la placa |
| Huawei Cloud (opcional) | IoTDA (paho-mqtt), DCS for Redis (redis), OBS, ModelArts, ECS | paho-mqtt 2.0 o superior, redis 5.0 o superior (`requirements-huawei.txt`) |
| Gateway | Orange Pi AIpro (Ascend 310B), Ubuntu de Huawei | Sin probar todavía |
| Datos | pandas, NumPy, SciPy, pyarrow | — |
| Visualizador | React, TypeScript, Vite, Tailwind CSS | React 19.1, TypeScript 5.8, Vite 6.3, Tailwind 4.1 |
| Mapa y gráficos | MapLibre GL JS, Apache ECharts, Turf | 5.6, 5.6, 7.2 |
| Estado y datos del cliente | Zustand, TanStack Query y Table | 5.0, 5.80, 8.21 |
| Iniciador | pywebview (WebView2 en Windows) | 5.3 o superior |
| Malla | Reticulum (`rns`) y microReticulum en el firmware | rns 1.0 o superior |
| Firmware | C++ con PlatformIO (ESP32-S3) y CMake (PC) | — |
| Contenedores | Docker Compose | — |
| Pruebas | pytest | 9.2 |

Licencias de las librerías del visualizador: [VISUALIZADOR.md](../VISUALIZADOR.md) §Licencias.

## 2. Código fuente

El código fuente está en el repositorio público de la competencia, carpeta `ViQu-Huawei/`. Todo lo necesario para
instalar y probar el programa está en esa carpeta y en los instaladores de la raíz.

| Carpeta | Archivos | Líneas | Contenido |
|---|---|---|---|
| `central/` | 24 `.py` + 7 `.sql` | 5.818 | Servidor: API, Medallón, modelo, modelo de borde, seguridad, gestión |
| `comun/` | 18 | 2.044 | Código compartido: reglas, perceptrón en numpy, perfiles, sitio, isoterma, caché |
| `gateway/` | 11 | 1.908 | Equipo de terreno: ingesta, capa crítica, pérdida de señal, pronóstico de borde, IoTDA, semáforo LED, reenvío, respaldo satelital |
| `simulacion/` | 14 | 2.431 | Terreno simulado en vivo y por lotes, y maqueta virtual |
| `herramientas/` | 25 + `banco/` y `modelarts/` | 4.181 | Descargas, geografía, red, banco y terreno, latencia y demo del borde, receta de ModelArts |
| `lanzador/` | 9 | 1.782 | Iniciador, servicio, túnel, instalador y empaquetado |
| `frontend/src/` | 44 `.ts` y `.tsx` | 7.382 | Visualizador bilingüe (sin contar los tipos generados) |
| `firmware/` | 20 `.cpp` y `.h` | 2.279 | Nodo sensor, repetidor y semáforo por USB |
| `pruebas/` | 41 | 3.269 | Pruebas automáticas |
| `geo/` | 10 | — | Geometría versionada: sitio, red por fase, hidrografía, beneficio |
| `sitios/`, `perfiles/` | 2 + 1 `.json` | — | Variables de sitio y perfiles de maqueta |
| `paquete/` | — | — | Base comprimida, modelo principal y modelo de borde entrenados, y datos de entrenamiento del borde |
| `demo/`, `frontend/public/demo/` | — | — | Escenarios grabados de la feria |
| `docs/` | 34 + esta carpeta | — | Documentación |
| `diseno/` | — | — | Diseño del sistema: DFD, 23 procesos BPMN con visor y fuentes PlantUML |

Conteo del 2026-12-07 (commit `4235acd`): unas 18.700 líneas de Python de aplicación, 3.300 de pruebas, 7.400 de
TypeScript y 2.300 de C++.

### 2.1 Módulos principales

| Módulo | Responsabilidad |
|---|---|
| `config.py` | Parámetros del sistema: rutas, red, umbrales, Kalman, horizontes, supuestos rotulados |
| `comun/telemetria.py` | Trama de 24 B: `Lectura`, `codificar`, `decodificar`, `desglose` |
| `comun/kalman.py` | `KalmanNivel`: filtro del nivel con rechazo de saltos sin respaldo |
| `comun/reglas.py` | `evaluar` y `con_histeresis`: semáforo determinista |
| `comun/auditoria.py` | `RegistroFirmado` y `verificar`: cadena HMAC |
| `comun/almacen.py` | Acceso único a PostgreSQL: migraciones, consultas, escritura de DataFrames |
| `comun/usuarios.py`, `comun/claves.py` | Usuarios del visualizador y claves de la API pública |
| `gateway/ingesta.py` | `Ingesta`: MAC, `seq` y cuarentena |
| `gateway/capa_critica.py` | `CapaCritica`: decisión del semáforo, coherencia del rojo y pérdida de señal (`vigilar`) |
| `gateway/inferencia_borde.py` | `Pronosticador`: variables del borde, inferencia con Ascend, CPU o numpy, y explicación |
| `gateway/huawei_iotda.py` | `PublicadorIoTDA`: copia del estado a IoTDA y configuración desde la sombra |
| `gateway/estado_borde.py`, `semaforo_local.py` | Pantalla del gateway y semáforo LED |
| `gateway/reenvio.py` | `Cola`, `Enlace`, `Reenviador`: almacenar y reenviar con mTLS |
| `gateway/enlace.py` | `Satelital`: mensajes Iridium SBD |
| `gateway/rns_gateway.py` | Gateway real sobre Reticulum |
| `central/carga.py` | Entrada a Bronce y al registro de alertas |
| `central/silver.py`, `central/gold.py` | Capas Plata y Oro, completas o incrementales |
| `central/modelo.py` | Modelo de referencia: entrenamiento, predicción por horizonte y explicación SHAP |
| `central/modelo_borde.py` | Modelo de borde: entrenamiento con MindSpore o scikit-learn, exportación, validación anidada y estado |
| `comun/mlp_numpy.py` | Perceptrón en numpy y gradientes integrados: la referencia portable del borde |
| `comun/perfiles.py`, `comun/sitio.py` | Perfiles de sitio (quebrada y maquetas) y variables del sitio |
| `comun/cache.py` | Caché compartida: DCS for Redis o nada |
| `central/registro_modelos.py` | Versiones del modelo, puerta de regresión y bitácora firmada |
| `central/oro.py` | Estado consolidado que consume el contrato |
| `central/contrato.py` | Modelos Pydantic de `/api/v1` |
| `central/api.py`, `api_v1.py`, `api_datos.py` | Aplicación FastAPI, rutas del visualizador y API pública |
| `central/seguridad.py` | Local o remoto, límites, bloqueo, cabeceras y registro de accesos |
| `central/pipeline.py` | Orquestación: `historia`, `procesar`, `vivo` |
| `simulacion/control.py`, `en_vivo.py`, `maqueta.py` | Inicio, pausa y detención de la corrida; terreno simulado; maqueta virtual |
| `lanzador/iniciador.py`, `servicio.py` | Ventana del iniciador y servicio desacoplado |
| `frontend/src/services/fuente.ts` | Selección única de la fuente: API real o fixtures de la demo |

Cada módulo empieza con un comentario que explica su responsabilidad y sus decisiones de diseño.

### 2.2 Convenciones del código

- Nombres, comentarios y documentación en español.
- Cada módulo empieza con una descripción de su responsabilidad y de las decisiones de diseño.
- Las reglas de alerta son funciones puras: la misma función se usa en el gateway, en Oro y en la simulación.
- El frontend no calcula nada del negocio. Sus tipos se generan del contrato; no se escriben a mano.
- Las credenciales nunca van al repositorio (`credenciales.json` y `.env` están en `.gitignore`).
- Versiones fijadas en las librerías de las que depende el modelo entrenado.
- Un commit por etapa, con mensaje en español que dice qué cambió.

## 3. API

| Grupo | Prefijo | Acceso | Documentación |
|---|---|---|---|
| Visualizador | `/api/v1` | Sesión por rol; desde el equipo, modo prototipo | [VISUALIZADOR.md](../VISUALIZADOR.md) |
| Gestión | `/api/v1/gestion/*` | Jefatura; Tesista en solo lectura | [GESTION.md](../GESTION.md) |
| Pantalla del gateway | `GET /api/v1/borde`, `/api/v1/borde/perfiles` | Sin sesión solo en el propio equipo | [PERFILES_Y_MAQUETA.md](../PERFILES_Y_MAQUETA.md) |
| Estado del modelo de borde | `GET /api/v1/monitoreo/borde` | Científico y Tesista | [HUAWEI.md](../HUAWEI.md) |
| Control del equipo | `/api/v1/sistema/*` | Solo 127.0.0.1 | — |
| API pública de datos | `/api/datos/v1` | Clave para series y alertas | [PUBLICACION.md](../PUBLICACION.md) §2 |
| Recepción de gateways | `POST /central/bronze` | Solo local o por la instancia con mTLS | [FUNCIONAMIENTO.md](../FUNCIONAMIENTO.md) §4 |
| Documentación interactiva | `/docs`, `/openapi.json` | Solo 127.0.0.1 | Generada por FastAPI |

El estado en vivo llega por `GET /api/v1/stream` (SSE): el servidor emite `estado` cuando cambia la hora del dato,
con una consulta de respaldo cada 10 s.

**Regenerar los tipos del frontend** tras cambiar `central/contrato.py`:

```powershell
.venv\Scripts\python -m herramientas.exportar_openapi
cd frontend; npm run contrato
```

## 4. Base de datos

- **Motor:** PostgreSQL 17, solo en `localhost`. Usuario `vigia_huawei`; bases `viqu_huawei` (operación) y
  `viqu_huawei_prueba` (pruebas). Conviven con las de ViQu en el mismo equipo. En la nube: RDS for PostgreSQL o GaussDB.
- **Migraciones:** archivos numerados en `central/sql/`, aplicados por `comun/almacen.migrar()` y anotados en la tabla
  `migracion`.
- **Tablas con clave:** `nodo`, `bronze_trama` y `gold_alerta` (`010_base.sql`).
- **Tablas de la analítica:** `silver_*` y `gold_*`, creadas desde los DataFrames por `almacen.escribir()`.
- **Esquema `historico`:** lluvia y caudal de fuentes oficiales, con vistas `*_valida` que excluyen estaciones con
  problemas de calidad.
- **Diagrama:** [02_DISENO_UML.md](02_DISENO_UML.md) §9.

Detalle de los datos del modelo: [DATOS_MODELO.md](../DATOS_MODELO.md) y [GUIA_DATOS.md](../GUIA_DATOS.md).

## 5. Configuración

| Dónde | Qué |
|---|---|
| `config.py` | Parámetros del sistema. Los supuestos están rotulados |
| `credenciales.json` (no va a git) | `postgres.url`, `postgres.url_prueba`, claves de fuentes y `publicacion` (túnel). Plantilla: `credenciales.ejemplo.json` |
| `.env` (no va a git) | `VIQU_DB_CLAVE` para Docker. Plantilla: `.env.ejemplo` |
| `datos/` | Estado de ejecución: corrida, cola, registros firmados, usuarios, claves, fase de la red |

**Variables de entorno.**

| Variable | Para qué |
|---|---|
| `EDGE_DB_URL` | URL de PostgreSQL (tiene prioridad sobre el archivo) |
| `EDGE_DATOS`, `EDGE_MODELOS`, `EDGE_VIVO` | Carpetas de datos, modelos y corrida en vivo |
| `EDGE_CLAVE_MAESTRA` | Clave maestra de la que se derivan las de los nodos y las de los registros |
| `EDGE_CENTRAL_URL`, `EDGE_CENTRAL_CA`, `EDGE_CENTRAL_CERT`, `EDGE_CENTRAL_CLAVE`, `EDGE_CENTRAL_HUELLA` | Enlace mTLS del gateway a la central |
| `EDGE_RED` | Fase de la red: `piloto`, `zona` o `compartida` |
| `EDGE_PLACA` | Placa del nodo para el cálculo de consumo |
| `VIQU_DESPLIEGUE` | `local` o `nube` |
| `VIQU_MODO` | `simulacion` (por omisión) o `terreno` |
| `VIQU_SITIO` | Variables de sitio (`sitios/<id>.json`; por omisión `santa-gracia`) |
| `VIQU_PERFIL` | Perfil del modelo de borde: `quebrada` (por omisión) o una maqueta |
| `VIQU_BACKEND_BORDE` | Fuerza el motor del borde: `ascend`, `cpu-mslite` o `numpy` |
| `VIQU_SEMAFORO` | Semáforo LED: `gpiod:…`, `serial:COM5` o `consola` |
| `VIQU_IOTDA_HOST`, `VIQU_IOTDA_DEVICE`, `VIQU_IOTDA_SECRET`, `VIQU_IOTDA_CERT`, `VIQU_IOTDA_CERT_CLAVE` | Conexión a Huawei Cloud IoTDA (secreto o X.509). **Solo en el entorno** |
| `VIQU_REDIS_URL` | Caché en DCS for Redis |
| `VIQU_TRL` | TRL declarado (3 por omisión) |
| `VIQU_CICLO_S` | Ciclo del servidor en segundos (300 por omisión) |
| `VIQU_DEBUG` | Modo de depuración |

> **Atención:** `config.CLAVE_MAESTRA_PRUEBA` es una clave de prueba pública. En cualquier despliegue real hay que
> definir `EDGE_CLAVE_MAESTRA`.

Guía de credenciales: [CREDENCIALES.md](../CREDENCIALES.md).

## 6. Instalación y puesta en marcha

### 6.1 Equipo nuevo (Windows o Linux)

En la raíz del repositorio: `Instalar ViQu-Huawei.cmd` (Windows) o `./instalar_huawei.sh` (Linux). Instalan Python
(≥ 3.12), las librerías de `requirements.txt` y `requirements-huawei.txt` y PostgreSQL; crean `credenciales.json`, el
usuario `vigia_huawei` y las bases `viqu_huawei` y `viqu_huawei_prueba`; cargan la historia procesada, el modelo ya
entrenado y el modelo de borde con sus datos desde `paquete/`. Luego se abre con `Abrir ViQu-Huawei.exe` o
`./abrir_huawei.sh`. Detalle: [INSTALACION.md](../../INSTALACION.md); guía en inglés: [REPRODUCE_EN.md](../../REPRODUCE_EN.md).

En Windows el entorno de Python queda en `%LOCALAPPDATA%\ViQu-Huawei\venv` y `.venv` es una unión hacia él: en rutas
largas no hay que ejecutar Python a través de la unión.

### 6.2 Comandos de desarrollo

```powershell
.venv\Scripts\python -m pytest pruebas -q                    # pruebas
.venv\Scripts\python -m uvicorn central.api:app --port 8000  # servidor
cd frontend; npm install; npm run dev                         # visualizador en :5173 con proxy a :8000
cd frontend; npm run build                                    # dist/ (va en git)
.venv\Scripts\python -m herramientas.grabar_contrato         # regraba los escenarios de la feria
.venv\Scripts\python -m lanzador.construir                   # arma «Abrir ViQu-Huawei.exe»
.venv\Scripts\python -m central.modelo_borde                # entrena el modelo de borde (MindSpore si está; si no, scikit-learn)
.venv\Scripts\python -m central.modelo_borde --anidada --datos paquete\datos\borde_export\borde_entrenamiento.parquet
.venv\Scripts\python -m lanzador.empaquetar                  # regenera paquete/ tras cambiar la base o el modelo
```

`frontend/dist` va en el repositorio para que instalar no exija Node.

### 6.3 Docker (servidor Linux o nube)

```bash
cp .env.ejemplo .env            # y cambiar VIQU_DB_CLAVE
docker compose up -d postgres
docker compose run --rm historia
docker compose up -d api
```

Ningún servicio se publica hacia afuera: la API queda en `127.0.0.1:8000` del servidor y PostgreSQL solo en la red
interna de Docker. Delante va un proxy HTTPS o el túnel.

### 6.4 Huawei Cloud y gateway con Ascend

- **Central en Huawei Cloud:** un comando en un ECS con Ubuntu, `sudo ./huawei_cloud/desplegar_ecs.sh --https`, instala
  la central como servicios del sistema; `--rds` y `--redis` la conectan a RDS for PostgreSQL y DCS for Redis, y
  `huawei_cloud/viqu.sh` la opera (sitios, datos nuevos, reentrenar, respaldo en OBS). Guía: `huawei_cloud/LEEME.md`
  en la raíz del repositorio. Alternativa con Docker: `docker compose -f docker-compose.yml -f docker-compose.huawei.yml
  up -d api`, con `VIQU_DB_URL` y `VIQU_REDIS_URL` en `.env`. Guía: [HUAWEI_CLOUD.md](../HUAWEI_CLOUD.md).
- **Entrenamiento en ModelArts:** notebook MindSpore + Ascend con `herramientas/modelarts/entrenar_borde.ipynb`.
  Guía: [MODELARTS.md](../MODELARTS.md).
- **Gateway Orange Pi AIpro:** CANN y MindSpore Lite de la imagen de la placa, `datos/modelos/borde/` copiado desde la
  central y `python -m gateway.rns_gateway --puerto /dev/ttyACM0`. Elige `ascend` → `cpu-mslite` → `numpy`.
  Guía: [HUAWEI.md](../HUAWEI.md) §3.

### 6.5 Publicación

Local, API pública, túnel con Cloudflare Access y nube: [PUBLICACION.md](../PUBLICACION.md).

### 6.6 Firmware

Compilación, aprovisionamiento y seguridad del nodo: [HARDWARE.md](../HARDWARE.md), [NODO_V2.md](../NODO_V2.md),
[TRAMA.md](../TRAMA.md), [RETICULUM.md](../RETICULUM.md) y `firmware/SEGURIDAD.md`.

## 7. Seguridad

| Control | Dónde |
|---|---|
| Servidor y base solo en la interfaz local | `lanzador/servicio.py`, `postgresql.conf` |
| Sesión por rol con token HMAC de 12 h, revocable | `central/api_v1.py` |
| Bloqueo tras 5 fallos y límite de consultas | `central/seguridad.py` (`Bloqueo`, `Limite`) |
| Cabeceras: CSP, `X-Frame-Options`, `nosniff`, HSTS | `central/seguridad.py` |
| Registros encadenados con HMAC: alertas, acta, accesos, modelos | `comun/auditoria.py` |
| Trama autenticada con MAC por nodo y `seq` contra repeticiones | `comun/telemetria.py`, `gateway/ingesta.py` |
| Enlace gateway → central con TLS 1.3, mTLS y huella fijada | `gateway/reenvio.py` |
| Claves de la API pública guardadas solo como SHA-256 | `comun/claves.py` |
| Matriz única de vistas por rol, comprobada contra el frontend | `comun/usuarios.py`, `pruebas/test_permisos_roles.py` |
| Secretos de IoTDA solo en el entorno; MQTT con TLS; la configuración remota se valida antes de aplicarse | `gateway/huawei_iotda.py` |

Marco legal y cumplimiento SUBTEL: [NORMATIVA.md](../NORMATIVA.md) y `docs/cumplimiento_subtel/`.

## 8. Respaldo y recuperación

| Qué | Cómo |
|---|---|
| Código y documentación | GitHub, rama `ViQu-Huawei-competencia` |
| Base de datos | `pg_dump` a `datos/respaldos/` antes de cualquier limpieza o migración |
| Base y modelos para instalar | `paquete/` (base en partes de menos de 45 MB, modelo principal, modelo de borde y su parquet), regenerado con `lanzador.empaquetar` |
| Modelo | Versiones archivadas con su huella; `poner_vigente` permite volver atrás |
| Configuración de PostgreSQL | Copia de `postgresql.conf` junto al original |

`datos/` y `credenciales.json` no van al repositorio: hay que respaldarlos aparte.

## 9. Grafo de conocimiento

`herramientas/generar_grafo.py` genera una bóveda de Obsidian con una nota por archivo de código (qué hace, qué usa,
quién lo usa), una nota por concepto del glosario y mapas de arquitectura y flujo de datos. Se abre la carpeta como
bóveda y se usa la vista de grafo.

La bóveda que existe en el repositorio corresponde a una versión anterior y no forma parte del entregable de la
competencia. **Pendiente:** generarla desde `ViQu-Huawei/` si se quiere entregar.

## 10. Índice de la documentación existente

| Tema | Documento |
|---|---|
| Glosario | [DICCIONARIO.md](../DICCIONARIO.md) |
| Alcance | [ALCANCE.md](../ALCANCE.md) |
| Secuencia completa del sistema | [FUNCIONAMIENTO.md](../FUNCIONAMIENTO.md) |
| Visualizador y contrato | [VISUALIZADOR.md](../VISUALIZADOR.md) |
| Diseño de la interfaz | [DISENO_UX_UI.md](../DISENO_UX_UI.md), [GUIA_ESTILO.md](../GUIA_ESTILO.md) |
| Trama y red | [TRAMA.md](../TRAMA.md), [RETICULUM.md](../RETICULUM.md), [RED_LORA.md](../RED_LORA.md) |
| Hardware | [HARDWARE.md](../HARDWARE.md), [NODO_V2.md](../NODO_V2.md) |
| Datos y modelo | [DATOS_MODELO.md](../DATOS_MODELO.md), [GUIA_DATOS.md](../GUIA_DATOS.md), [HIDROLOGIA.md](../HIDROLOGIA.md) |
| Fuentes | [FUENTES_DATOS.md](../FUENTES_DATOS.md), [FUENTES_OFICIALES.md](../FUENTES_OFICIALES.md) |
| Costos y gestión | [COSTOS.md](../COSTOS.md), [GESTION.md](../GESTION.md) |
| Publicación y credenciales | [PUBLICACION.md](../PUBLICACION.md), [CREDENCIALES.md](../CREDENCIALES.md) |
| Normativa | [NORMATIVA.md](../NORMATIVA.md) |
| Huawei | [HUAWEI.md](../HUAWEI.md), [HUAWEI_CLOUD.md](../HUAWEI_CLOUD.md), [MODELARTS.md](../MODELARTS.md) |
| Sitios, perfiles y maqueta | [MANUAL_SITIOS.md](../MANUAL_SITIOS.md), [PERFILES_Y_MAQUETA.md](../PERFILES_Y_MAQUETA.md), [PROTOTIPO_Y_MAQUETA.md](../PROTOTIPO_Y_MAQUETA.md) |
| Terreno | [TERRENO.md](../TERRENO.md) |
| Diseño del sistema | `diseno/` (DFD, BPMN y PlantUML) |
| Guías en inglés | `README_EN.md`, `REPRODUCE_EN.md` |

Varios de estos documentos vienen de versiones anteriores: donde hablan de la app Streamlit o de `visualizacion/`,
en ViQu-Huawei aplica el visualizador React de `frontend/`.
