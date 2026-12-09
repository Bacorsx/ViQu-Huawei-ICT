# ViQu-Huawei · Ingeniería de software

Documento maestro del ciclo de vida de **ViQu-Huawei (Vigía de Quebrada)**, la versión de ViQu que se presenta a la
línea Innovation de **Huawei ICT Competition 2026-2027**. Cubre planificación, diseño, desarrollo, pruebas,
implementación y mantenimiento, y es el punto de entrada a toda la documentación del software.

| Dato | Valor |
|---|---|
| Producto | ViQu-Huawei · monitoreo hidrometeorológico y apoyo a la decisión ante crecidas en quebradas, con pronóstico de IA en el borde |
| Proyecto | Tesis INACAP Sede La Serena · Región de Coquimbo · Huawei ICT Competition 2026-2027 (Innovation) |
| Piloto | Quebrada Santa Gracia, comuna de La Serena |
| Repositorio | Repositorio público de la competencia, carpeta `ViQu-Huawei/` |
| Versión documentada | commit `4235acd` (2026-12-05) más la carpeta `diseno/` sin commit; documento del 2026-12-07 |
| Madurez | TRL 3: validación en simulación. Sin hardware físico todavía; la ruta Ascend no se ha probado en una placa |

## Documentación del software

| N.º | Documento | Contenido |
|---|---|---|
| 01 | [Requisitos](ingenieria/01_REQUISITOS.md) | 64 requisitos funcionales y 23 no funcionales, con origen y verificación |
| 02 | [Diseño y diagramas UML](ingenieria/02_DISENO_UML.md) | Arquitectura con Huawei, componentes, casos de uso, clases, secuencia, distribución, objetos, datos y estados |
| 03 | [Plan de pruebas](ingenieria/03_PLAN_PRUEBAS.md) | Estrategia, niveles, casos por módulo y matriz requisito → prueba |
| 04 | [Resultados de las pruebas](ingenieria/04_RESULTADOS_PRUEBAS.md) | Corrida del 2026-12-09: 293 aprobadas, 1 omitida, 0 fallidas |
| 05 | [Manual de usuario](ingenieria/05_MANUAL_USUARIO.md) | Iniciador, vistas por rol, pantalla del gateway, Gestión, modo feria y pitch, problemas frecuentes |
| 06 | [Documentación técnica](ingenieria/06_DOCUMENTACION_TECNICA.md) | Código fuente, API, base de datos, configuración, instalación, Huawei Cloud y seguridad |
| — | Diseño del sistema | Carpeta `diseno/`: contexto (DFD 0 y 1), 23 procesos BPMN con visor, roles y decisiones abiertas |
| — | Huawei | [HUAWEI.md](HUAWEI.md), [HUAWEI_CLOUD.md](HUAWEI_CLOUD.md), [MODELARTS.md](MODELARTS.md), [PERFILES_Y_MAQUETA.md](PERFILES_Y_MAQUETA.md) |
| — | Código fuente | Carpeta `ViQu-Huawei/` del repositorio; mapa en el documento 06 §2 |
| — | Versión Word | `ingenieria/ViQu_Ingenieria_de_Software.docx` |

---

## 1. Planificación

### 1.1 Problema

Las quebradas de la Región de Coquimbo responden en minutos a una lluvia intensa y la mayoría no tiene medición. Las
estaciones oficiales están en los ríos principales y la red celular suele caer durante el evento. Quien coordina la
emergencia decide sin saber qué pasa aguas arriba.

### 1.2 Objetivo del software

Entregar al COGRID y a SENAPRED, por rol, el estado de la quebrada, su previsión a 15–120 minutos y el tiempo
estimado de llegada a los puntos de impacto, con datos trazables y auditables. En ViQu-Huawei el **gateway pronostica
por sí mismo** (IA en el borde con MindSpore Lite sobre Ascend), de modo que la previsión sigue disponible aunque se
corte el enlace con la central.

ViQu **apoya la decisión**: no avisa a la población ni ordena evacuar (Ley 21.364).

### 1.3 Alcance

| Dentro | Fuera |
|---|---|
| Recepción y autenticación de la telemetría de campo | Aviso directo a la población |
| Alerta determinista en el gateway, sin Internet, incluida la pérdida de señal | Órdenes de evacuación |
| Pronóstico y explicación en el borde (MindSpore / MindSpore Lite, Ascend) | Pronóstico meteorológico propio |
| Capas Bronce → Plata → Oro y modelo de previsión de referencia (XGBoost + SHAP) | Aplicación móvil |
| Copia en Huawei Cloud (IoTDA, DCS, RDS, OBS, ModelArts), opcional | Hardware físico (previsto para 2027) |
| Visualizador por rol, en español e inglés, Gestión, modo feria y pitch | |
| Perfiles de sitio y maqueta virtual con el mismo modelo | |
| API pública de datos de solo lectura | |

Clasificación de cada parte en núcleo, complementario y exploratorio: [ALCANCE.md](ALCANCE.md).

### 1.4 Interesados

| Interesado | Interés |
|---|---|
| Equipo de tesis | Aprobar la tesis, competir en Huawei ICT y formar una empresa en 2027 |
| INACAP (profesores evaluadores y Huawei ICT Academy) | Rigor técnico, validación, claridad de la interfaz y docente guía |
| Jurado de Huawei ICT Competition | Funcionalidad, complejidad técnica con tecnología Huawei, beneficio social y creatividad |
| COGRID y SENAPRED | Información confiable para decidir |
| Organizaciones de usuarios de agua y privados | Vigilar quebradas propias en una red compartida |
| CEAZA, DGA, DMC | Fuentes de datos y posibles aliados |

### 1.5 Metodología

Desarrollo **iterativo e incremental por etapas**. Cada etapa:

1. parte de un insumo concreto (una revisión de un especialista, un fallo, una decisión del equipo o una exigencia de
   la competencia);
2. se planifica por escrito antes de tocar el código;
3. se desarrolla con sus pruebas;
4. se verifica (pruebas automáticas y revisión en pantalla);
5. termina en un commit propio, con la documentación al día y el registro interno del equipo actualizado.

el registro interno del equipo cumple el papel de tablero: qué está hecho, qué falta y qué decisiones siguen abiertas.

### 1.6 Cronograma realizado

Reconstruido del historial de git: 115 commits entre el 2026-10-28 y el 2026-12-05.

| Fechas | Iteración | Resultado |
|---|---|---|
| 28–30 oct | Prototipo inicial (`edge_iot_prototipo/`) | Red, gateway, PostgreSQL, visor por capas y publicación por túnel |
| 1–3 nov | Realismo físico | Generador de lluvia calibrado, respaldo del Kalman, piloto en una quebrada, meteorología |
| 5–8 nov | Aplicación del diagnóstico del especialista (`prototipo_crea/`) | Simplificación, trama de 24 B, base única, instaladores, datos de CEAZA-Met, modos de simulación |
| 11–13 nov | Evaluaciones externas (técnica y de negocios) | Red con gateway en altura, respaldo Iridium, registro de modelos, app por áreas, plan comercial |
| 15–18 nov | **ViQu** (`ViQu/`) | Contrato `/api/v1`, visualizador React por rol, iniciador, seguridad, API pública, Gestión, instaladores, vistas por rol |
| 19 nov | Acceso real y monitoreo | Usuario y clave, matriz única de vistas por rol, monitoreo y análisis de la red |
| 19–20 nov | **ViQu-Huawei** | Pérdida de señal, modelo de borde con MindSpore, inferencia con Ascend/CPU/numpy, explicación en el borde, semáforo LED, receta ModelArts, carpeta propia |
| 25 nov | Perfiles y maqueta | Perfiles de sitio, maqueta virtual, pantalla del gateway |
| 5 dic | Competencia | App bilingüe, variables de sitio, validación anidada del modelo de borde, instalable sola desde un clon |
| 7 dic | Diseño y documentación | Carpeta `diseno/` (DFD, 23 BPMN) y esta documentación al día |

```mermaid
gantt
  title Iteraciones del desarrollo (2026)
  dateFormat YYYY-MM-DD
  axisFormat %d-%m
  section Prototipo
  Prototipo inicial            :done, 2026-10-28, 3d
  Realismo físico              :done, 2026-11-01, 3d
  section Diagnóstico
  Aplicación del diagnóstico   :done, 2026-11-05, 4d
  section Evaluaciones
  Evaluaciones externas           :done, 2026-11-11, 3d
  section ViQu
  Visualizador por rol         :done, 2026-11-15, 4d
  section ViQu-Huawei
  Borde, MindSpore y señal     :done, 2026-11-19, 2d
  Perfiles y maqueta           :done, 2026-11-25, 1d
  Competencia                  :done, 2026-12-05, 1d
  Diseño y documentación       :done, 2026-12-07, 1d
```

### 1.7 Hoja de ruta

| Etapa | Qué | Cuándo |
|---|---|---|
| Inscripción | Inscripción individual de los integrantes y confirmación del docente guía con la ICT Academy de INACAP | Hasta el 31-12-2026 |
| Examen preliminar | Examen individual en línea | Fines de enero de 2027 |
| ModelArts | Validación anidada con MindSpore y latencia medida en Ascend ([MODELARTS.md](MODELARTS.md)) | Enero de 2027 |
| TRL 4 | Pruebas en banco con hardware real, incluida la Orange Pi AIpro | Febrero de 2027 |
| Final nacional | Demo en línea y video | Febrero de 2027 |
| TRL 5 | Maqueta con agua y sectores de prueba ambiental | Marzo a junio de 2027 |
| Regional y global | América Latina y el Caribe; final en Shenzhen | Marzo y mayo de 2027 |
| TRL 6 | Prototipo completo en un canal de regadío. **Cierre de la tesis** | Mayo a julio de 2027 |
| TRL 7 | Operación en la quebrada, con INACAP | Después de la tesis |

Un cuarto integrante, de telecomunicaciones, se suma para armar los equipos. Trabajo de software pendiente:
el registro y el plan comercial del equipo (documento interno del equipo, no publicado).

### 1.8 Riesgos

| Riesgo | Efecto | Respuesta |
|---|---|---|
| No hay hardware físico | El sistema no pasa de TRL 3–4 | Ruta de TRL 4 a 6 en 2027; el software ya usa el mismo código para simulación y gateway real |
| La ruta Ascend no se ha probado en una placa | La latencia en NPU, que pide el criterio de complejidad técnica, no está medida | El gateway cae a CPU o numpy con el mismo resultado; medir en ModelArts (Ascend) o en la Orange Pi AIpro apenas llegue |
| Pocas crecidas para validar el modelo de borde | 3 crecidas simuladas (6 series de sensor): intervalos de confianza muy amplios | Validación anidada sin fuga e IC 95 % por bloques; informar siempre el número de crecidas junto a la cifra |
| Validación con datos simulados | Validación circular | Lluvia real de CEAZA-Met, eventos con fuente y análogos fuera de la validación final |
| El enlace LoRa no cierra desde la quebrada | No llegan los datos | Gateway en altura y repetidores calculados con el relieve; pérdida de señal como evidencia de riesgo |
| Bases de la competencia sin confirmar para Chile | Requisitos de equipo, idioma o código abierto distintos a los supuestos | Confirmar con la ICT Academy de INACAP antes del 31-12-2026 |
| El costo del conjunto supera el tope fijado | Menos quebradas con el mismo presupuesto | Costos transparentes en Gestión; placa propia V2 en estudio |
| La interfaz confunde al usuario | Rechazo en la evaluación | Vistas por rol con una pregunta cada una, franja de decisión y datos secundarios plegados |
| Dependencia de servicios externos | Fuente o nube caída | Estado real de cada fuente a la vista; el gateway alerta y pronostica sin Internet; Huawei Cloud es opcional |

### 1.9 Costos

El costo de los equipos, de la operación y de la mantención, y su proyección a 1, 3, 5 y 10 años, se calcula en el
área Gestión. Ver [COSTOS.md](COSTOS.md), [GESTION.md](GESTION.md) y [HARDWARE.md](HARDWARE.md) §7. El despliegue en
Huawei Cloud con presupuesto cero (cupones de la competencia) está en [HUAWEI_CLOUD.md](HUAWEI_CLOUD.md).

---

## 2. Diseño

### 2.1 Arquitectura

Tres capas con separación estricta, más el borde con IA y la nube de Huawei como copia opcional:

```
Campo: nodos LoRa ─Reticulum─► gateway (Orange Pi AIpro · Ascend 310B)
          ├─ capa crítica: Kalman + reglas + pérdida de señal   (decide el semáforo)
          ├─ pronóstico de borde: MindSpore Lite en Ascend, o CPU, o numpy   (con explicación)
          ├─ semáforo LED local
          └─ copia opcional ─MQTT/TLS─► Huawei Cloud IoTDA (sombra con las variables del sitio)
   ─mTLS 1.3 (4G o Iridium)─► Servidor Medallón: Bronce → Plata → Oro     central/   FastAPI + PostgreSQL / RDS / GaussDB
       → Visualizador (solo presenta)                                      frontend/  React + TypeScript + MapLibre + ECharts
```

### 2.2 Decisiones de diseño

| Decisión | Motivo |
|---|---|
| La alerta se decide en el gateway con reglas deterministas | Debe funcionar sin Internet, en menos de un segundo, y ser auditable |
| El pronóstico de IA corre en el gateway, no solo en la central | Si se corta el enlace, quien decide sigue teniendo la previsión; es el aporte de Ascend y MindSpore |
| El modelo de borde es pequeño (perceptrón 32-16, 1.216 parámetros) y se exporta a `.mindir` y a `.npz` | Corre en Ascend, en CPU o en numpy con el mismo resultado (diferencia máxima de 7 × 10⁻⁷ cm en todo el conjunto de entrenamiento) |
| El modelo complementa la alerta; no la decide | Un modelo experimental no puede ser el único respaldo de una alerta. **Excepción vigente:** si un sensor deja de transmitir y el modelo de borde había pronosticado rojo, ese pronóstico basta para marcar el rojo por pérdida de señal como **confirmado** (`gateway/capa_critica.py`, `test_pronostico_rojo_confirma_el_silencio`). El equipo debe decidir si se mantiene o si pasa a «sin confirmar» (ver §6.6) |
| XGBoost + SHAP en la central sigue siendo el modelo de referencia | El modelo de borde se valida igual y queda como comparación honesta |
| Un mismo modelo para la quebrada y la maqueta, con perfiles de sitio | El sitio se configura, no se programa; la maqueta demuestra el sistema real |
| Huawei Cloud es opcional y reemplazable | Sin cuenta ni cupones, todo funciona en local con PostgreSQL y archivos |
| Contrato único en Pydantic del que se generan los tipos del frontend | El servidor y la vista no se pueden desalinear |
| El visualizador no calcula nada del negocio | Una sola fuente de verdad para severidad, tasas y tiempos |
| Una vista por rol, cada una con una pregunta; matriz de vistas única en servidor y frontend | La evaluación mostró que una pantalla con todo no se entiende |
| Registros encadenados con HMAC | Detectar cualquier alteración de alertas, actas, accesos y modelos |
| Ningún puerto abierto; Internet solo por túnel saliente | Requisito del equipo de no exponer el equipo a terceros |
| La simulación usa las mismas clases del gateway real | Lo que se prueba es lo que irá a terreno |
| Datos simulados y de demo siempre rotulados | No confundir una práctica con una emergencia |

### 2.3 Diagramas

Todos en [02_DISENO_UML.md](ingenieria/02_DISENO_UML.md): arquitectura, componentes, **casos de uso**, **clases**,
**secuencia**, **distribución**, **objetos**, entidad-relación y estados de la alerta. Los diagramas de contexto
(DFD 0 y 1), los 23 procesos BPMN y las fuentes PlantUML están en la carpeta `diseno/`.

### 2.4 Diseño de la interfaz y de los protocolos

- Interfaz: [DISENO_UX_UI.md](DISENO_UX_UI.md), [GUIA_ESTILO.md](GUIA_ESTILO.md), [VISUALIZADOR.md](VISUALIZADOR.md).
- Trama y red: [TRAMA.md](TRAMA.md), [RETICULUM.md](RETICULUM.md), [RED_LORA.md](RED_LORA.md).
- Equipos: [HARDWARE.md](HARDWARE.md), [NODO_V2.md](NODO_V2.md), [PROTOTIPO_Y_MAQUETA.md](PROTOTIPO_Y_MAQUETA.md).
- Sitios y maqueta: [MANUAL_SITIOS.md](MANUAL_SITIOS.md), [PERFILES_Y_MAQUETA.md](PERFILES_Y_MAQUETA.md).

---

## 3. Desarrollo

### 3.1 Desarrollo asistido por inteligencia artificial

ViQu se desarrolló **en conjunto con Claude**, el asistente de Anthropic, usado como herramienta de programación
(Claude Code) dentro del repositorio. Los 115 commits del historial llevan la marca de coautoría
`Co-Authored-By: Claude`, de modo que el aporte de la herramienta queda declarado en el propio repositorio.

| Quién | Qué hizo |
|---|---|
| El equipo | Definió el problema y el alcance; trajo los insumos (informe, diagnóstico, evaluaciones, bases de la competencia); tomó las decisiones (sensores, sitio del piloto, topes de costo, roles, seguridad, tecnología Huawei, qué eliminar); revisó cada resultado en pantalla y lo aprobó o lo corrigió |
| Claude | Propuso planes por etapa, escribió y modificó el código, las pruebas y la documentación, ejecutó las pruebas, descargó y procesó datos públicos, y dejó registrado lo hecho y lo pendiente |

**Forma de trabajo.**

1. **Plan antes del código.** Para cada cambio grande, la herramienta explora el repositorio y escribe un plan que el
   equipo aprueba o corrige antes de ejecutar.
2. **Decisiones del equipo por escrito.** Cuando hay más de un camino, la herramienta pregunta y la respuesta queda
   en el plan y en el registro interno del equipo.
3. **Memoria del proyecto.** Las decisiones, las preferencias y las lecciones de cada sesión se guardan en notas, de
   modo que la sesión siguiente parte informada.
4. **Verificación.** Cada etapa termina con las pruebas automáticas y una revisión de la interfaz.
5. **Honestidad de los datos.** Regla fija: no inventar eventos, fuentes ni mediciones; lo simulado se rotula, lo que
   es un supuesto se nombra como tal y las cifras del modelo se informan con el número de crecidas.

**Límites que conviene declarar.** El código lo generó en su mayor parte la herramienta; la responsabilidad de
entenderlo, validarlo y defenderlo ante el jurado es del equipo. Las fichas y textos de terceros generados con IA se
tratan como no verificados hasta contrastarlos con una fuente. Consideraciones de autoría:
el documento de propiedad intelectual del equipo (documento interno del equipo, no publicado). Conviene revisar si las bases de la competencia piden declarar
el uso de herramientas de IA.

### 3.2 Grafos de conocimiento

`herramientas/generar_grafo.py` genera una bóveda de Obsidian con una nota por archivo (qué hace, qué usa, quién lo
usa), una nota por concepto del glosario y mapas de arquitectura y de flujo de datos, enlazados entre sí. Sirve al
equipo para estudiar el sistema y para preparar la defensa ante el jurado.

La bóveda versionada hoy (`grafo_crea/`) corresponde a una versión anterior y queda fuera del entregable.
**Pendiente:** generarla desde `ViQu-Huawei/` si se quiere entregar.

### 3.3 Control de versiones y respaldo en GitHub

| Elemento | Detalle |
|---|---|
| Repositorio | Repositorio público de la competencia (copia de la versión de desarrollo) |
| Contenido | La carpeta `ViQu-Huawei/` (programa) y, en la raíz, los instaladores, el despliegue en Huawei Cloud (`huawei_cloud/`) y lo entregado (`salida/`). El generador de los documentos queda fuera del repositorio |
| Regla | Un commit por etapa. El push se hace solo cuando el equipo lo decide |
| Qué va al repositorio | Código, documentación, diseño, geometría, `frontend/dist` y el paquete con la base, el modelo principal y el modelo de borde entrenados |
| Qué no va | `credenciales.json`, `.env`, `datos/` y los entornos de Python y Node |

Para las etapas regional y global, la competencia exige código abierto: antes de publicar hay que elegir la licencia
(licencia: `LICENSE` en la raíz) y revisar que no queden claves.

### 3.4 Base documental

| Tipo | Documentos |
|---|---|
| Tesis | Informe técnico de tesis, versión (8); cambios pendientes (documento interno del equipo, no publicado) |
| Competencia | Análisis de Huawei ICT Competition y de los ganadores 2019–2026 (`Investigacion/08_Huawei/`); [HUAWEI.md](HUAWEI.md) |
| Revisiones externas | Diagnóstico de Proyecto Edge-IoT; reunión con un evaluador externo; reunión con el especialista de negocios |
| Estudio | «Análisis estadístico de precipitaciones desencadenantes de flujos de detritos en la Región de Coquimbo»; Mardones (2019), umbral regional de lluvia |
| Datos públicos | CEAZA-Met (67 estaciones, 2004–2026), DMC, DGA, Open-Meteo, GloFAS, GDACS, Censo 2024 del INE, OpenStreetMap, Copernicus GLO-30 |
| Normativa | Ley 21.364, Ley 21.459 y norma SUBTEL de la banda de 915 MHz ([NORMATIVA.md](NORMATIVA.md)) |

Catálogo de fuentes con su estado: [FUENTES_DATOS.md](FUENTES_DATOS.md) y [FUENTES_OFICIALES.md](FUENTES_OFICIALES.md).

### 3.5 Estándares de desarrollo

- Idioma: español en nombres, comentarios, mensajes de commit y documentación; la interfaz y las guías para el jurado
  también en inglés (`README_EN.md`, `REPRODUCE_EN.md`).
- Documentación junto al código: al cambiar el código se actualiza el glosario ([DICCIONARIO.md](DICCIONARIO.md)).
- Reglas de negocio como funciones puras, compartidas por gateway, servidor y simulación.
- Tipos del frontend generados; nunca escritos a mano.
- Versiones fijadas donde el modelo entrenado depende de ellas.
- Sin credenciales en el repositorio; los secretos de Huawei Cloud solo en variables de entorno.

Mapa del código y convenciones: [06_DOCUMENTACION_TECNICA.md](ingenieria/06_DOCUMENTACION_TECNICA.md) §2.

---

## 4. Pruebas

| Dato | Valor |
|---|---|
| Batería automática | 40 archivos, 244 funciones, 294 casos |
| Última corrida | 2026-12-09: **293 aprobadas, 1 omitida, 0 fallidas**, en 24 s |
| Prueba omitida | Compatibilidad de la trama C++ ↔ Python: falta compilar el firmware de PC |
| Clon limpio sin PostgreSQL | 2026-12-05 (Python 3.12): 280 aprobadas y 13 omitidas (las que necesitan la base); la validación anidada dio cifras idénticas a las de la competencia |
| Requisitos con prueba automática | 54 de 64 funcionales y 16 de 23 no funcionales |
| Pruebas de sistema e interfaz | Manuales, registradas en el registro interno del equipo |

- Estrategia, casos y matriz de trazabilidad: [03_PLAN_PRUEBAS.md](ingenieria/03_PLAN_PRUEBAS.md).
- Resultados y defectos corregidos: [04_RESULTADOS_PRUEBAS.md](ingenieria/04_RESULTADOS_PRUEBAS.md).

**Modelo de borde (validación anidada, 2026-12-05, 149.567 filas, 59 bloques, 3 crecidas simuladas vistas por 2
sensores, es decir, 6 series).** Precisión / detección del rojo: 15 min 93,6 % / 98,1 %; 30 min 96,6 % / 94,4 %;
60 min 84,5 % / 97,4 %; 120 min 69,2 % / 84,0 %. Por crecida: 4 de las 6 series avisadas antes del rojo (mediana
62,5 min) y ninguna falsa alarma en 112 series sin rojo. Con solo 3 crecidas, los IC 95 % por bloques son muy anchos
(detección a 15 min: 17–100 %). Detalle: [HUAWEI.md](HUAWEI.md) §4.

**Lo que las pruebas no demuestran:** no hay validación en terreno; el modelo es experimental y se entrenó con nivel
simulado; la ruta Ascend no se ha medido en una NPU; no hay prueba de carga ni de usabilidad con usuarios del COGRID.

---

## 5. Implementación

| Modalidad | Estado | Cómo |
|---|---|---|
| Local, en el equipo del servidor | **Funciona** | `Abrir ViQu-Huawei.exe` → iniciador → servidor en `127.0.0.1:8000` |
| Instalación desde un clon | **Preparada.** Probado el 2026-12-05 en un clon limpio sin PostgreSQL; la instalación completa en un equipo nuevo y Linux, sin probar | `Instalar ViQu-Huawei.cmd` / `./instalar_huawei.sh` en la raíz; [INSTALACION.md](../INSTALACION.md) |
| Servicio desacoplado | **Funciona** | `python -m lanzador.servicio iniciar`; sigue al cerrar el iniciador |
| Modo feria y pitch sin servidor | **Funciona** | `frontend/dist/index.html` con 3 escenarios grabados y el pitch de 5 minutos |
| Gateway con pronóstico de borde | **Funciona en simulación** (CPU y numpy); Ascend sin probar | `python -m gateway.rns_gateway`; elige `ascend` → `cpu-mslite` → `numpy` |
| Entrenamiento con MindSpore | **Funciona en CPU** (MindSpore 2.11.0, entorno aparte); ModelArts preparado | `python -m central.modelo_borde --motor mindspore`; [MODELARTS.md](MODELARTS.md) |
| Huawei Cloud (IoTDA, DCS, RDS, OBS) | Preparado, **pendiente de cuenta y cupones** | `docker-compose.huawei.yml`, [HUAWEI_CLOUD.md](HUAWEI_CLOUD.md) |
| Docker (Linux o nube) | Preparado | `docker-compose.yml`: `postgres`, `historia` y `api` |
| Internet por túnel con control de acceso | Preparado, **pendiente de cuenta** | `lanzador/tunel.py`; [PUBLICACION.md](PUBLICACION.md) §4 |
| Equipos de terreno | **Pendiente (2027)** | Firmware escrito; sin prueba en banco |

**Entrega sin entrenar.** `paquete/` lleva la base comprimida, el modelo principal y el modelo de borde ya entrenados
(`borde.npz`, `borde.mindir` y sus métricas) y los datos de entrenamiento del borde: instalar no exige reentrenar y la
validación anidada se puede repetir sin la base de datos ([REPRODUCE_EN.md](../REPRODUCE_EN.md)).

**Pasos antes de un uso real.**

1. Definir `EDGE_CLAVE_MAESTRA` (la clave por omisión es de prueba y es pública).
2. Crear los usuarios con `python -m comun.usuarios crear`.
3. Crear la cuenta, el túnel con nombre y la política de acceso.
4. Emitir los certificados del enlace gateway → central.
5. Si se usa IoTDA: crear el producto y el dispositivo y definir `VIQU_IOTDA_*` solo en el entorno.

Instalación, configuración y despliegue en detalle: [06_DOCUMENTACION_TECNICA.md](ingenieria/06_DOCUMENTACION_TECNICA.md) §5 y §6.
Uso: [05_MANUAL_USUARIO.md](ingenieria/05_MANUAL_USUARIO.md).

---

## 6. Mantenimiento

### 6.1 Tipos de mantenimiento

| Tipo | Qué incluye en ViQu-Huawei | Ejemplo |
|---|---|---|
| Correctivo | Corregir un fallo y agregar la prueba que lo habría detectado | Las cifras optimistas del modelo de borde dejaron la validación anidada y `test_borde_anidada` |
| Adaptativo | Ajustarse a cambios del entorno | Versión de CANN y MindSpore Lite de la imagen de la placa, cambio en el servicio de CEAZA-Met, paso al hardware real |
| Perfectivo | Mejorar lo que ya funciona | Franja de decisión, pitch de 5 minutos, interfaz bilingüe, placa V2 |
| Preventivo | Evitar fallos futuros | Respaldos, rotación de claves, revisión de puertos, regenerar el paquete |

### 6.2 Tareas periódicas

| Tarea | Cuándo | Cómo |
|---|---|---|
| Correr la batería de pruebas | Antes de cada commit de etapa | `python -m pytest pruebas -q` |
| Respaldar la base | Antes de limpiar, migrar o reentrenar | `pg_dump` a `datos/respaldos/` |
| Revisar puertos y entorno | Tras instalar o actualizar | `python -m lanzador.verificar` |
| Verificar los registros firmados | Periódicamente y ante una duda | `comun.auditoria.verificar`, `registro_modelos.verificar`, vista Analista → Accesos |
| Regenerar los tipos del contrato | Al cambiar `central/contrato.py` | `herramientas.exportar_openapi` + `npm run contrato` |
| Recompilar el visualizador | Al cambiar `frontend/src` | `npm run build` (y subir `dist/`) |
| Regrabar la demo | Al cambiar el contrato o el estado | `herramientas.grabar_contrato` |
| Reentrenar y validar el modelo de borde | Al cambiar las variables del borde o los datos | `central.modelo_borde` y `--anidada` |
| Regenerar el paquete | Al cambiar la base o los modelos | `lanzador.empaquetar` |
| Regenerar el diseño | Al cambiar un proceso | `python diseno/bpmn/_generar_bpmn.py` y `python diseno/_pagina.py` |
| Actualizar el glosario | Al cambiar el código | `DICCIONARIO.md` |
| Rotar claves de API y revocar las que no se usan | Al cambiar de contraparte | `comun.claves` |

### 6.3 Mantenimiento de los modelos

- El modelo principal se reentrena **solo si hay información nueva** (`estado_modelo()` compara la huella de los datos).
- Cada entrenamiento queda registrado con su huella, las versiones de las librerías y el commit.
- **Puerta de regresión:** una versión que empeora queda como candidata y no reemplaza a la vigente.
- Se puede volver a una versión anterior.
- El modelo de borde se valida con la validación anidada; sus cifras se informan siempre con el número de crecidas.
- Tras reentrenar: `lanzador.empaquetar` y commit de `paquete/`.
- `scikit-learn` y `xgboost` tienen la versión fijada: cambiarlas obliga a reentrenar. MindSpore se instala aparte
  (Python 3.9–3.11, ModelArts o la placa).

### 6.4 Mantenimiento de la capa crítica

Un cambio en el Kalman, en las reglas, en la pérdida de señal o en la capa crítica exige volver a correr la historia
completa y compararla con la línea base, además de las pruebas unitarias. Una corrección local puede mejorar un caso y
empeorar el conjunto.

### 6.5 Mantenimiento en terreno (cuando exista el hardware)

Limpieza del radar y del pluviómetro, calibración del sensor de humedad, recambio de baterías, reposición del cable
de ruptura tras un evento y actualización del firmware y del modelo del gateway. Frecuencias y costos:
[HARDWARE.md](HARDWARE.md) y [GESTION.md](GESTION.md).

### 6.6 Pendientes vigentes

De el registro interno del equipo, en orden de impacto para la competencia:

1. **Decidir** si el pronóstico de borde puede confirmar por sí solo un rojo por pérdida de señal (§2.2).
2. Medir la latencia en Ascend (ModelArts o Orange Pi AIpro) y repetir la validación anidada con MindSpore.
3. Confirmar las bases de Innovation para Chile, el docente guía y los integrantes con la ICT Academy de INACAP.
4. Elegir la licencia de código abierto antes de las etapas regional y global.
5. Resumen técnico en inglés para el jurado.
6. Validar el proceso 00 (hipótesis) con el municipio.
7. Probar el instalador completo, de punta a punta, en un equipo nuevo con Windows y con Linux.
8. Publicación en Internet y usuarios reales.
9. Pruebas en banco y en terreno (2027).

### 6.7 Mantenimiento de esta documentación

| Cuando cambie… | Actualizar |
|---|---|
| Un requisito o una decisión de alcance | 01 y la matriz de 03 |
| `central/contrato.py`, una clase o la base | 02 |
| Una prueba | 03, y 04 con una corrida nueva |
| Una pantalla o un botón | 05 |
| Una dependencia, un comando o la configuración | 06 |
| Un proceso o un rol | `diseno/` |

Los diagramas están en texto (Mermaid, BPMN y PlantUML), así que se versionan y se comparan igual que el código. La
versión Word se vuelve a generar desde estos archivos.
