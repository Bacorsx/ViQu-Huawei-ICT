# ViQu-Huawei · Vigía de Quebrada

Monitoreo hidrometeorológico y apoyo a la decisión ante crecidas repentinas y aluviones en quebradas de respuesta
rápida, con **pronóstico de IA en el borde** sobre tecnología Huawei (MindSpore, Ascend y Huawei Cloud). Piloto:
**Quebrada Santa Gracia** (La Serena, Región de Coquimbo).

Es la versión de ViQu para **Huawei ICT Competition 2026-2027, línea Innovation**. Todo lo de la competencia está en
esta carpeta, en la rama `ViQu-Huawei-competencia`, y se instala sola desde un clon. Convive con ViQu en el mismo
equipo: usa su propio entorno de Python, su propio usuario de PostgreSQL (`vigia_huawei`) y sus propias bases
(`viqu_huawei`, `viqu_huawei_prueba`).

In English: [README_EN.md](README_EN.md) · guía para reproducir: [REPRODUCE_EN.md](REPRODUCE_EN.md).

## Instalar (equipo nuevo, sin nada instalado)

En la raíz del repositorio:

- **Windows:** doble clic en `Instalar ViQu-Huawei.cmd`.
- **Linux:** `./instalar_huawei.sh`.

Instala Python, las librerías (`requirements.txt` y `requirements-huawei.txt`) y PostgreSQL, crea la base y carga la
historia, el modelo principal y el modelo de borde ya entrenados. No hace falta Node ni reentrenar. Detalle y solución
de problemas: [INSTALACION.md](INSTALACION.md).

## Abrir

- **Windows:** doble clic en `Abrir ViQu-Huawei.exe` (o `python -m lanzador.iniciador`).
- **Linux:** `./abrir_huawei.sh` (raíz del repositorio).
- **Sin ventana nativa:** `python -m lanzador.iniciador --navegador` abre el iniciador en Edge o Chrome.

El iniciador levanta el servidor en `http://127.0.0.1:8000` y muestra el estado de la base, el modelo, el servidor y
el terreno simulado. Permite:

- preparar la base;
- iniciar la simulación (escenario, 1:1 con CEAZA o catástrofe documentada);
- cortar el 4G para ver el respaldo Iridium;
- abrir cada vista por rol en su propia ventana, la feria y la pantalla del gateway.

## Arquitectura

```
nodos LoRa ─Reticulum─► gateway (Orange Pi AIpro · Ascend 310B)
                         ├─ capa crítica: Kalman + reglas + pérdida de señal   (decide el semáforo)
                         ├─ pronóstico de borde: MindSpore Lite en Ascend, CPU o numpy, con explicación
                         ├─ semáforo LED local
                         └─ copia opcional ─MQTT/TLS─► Huawei Cloud IoTDA
           ─mTLS 1.3 (4G o Iridium)─► servidor Medallón: Bronce → Plata → Oro   central/  (FastAPI + PostgreSQL, RDS o GaussDB)
                                        → visualizador (solo presenta)         frontend/ (React + TS + MapLibre + ECharts)
```

| Pieza | Dónde | Qué |
|---|---|---|
| Capa crítica | `gateway/capa_critica.py` | Semáforo determinista sin Internet; rojo por pérdida de señal cuando hay riesgo |
| Modelo de borde | `central/modelo_borde.py` → `gateway/inferencia_borde.py` | Perceptrón 32-16 entrenado con MindSpore (o scikit-learn); corre en Ascend, CPU o numpy con la misma salida |
| Huawei Cloud | `gateway/huawei_iotda.py`, `comun/cache.py`, `docker-compose.huawei.yml` | IoTDA, DCS for Redis, RDS, OBS y ModelArts; todo opcional |
| Medallón | `bronze_trama`, `silver_lecturas`, `gold_*` | Tramas tal como llegan, lecturas validadas y estado consolidado con previsión y tiempo de llegada |
| Contrato | `central/contrato.py` → `/api/v1` | Modelos Pydantic de los que salen los tipos TypeScript del frontend |
| Visualizador | `frontend/` | Vistas por rol en español e inglés; no calcula nada del negocio |
| Sitios y perfiles | `sitios/`, `perfiles/` | El mismo modelo en la quebrada y en la maqueta; el sitio se configura, no se programa |

El modelo de borde **no decide** el semáforo: lo deciden las reglas. Hay una excepción abierta como decisión del
equipo: un pronóstico de borde en rojo puede confirmar un rojo por pérdida de señal
([INGENIERIA_SOFTWARE.md](docs/INGENIERIA_SOFTWARE.md) §2.2). Detalle de Huawei: [docs/HUAWEI.md](docs/HUAWEI.md).

## Vistas por rol

| Rol | Pregunta | Ve |
|---|---|---|
| Jefatura | ¿Hay que actuar? | Jefatura, COGRID y Gestión |
| COGRID | ¿Dónde y cómo evoluciona? | COGRID y Jefatura |
| Científico | ¿Qué está pasando físicamente? | Científico |
| Analista | ¿Se puede confiar en el dato? | Analista |
| Tesista | ¿Qué hace cada parte? | Todas, en solo lectura |

- **Jefatura:** severidad con la nomenclatura SENAPRED, tasa máxima de ascenso, tiempo de llegada al impacto más
  cercano, previsión y protocolo.
- **COGRID:** franja de decisión (ahora, 15, 30 y 60 min; «SIN SEÑAL» si una estación calló), pantalla compacta del
  gateway, mapa operativo con capas, protocolo con acta firmada y línea de tiempo.
- **Científico:** hidrogramas sincronizados, perfil longitudinal, isoterma 0 °C y la tarjeta «Pronóstico en el borde
  (Huawei · Ascend)» con motor, latencia y validación.
- **Analista:** fuentes sin conectores fingidos, simulación en vivo, transporte, calidad, auditoría Bronce → Plata →
  Oro y registro de accesos.
- **Tesista:** monitoreo y análisis de la red (camino del dato, topología, trama, conexiones) y cómo funciona cada parte.
- **Gestión** (Jefatura; Tesista en solo lectura): costos y mantención, beneficio por habitante y calculadora a 1, 3, 5
  y 10 años ([docs/GESTION.md](docs/GESTION.md)).
- **Pantalla del gateway** (`#/gateway`): semáforo, pronóstico y explicación para la pantalla de 7" de la maqueta.
- **Feria y pitch:** 3 escenarios grabados sin servidor y un pitch de 5 minutos con guion; en inglés desde el menú «⋯».

## Servicio, acceso y seguridad

- El servidor corre como **servicio del equipo** (`python -m lanzador.servicio iniciar|estado|detener`), solo en
  127.0.0.1. Cerrar el iniciador no lo apaga.
- **Sin puertos abiertos:** PostgreSQL y el servidor escuchan solo en localhost. Desde Internet se entra por un túnel
  saliente con Cloudflare Access (preparado, pendiente de cuenta) y siempre con usuario.
- **Acceso:** usuario y clave por rol; en el propio equipo, sin usuarios creados, modo prototipo.
- **API pública de datos al estilo CEAZA:** `/api/datos/v1` (CSV o JSON, con clave y límite). Ver
  [docs/PUBLICACION.md](docs/PUBLICACION.md).
- **Secretos de Huawei Cloud** solo en variables de entorno (`VIQU_IOTDA_*`); nunca en el repositorio.

## Desarrollo

```powershell
.venv\Scripts\python -m pytest pruebas -q                    # pruebas (base viqu_huawei_prueba)
.venv\Scripts\python -m uvicorn central.api:app --port 8000  # servidor
cd frontend; npm install; npm run dev                         # visualizador en :5173 (proxy /api → :8000)
.venv\Scripts\python -m herramientas.exportar_openapi; cd frontend; npm run contrato   # tipos TS desde el contrato
cd frontend; npm run build                                    # dist/ (va en git: los instaladores no necesitan Node)
.venv\Scripts\python -m herramientas.grabar_contrato         # regraba los escenarios de la feria
.venv\Scripts\python -m central.modelo_borde                  # entrena el modelo de borde (MindSpore si está)
.venv\Scripts\python -m central.modelo_borde --anidada --datos paquete\datos\borde_export\borde_entrenamiento.parquet
.venv\Scripts\python -m herramientas.benchmark_borde          # latencia del borde
.venv\Scripts\python -m herramientas.demo_borde               # demo de inferencia
.venv\Scripts\python -m lanzador.construir                    # «Abrir ViQu-Huawei.exe»
```

- **Base:** `credenciales.json` → `postgres.url` (`viqu_huawei`) y `url_prueba` (`viqu_huawei_prueba`). Ese archivo no
  va a git.
- **Entorno de Python:** `%LOCALAPPDATA%\ViQu-Huawei\venv`, con `.venv` como unión.
- **MindSpore** no se instala en Python 3.15: se entrena en un entorno aparte (3.9–3.11), en ModelArts
  ([docs/MODELARTS.md](docs/MODELARTS.md)) o en la placa.

## Documentación

- **Ingeniería de software:** [docs/INGENIERIA_SOFTWARE.md](docs/INGENIERIA_SOFTWARE.md), con sus anexos en
  `docs/ingenieria/` (requisitos, diseño UML, plan y resultados de pruebas, manual de usuario y documentación técnica)
  y la versión Word `docs/ingenieria/ViQu_Ingenieria_de_Software.docx`.
- **Diseño del sistema:** `diseno/` (contexto, DFD, 23 procesos BPMN con visor y fuentes PlantUML).
- **Huawei:** [docs/HUAWEI.md](docs/HUAWEI.md), [docs/HUAWEI_CLOUD.md](docs/HUAWEI_CLOUD.md),
  [docs/MODELARTS.md](docs/MODELARTS.md).
- **Sitios y maqueta:** [docs/MANUAL_SITIOS.md](docs/MANUAL_SITIOS.md),
  [docs/PERFILES_Y_MAQUETA.md](docs/PERFILES_Y_MAQUETA.md), [docs/PROTOTIPO_Y_MAQUETA.md](docs/PROTOTIPO_Y_MAQUETA.md).

## Estado

| Parte | Estado |
|---|---|
| Software (central, gateway, visualizador) | Funciona; 293 pruebas aprobadas y 1 omitida (2026-12-09) |
| Modelo de borde | Entrenado con MindSpore 2.11.0 en CPU; validación anidada con 3 crecidas simuladas, vistas por 2 sensores (6 series); cifras en [docs/HUAWEI.md](docs/HUAWEI.md) §4 |
| Ruta Ascend | Código listo; **sin probar** en una placa ni en ModelArts |
| Huawei Cloud | Preparado (Docker, cliente IoTDA, Redis); **sin desplegar**, pendiente de cuenta y cupones. IoTDA solo se probó con mensajes simulados |
| Sitios y climas | Solo Santa Gracia (lluvia) tiene archivo de sitio; deshielo, lago glaciar y volcánico están en el código y en las pruebas, sin sitio. El modelo de borde aprendió de la lluvia de Coquimbo: otro clima necesita sus propios datos |
| Nodos y radio | El firmware compila en sus 4 variantes (verificado el 2026-12-07); sin prueba en banco |

## Encuadre

Apoyo a la decisión para el COGRID y SENAPRED (Ley 21.364). No es un sistema de alerta a la población ni emite
órdenes de evacuación. Hoy está en TRL 3 (validación en simulación); el TRL 4 son las pruebas en banco con hardware
real.
