# 02 · Diseño y diagramas UML

Parte de la [documentación de ingeniería de software](../INGENIERIA_SOFTWARE.md) de ViQu-Huawei.

Los diagramas están en Mermaid: GitHub y Obsidian los dibujan al abrir este archivo. Cada clase, atributo, ruta y
tabla sale del código (commit `4235acd`, revisado el 2026-12-07); la columna «Fuente» dice de dónde.

**Notación.** Los diagramas de clases y de secuencia usan la notación UML de Mermaid. Mermaid no tiene tipos propios
para casos de uso, distribución ni objetos: esos tres se dibujan como diagramas de flujo con los estereotipos UML
escritos (`«actor»`, `«device»`, `«executionEnvironment»`, `«artifact»`, `objeto : Clase`). El contenido es el de UML;
la forma de las figuras no es la estricta.

| N.º | Diagrama | Fuente en el código |
|---|---|---|
| 1 | Arquitectura por capas | `README.md`, `docs/VISUALIZADOR.md` |
| 2 | Componentes | carpetas del repositorio |
| 3 | Casos de uso | `frontend/src/app/rutas.ts`, `central/api_v1.py` (`exige`) |
| 4 | Clases del dominio | `central/contrato.py` |
| 5 | Clases del procesamiento | `comun/`, `gateway/`, `central/seguridad.py`, `firmware/` |
| 6 | Secuencias (3) | `docs/FUNCIONAMIENTO.md`, `central/api_v1.py`, `gateway/reenvio.py`, `gateway/enlace.py` |
| 7 | Distribución | `docker-compose.yml`, `lanzador/`, `docs/PUBLICACION.md` |
| 8 | Objetos | `config.py`, `geo/red_piloto.json`, `geo/quebradas.json` |
| 9 | Entidad-relación | `central/sql/010_base.sql`, `central/silver.py`, `central/gold.py` |
| 10 | Estados de la alerta | `comun/reglas.py`, `gateway/capa_critica.py` |

---

## 1. Arquitectura por capas

Separación estricta: el campo mide y decide la alerta, el servidor consolida y predice, y el visualizador solo
presenta. Ningún cálculo del negocio vive en el frontend.

```mermaid
flowchart LR
  subgraph CAMPO["Campo · quebrada"]
    direction TB
    S["Nodos sensores<br/>firmware C++ · trama de 24 B"]
    R["Repetidor<br/>transporte Reticulum"]
    G["Gateway Edge · Orange Pi AIpro (Ascend 310B)<br/>ingesta · capa crítica · cola<br/>pronóstico de borde (MindSpore Lite)"]
    S -- "LoRa 915 MHz · Reticulum" --> R -- "LoRa" --> G
  end
  subgraph SERVIDOR["Servidor Medallón · central/"]
    direction TB
    B[("Bronce<br/>bronze_trama")]
    P[("Plata<br/>silver_lecturas")]
    O[("Oro<br/>gold_*")]
    M["Modelo XGBoost<br/>15 · 30 · 60 · 120 min"]
    A["API FastAPI<br/>/api/v1 · /api/datos/v1"]
    B --> P --> O --> M --> A
    O --> A
  end
  subgraph VISTA["Visualizador · frontend/"]
    V["React + TypeScript<br/>MapLibre · ECharts<br/>5 roles · Gestión · Feria"]
  end
  subgraph NUBE["Huawei Cloud · LA-Santiago (opcional)"]
    IOT["IoTDA<br/>copia de estados · sombra del sitio"]
  end
  G -- "HTTPS mTLS 1.3 (4G)<br/>respaldo: Iridium SBD" --> B
  G -. "MQTT/TLS (copia)" .-> IOT
  A -- "JSON + SSE" --> V
```

La central puede correr en un PC o en Huawei Cloud (ECS + RDS for PostgreSQL + DCS for Redis, §7). El pronóstico de
borde **no decide** el semáforo: lo decide la capa crítica determinista; el pronóstico anticipa y explica.

| Capa | Dónde | Responsabilidad |
|---|---|---|
| Campo | `firmware/`, `gateway/`, `comun/` | Medir, autenticar la trama, decidir el semáforo en el gateway sin Internet, pronosticar en el borde (`gateway/inferencia_borde.py`: Ascend → CPU → numpy) y reenviar |
| Bronce | `bronze_trama` | Tramas tal como llegan, con RSSI, SNR, saltos y latencia |
| Plata | `silver_lecturas`, `silver_estado_nodos` | Validación de rangos, duplicados, Kalman, atípicos y flags |
| Oro | `gold_*`, `central/oro.py` | Serie de 5 min, alertas, previsión, tasas, saturación y tiempo de llegada a los puntos de impacto |
| Contrato | `central/contrato.py` → `/api/v1` | Modelos Pydantic de los que se generan los tipos TypeScript |
| Presentación | `frontend/` | Vistas por rol; solo geometría de presentación en el cliente |

---

## 2. Diagrama de componentes

```mermaid
flowchart TB
  subgraph FW["«component» firmware (C++)"]
    NodoApp --> Hal
    NodoApp --> TelemetriaC["telemetria"]
    NodoApp --> microReticulum
  end
  subgraph CM["«component» comun"]
    telemetria
    kalman
    reglas
    auditoria
    almacen
    usuarios
    claves
    sitio["sitio · perfiles"]
    mlp_numpy
    cache["cache (DCS Redis o archivos)"]
  end
  subgraph GW["«component» gateway"]
    rns_gateway --> ingesta --> capa_critica
    rns_gateway --> reenvio
    rns_gateway --> enlace["enlace (Iridium)"]
    capa_critica --> inferencia_borde["inferencia_borde<br/>MindSpore Lite · Ascend"]
    capa_critica --> semaforo_local
    rns_gateway --> huawei_iotda
  end
  subgraph CE["«component» central"]
    carga --> silver --> gold --> modelo
    modelo_borde["modelo_borde<br/>MindSpore / scikit-learn"]
    oro --> contrato
    api_v1 --> oro
    api_v1 --> seguridad
    api_datos
    api["api (FastAPI)"] --> api_v1
    api --> api_datos
  end
  subgraph SIM["«component» simulacion"]
    control --> en_vivo
    en_vivo --> lote
  end
  subgraph FE["«component» frontend (React)"]
    vistas["features/role-*"] --> fuente["services/fuente"]
    fuente --> apiFuente
    fuente --> mockFuente
  end
  subgraph LZ["«component» lanzador"]
    iniciador --> servicio
    tunel
    instalar
  end
  PG[("PostgreSQL 17<br/>o RDS / GaussDB")]
  subgraph HC["«component» Huawei Cloud"]
    IoTDA
    DCS["DCS for Redis"]
    ModelArts
  end

  ingesta --> telemetria
  capa_critica --> kalman
  capa_critica --> reglas
  capa_critica --> auditoria
  reenvio -- "POST /central/bronze" --> api
  carga --> almacen --> PG
  en_vivo --> ingesta
  en_vivo --> capa_critica
  apiFuente -- "HTTP + SSE" --> api_v1
  servicio --> api
  TelemetriaC -. "misma trama (vector cruzado)" .- telemetria
  inferencia_borde --> mlp_numpy
  inferencia_borde --> sitio
  huawei_iotda -- "MQTT/TLS · sombra" --> IoTDA
  huawei_iotda --> sitio
  cache -.-> DCS
  modelo_borde -. "entrena en" .-> ModelArts
  modelo_borde -- "borde.npz · borde.mindir" --> inferencia_borde
```

La simulación no tiene una copia de la lógica: `simulacion/en_vivo.py` usa las mismas clases `Ingesta`, `CapaCritica`,
`Cola` y `Reenviador` del gateway real, y la trama del firmware C++ se contrasta con la de Python en
`pruebas/test_telemetria.py::test_vector_cruzado`.

---

## 3. Diagrama de casos de uso

### 3.1 Operación y análisis

```mermaid
flowchart LR
  JEF["«actor»<br/>Jefatura"]
  COG["«actor»<br/>COGRID"]
  CIE["«actor»<br/>Científico"]
  ANA["«actor»<br/>Analista"]
  TES["«actor»<br/>Tesista"]

  subgraph SIS["Sistema ViQu · visualizador"]
    direction TB
    U0(["Iniciar sesión por rol"])
    U1(["Ver estado y severidad<br/>de la quebrada"])
    U2(["Ver previsión 15–120 min<br/>y tiempo de llegada al impacto"])
    U3(["Consultar mapa operativo<br/>y detalle por estación"])
    U4(["Consultar protocolo sugerido"])
    U5(["Registrar acción en el acta firmada"])
    U6(["Revisar línea de tiempo<br/>de alertas y eventos"])
    U7(["Analizar hidrogramas<br/>y perfil longitudinal"])
    U8(["Auditar lecturas y trazar<br/>Bronce → Plata → Oro"])
    U9(["Revisar fuentes, transporte<br/>y calidad del dato"])
    U10(["Revisar registro de accesos"])
    U11(["Gestión: costos, beneficio<br/>y calculadora"])
    U12(["Ver el funcionamiento interno<br/>simulación · medallón · visualización"])
  end

  JEF --- U1
  JEF --- U2
  JEF --- U4
  JEF --- U5
  JEF --- U11
  COG --- U1
  COG --- U3
  COG --- U4
  COG --- U5
  COG --- U6
  CIE --- U7
  CIE --- U2
  CIE --- U8
  ANA --- U8
  ANA --- U9
  ANA --- U10
  ANA --- U11
  ANA --- U12
  TES --- U12

  U1 -. "«include»" .-> U0
  U5 -. "«include»" .-> U0
  U8 -. "«include»" .-> U0
  U2 -. "«extend»" .-> U1
```

### 3.2 Administración e integración

```mermaid
flowchart LR
  ADM["«actor»<br/>Administrador del equipo<br/>(solo local)"]
  VIS["«actor»<br/>Visitante de feria"]
  EXT["«actor» «system»<br/>Sistema externo"]
  GWA["«actor» «system»<br/>Gateway Edge"]
  NOD["«actor» «system»<br/>Nodo sensor"]

  subgraph SIS2["Sistema ViQu · servidor e iniciador"]
    direction TB
    A1(["Iniciar y apagar el servicio"])
    A2(["Preparar la base de datos"])
    A3(["Iniciar simulación<br/>escenario · 1:1 CEAZA · catástrofe"])
    A4(["Cambiar velocidad o pausar"])
    A5(["Cortar el 4G<br/>(probar respaldo Iridium)"])
    A6(["Crear usuarios y claves de API"])
    A7(["Publicar por túnel con Access"])
    A8(["Registrar un nodo nuevo<br/>y generar su firmware"])
    A9(["Reentrenar y promover el modelo"])
    D1(["Ver demo con 3 escenarios<br/>grabados (sin servidor)"])
    E1(["Consultar la API pública<br/>/api/datos/v1 con clave"])
    G1(["Entregar lote de tramas<br/>POST /central/bronze (mTLS)"])
    G2(["Decidir el semáforo<br/>y firmar la alerta"])
    N1(["Enviar trama de 24 B"])
  end

  ADM --- A1
  ADM --- A2
  ADM --- A3
  ADM --- A4
  ADM --- A5
  ADM --- A6
  ADM --- A7
  ADM --- A8
  ADM --- A9
  VIS --- D1
  EXT --- E1
  GWA --- G1
  GWA --- G2
  NOD --- N1
  A4 -. "«extend»" .-> A3
  A5 -. "«extend»" .-> A3
  G2 -. "«include»" .-> N1
```

### 3.3 Actores y permisos

| Actor | Quién es | Rutas protegidas (`exige`) |
|---|---|---|
| Jefatura | Jefatura institucional: decide si hay que actuar | `protocolo/acta`, `gestion/*` (solo Jefatura guarda escenarios) |
| COGRID | Coordinación de la emergencia | `protocolo/acta` |
| Científico | Climatólogo o hidrólogo | `auditoria`, `trazabilidad`, `monitoreo/borde` |
| Analista | Analista de datos | `auditoria`, `trazabilidad`, `accesos`, `tesista/*`, `monitoreo/vivo` |
| Tesista | Equipo de tesis | Todas las rutas de lectura (`LECTURA_TOTAL`), incluido `monitoreo/*`; no registra en el acta ni guarda escenarios |
| Operador del gateway | Quien mira la pantalla del kit | `borde`, `borde/perfiles`: sin sesión solo en el propio equipo |
| Administrador del equipo | Quien opera el equipo del servidor | `/api/v1/sistema/*`, `/docs`, `/central/*`: solo desde 127.0.0.1 |
| Sistema externo | Otra institución que consume datos | `/api/datos/v1/serie` y `/alertas` con clave |
| Gateway Edge | Equipo de terreno | `POST /central/bronze` con certificado de cliente |

Toda solicitud remota a `/api/v1` exige sesión, salvo `contexto` y `sesion`. En modo prototipo (sin usuarios creados)
el rol se elige sin clave, pero solo desde el propio equipo.

### 3.4 Caso de uso detallado: registrar una acción en el acta

| Campo | Detalle |
|---|---|
| Actores | COGRID o Jefatura |
| Precondición | Sesión vigente con uno de esos roles |
| Flujo principal | 1. El actor abre el protocolo. 2. El sistema muestra la severidad, la nomenclatura SENAPRED y los pasos sugeridos. 3. El actor elige una acción y escribe una nota. 4. El sistema agrega la línea al acta con el usuario, el rol y la hora, encadenada con HMAC. 5. El sistema devuelve la línea registrada. |
| Flujo alterno | Sesión vencida o rol distinto: respuesta 401 o 403, y el intento remoto queda en el registro de accesos |
| Postcondición | El acta tiene una línea más y `acta_integra` sigue en verdadero |
| Regla | El sistema sugiere; no ordena evacuar ni avisa a la población (Ley 21.364) |

---

## 4. Diagrama de clases del dominio (contrato `/api/v1`)

Modelos Pydantic de `central/contrato.py`. Son la fuente única: de ellos se generan los tipos TypeScript del frontend.

```mermaid
classDiagram
  direction LR
  class Quebrada {
    +str id
    +str nombre
    +str comuna
    +str region
    +int fase
    +float largo_km
    +float area_km2
    +float tc_min
    +float melton
    +str tipo_evento
    +list~float~ caja
  }
  class Tramo {
    +str id
    +str nombre
    +Posicion posicion
    +float km_desde
    +float km_hasta
  }
  class Estacion {
    +int id
    +str codigo
    +str nombre
    +str rol
    +float lat
    +float lon
    +float cota_m
    +float km_desembocadura
    +float tc_min
    +bool ilustrativo
    +str cliente
  }
  class Umbrales {
    +float amarillo_cm
    +float rojo_cm
    +float subida_amarilla_cm_15min
    +float subida_roja_cm_15min
  }
  class PuntoImpacto {
    +str id
    +str nombre
    +str tipo
    +float lat
    +float lon
    +float km_desembocadura
    +float distancia_cauce_m
    +str fuente
  }
  class Estado {
    +datetime hora_servidor
    +datetime hora_dato
    +Severidad peor
    +CanalTroncal troncal
    +float isoterma_m
  }
  class EstadoQuebrada {
    +str quebrada_id
    +Severidad severidad
    +str senapred
    +float tasa_max_cm_min
    +str accion
  }
  class LecturaTelemetria {
    +int node_id
    +float nivel_cm
    +float tasa_cm_min
    +float lluvia_1h_mm
    +float lluvia_6h_mm
    +float saturacion_pct
    +int vib_nivel
    +float bateria_mv
    +Severidad severidad
    +str senapred
    +bool confirmado
    +str motivos
  }
  class Prevision {
    +int horizonte_min
    +float nivel_pred_cm
    +float banda_inf_cm
    +float banda_sup_cm
    +bool alerta_roja
  }
  class Eta {
    +str punto_id
    +float minutos
    +str metodo
  }
  class Frescura {
    +datetime ts
    +float edad_s
    +bool vieja
  }
  class TransporteEnlace {
    +CanalCampo campo
    +CanalTroncal troncal
    +int saltos
    +int via
    +float rssi_dbm
    +float snr_db
    +float latencia_s
  }
  class AlertaOperativa {
    +datetime ts
    +int node_id
    +str estado
    +Severidad severidad
    +str senapred
    +str cambio
    +bool confirmado
    +str mensaje
  }
  class Protocolo {
    +Severidad severidad
    +str senapred
    +str accion
    +list~str~ pasos
    +bool acta_integra
  }
  class LineaActa {
    +str ts
    +str accion
    +str estado
    +str usuario
    +str rol
    +str nota
  }
  class Sesion {
    +str token
    +str nombre
    +Rol rol
    +bool prototipo
  }
  class Severidad {
    <<enumeration>>
    VERDE
    AMARILLO
    ROJO
    ROJO_SC
    GRIS
  }
  class Rol {
    <<enumeration>>
    jefatura
    cogrid
    cientifico
    analista
    tesista
  }

  Quebrada "1" *-- "1..*" Tramo : tramos
  Quebrada "1" *-- "0..*" Estacion : estaciones
  Quebrada "1" *-- "0..*" PuntoImpacto : puntos_impacto
  Estacion "1" o-- "0..1" Umbrales : umbrales
  Estado "1" *-- "1..*" EstadoQuebrada : quebradas
  Estado "1" *-- "0..*" LecturaTelemetria : estaciones
  EstadoQuebrada "1" o-- "0..1" Eta : eta_min_impacto
  EstadoQuebrada ..> Quebrada : quebrada_id
  LecturaTelemetria ..> Estacion : node_id
  LecturaTelemetria "1" *-- "0..4" Prevision : prevision
  LecturaTelemetria "1" *-- "0..*" Eta : eta
  LecturaTelemetria "1" *-- "1" Frescura
  LecturaTelemetria "1" *-- "1" TransporteEnlace
  Eta ..> PuntoImpacto : punto_id
  AlertaOperativa ..> Estacion : node_id
  Protocolo "1" *-- "0..*" LineaActa : acta
  LecturaTelemetria ..> Severidad
  Sesion ..> Rol
```

El contrato tiene además los modelos del analista (`FuenteExternaAPI`, `Transporte`, `NodoRed`, `EnlaceRed`,
`MensajeSatelital`, `Calidad`, `Brecha`, `FilaAuditoria`, `Trazabilidad`, `CapaMedallonRef`), los del contexto
(`Contexto`, `Ambito`, `SimulacionInfo`) y los auxiliares (`Perfil`, `MuestraPerfil`, `Serie`, `Evento`,
`RegistroActa`, `SolicitudSesion`). Siguen el mismo patrón y se omiten del dibujo para que se lea.

---

## 5. Diagrama de clases del procesamiento (campo y servidor)

```mermaid
classDiagram
  direction TB
  class Hal {
    <<abstract>>
    +iniciar() bool
    +ahora() uint32
    +medir_nivel() MedicionNivel
    +lluvia_mm_desde_ultima_lectura() float
    +humedad_suelo_pct() float
    +bateria_mv() uint16
    +cable_ruptura_cortado() bool
    +medir_vibracion() Vibracion
    +dormir_s(segundos)
    +cargar_reserva_seq() uint32
  }
  class HalEsp32
  class HalSim
  class NodoApp {
    +iniciar() bool
    +ciclo_sensor()
    +servicio_repetidor()
    +persistir()
    -encolar(Lectura)
    -enviar_pendientes()
    -enviar_con_prueba(trama) bool
  }
  class Lectura {
    <<dataclass>>
    +int node_id
    +int seq
    +int timestamp
    +int bateria_mv
    +int distancia_cm
    +float lluvia_mm
    +float humedad_pct
    +int flags
    +vib_nivel() int
    +es_repetidor() bool
    +a_dict() dict
  }
  class MensajeInvalido {
    <<exception>>
  }
  class Ingesta {
    +dict claves
    +dict ultimo
    +procesar(payload, meta) tuple
    +guardar()
    +reiniciar_nodo(nid)
    -_verificar_seq(l, rx) str
  }
  class CapaCritica {
    +dict sensores
    +dict nodos
    +procesar(reg) dict
    -_evidencia(nid, t, lluvia_1h) bool
  }
  class EstadoSensor {
    <<dataclass>>
    +deque niveles
    +deque lluvias
    +str estado
    +int bajadas
    +float trip_t
    +float lluvia_1h
    +bool confirmado
  }
  class KalmanNivel {
    <<dataclass>>
    +float q_nivel
    +float q_vel
    +float r_medicion
    +float gate_sigma
    +int max_rechazos
    +paso(t, z, corroborado) dict
  }
  class RegistroFirmado {
    +Path ruta
    +str ultimo
    +agregar(reg) dict
  }
  class Cola {
    +Path archivo
    +agregar(registros)
    +pendientes(maximo) tuple
    +confirmar(fin)
    +tamano() int
  }
  class Enlace {
    +enviar(gateway, registros) int
  }
  class Reenviador {
    <<thread>>
    +str gateway
    +int lote
    +dict estado
    +ciclo() bool
    +run()
    +detener()
  }
  class HuellaNoCoincide {
    <<exception>>
  }
  class Satelital {
    +Path archivo
    +dict estado
    +enviar(tipo, t, sensores) bool
  }
  class Limite {
    +permitir(clave, n, ventana_s) bool
    +limpiar()
  }
  class Bloqueo {
    +bloqueado(claves) bool
    +fallo(claves)
    +exito(claves)
  }

  Hal <|-- HalEsp32
  Hal <|-- HalSim
  NodoApp --> Hal : usa
  NodoApp ..> Lectura : arma la trama de 24 B
  Ingesta ..> Lectura : decodificar()
  Ingesta ..> MensajeInvalido : rechaza
  CapaCritica "1" *-- "0..*" EstadoSensor : por nodo
  EstadoSensor "1" *-- "1" KalmanNivel : kf
  CapaCritica ..> RegistroFirmado : registrar_alerta()
  Reenviador "1" o-- "1" Cola
  Reenviador "1" o-- "0..1" Enlace
  Enlace ..> HuellaNoCoincide : lanza
  Ingesta ..> CapaCritica : registro aceptado
  Ingesta ..> Cola : lote a la central
  CapaCritica ..> Satelital : cambio de alerta sin 4G
```

- **Funciones del módulo, no métodos:** `comun.telemetria.codificar` y `decodificar`, `comun.reglas.evaluar` y
  `con_histeresis`, `comun.auditoria.verificar`. El resto del servidor (`central/silver.py`, `gold.py`, `modelo.py`,
  `oro.py`) es código por funciones sobre tablas, sin clases; por eso aparece en los diagramas de componentes y de
  secuencia y no aquí.
- **`Limite` y `Bloqueo`** (`central/seguridad.py`) limitan la frecuencia de consultas y bloquean el ingreso tras 5
  intentos fallidos.

### 5.1 Clases del borde con IA

```mermaid
classDiagram
  direction LR
  class CapaCritica {
    +pronosticador
    +pronostico dict
    +procesar(registro) dict
    +vigilar(t) list
  }
  class Pronosticador {
    +backend str
    +pronosticar_x(v) dict
    +explicar(x, nivel, horizonte, v) dict
    +umbral_sitio(h) float
  }
  class MLP {
    +predecir(X) ndarray
    +atribuciones(x, salida, pasos) ndarray
  }
  class Perfil {
    +id str
    +tipo str
    +escala_tiempo float
    +escala_nivel float
    +escala_lluvia float
    +rojo_cm() float
  }
  class PublicadorIoTDA {
    +publicar(res)
    +recibir(tema, cuerpo) tuple
  }
  class Semaforo {
    +mostrar(estado) dict
  }
  CapaCritica "1" o-- "0..1" Pronosticador : pronóstico de borde
  Pronosticador "1" *-- "1" MLP : borde.npz o borde.mindir
  Pronosticador ..> Perfil : unidades del sitio
  CapaCritica ..> PublicadorIoTDA : copia opcional a IoTDA
  CapaCritica ..> Semaforo : peor estado
```

- `Pronosticador` (`gateway/inferencia_borde.py`) elige el motor al cargar: MindSpore Lite en Ascend, MindSpore Lite
  en CPU o numpy (`comun/mlp_numpy.py`, clase `MLP`). Las tres dan la misma salida.
- `MLP` es el perceptrón 32-16 con una salida por horizonte; la explicación son gradientes integrados agrupados como
  los «jugadores» de SHAP, que suman la predicción menos la de referencia.
- `Perfil` (`comun/perfiles.py`) pasa las variables de una maqueta a las unidades de la quebrada y el pronóstico de
  vuelta a las del sitio.
- `PublicadorIoTDA` (`gateway/huawei_iotda.py`) y `Semaforo` (`gateway/semaforo_local.py`) solo existen si se
  configuran (`VIQU_IOTDA_*`, `VIQU_SEMAFORO`).

---

## 6. Diagramas de secuencia

### 6.1 Del sensor a la pantalla

```mermaid
sequenceDiagram
  autonumber
  participant N as Nodo sensor (NodoApp)
  participant R as Repetidor
  participant I as Gateway · Ingesta
  participant C as Gateway · CapaCritica
  participant Q as Gateway · Cola + Reenviador
  participant A as Central · API
  participant DB as PostgreSQL
  participant P as Central · pipeline
  participant V as Visualizador

  N->>N: medir nivel, lluvia, humedad, vibración y cable
  N->>N: armar trama de 24 B con seq y MAC
  N->>R: paquete Reticulum cifrado (LoRa SF10)
  R->>I: reenvío sin descifrar
  I->>I: verificar largo, nodo, MAC, hora y seq
  alt trama inválida
    I-->>I: cuarentena con el motivo
  else trama válida
    I->>C: registro decodificado
    C->>C: Kalman, subida en 15 min y lluvia de 1 h
    C->>C: reglas del semáforo con histéresis
    opt cambio de estado
      C->>C: RegistroFirmado.agregar (HMAC encadenado)
    end
    I->>Q: Bronce local (Parquet) y cola persistente
  end
  loop mientras haya pendientes y enlace
    Q->>A: POST /central/bronze (HTTPS mTLS 1.3, lote de 500)
    A->>DB: INSERT bronze_trama, clave (node_id, seq)
    A-->>Q: 200 OK
    Q->>Q: avanzar el cursor
  end
  loop cada ciclo
    P->>DB: Plata: validar, deduplicar y Kalman
    P->>DB: Oro: serie de 5 min, eventos y red
    P->>DB: predicción XGBoost a 15, 30, 60 y 120 min
  end
  V->>A: GET /api/v1/stream (SSE)
  A->>DB: oro.estado()
  A-->>V: evento «estado» cuando cambia la hora del dato
  V->>V: pintar severidad, previsión y tiempo de llegada
```

### 6.2 Ingreso por rol y consulta protegida

```mermaid
sequenceDiagram
  autonumber
  actor U as Usuario
  participant F as Frontend
  participant S as seguridad.middleware
  participant X as api_v1.sesion
  participant B as Bloqueo
  participant US as comun.usuarios
  participant O as api_v1 (rutas)

  U->>F: usuario, clave o rol
  F->>S: POST /api/v1/sesion
  S->>S: ¿local o remota? (es_local, ip_real)
  S->>X: pasa (ruta pública)
  X->>B: bloqueado(ip, usuario)
  alt 5 fallos previos
    X-->>F: 429 «espera 15 minutos»
  else modo prototipo y solicitud remota
    X-->>F: 403 «exige usuarios»
  else modo prototipo y local
    X-->>F: Sesion con el rol elegido
  else con usuarios creados
    X->>US: autenticar(usuario, clave)
    alt clave incorrecta
      X->>B: fallo()
      X-->>F: 401
    else correcta
      X->>B: exito()
      X->>X: firmar token HMAC, 12 h, con jti
      X-->>F: Sesion (token, nombre, rol)
    end
  end
  F->>S: GET /api/v1/auditoria con Authorization: Bearer
  S->>S: límite por IP y registro del acceso remoto
  S->>O: pasa
  O->>O: exige("analista", "cientifico")
  alt rol permitido
    O-->>F: 200 lista de FilaAuditoria
  else rol distinto o token revocado
    O-->>F: 401 o 403
  end
  U->>F: cerrar sesión
  F->>O: POST /api/v1/sesion/salir
  O->>O: agregar jti a los revocados
```

### 6.3 Corte del 4G: respaldo Iridium y entrega al volver

```mermaid
sequenceDiagram
  autonumber
  participant C as CapaCritica
  participant G as Gateway
  participant Q as Cola
  participant RE as Reenviador
  participant SA as Satelital (Iridium SBD)
  participant A as Central · API
  participant V as Visualizador

  Note over G,A: el enlace 4G se cae
  G->>Q: agregar(tramas aceptadas)
  RE->>A: enviar(lote)
  A--xRE: sin respuesta
  RE->>RE: no avanza el cursor · reintento con espera creciente
  C->>G: cambio de alerta
  G->>SA: enviar(TIPO_ALERTA) · 6 B + 7 B por sensor
  SA-->>A: mensaje corto (≤ 340 B)
  loop cada 15 min
    G->>SA: enviar(TIPO_RESUMEN) · estado de cada sensor
    SA-->>A: mensaje corto
  end
  A-->>V: troncal = iridium · cola pendiente en aumento
  Note over G,A: vuelve el 4G
  RE->>Q: pendientes(lote) desde el cursor
  RE->>A: POST /central/bronze
  A-->>RE: 200 OK
  RE->>Q: confirmar(fin)
  A-->>V: troncal = internet · cola en 0
```

Por el satélite no viajan las tramas: van el cambio de alerta al instante y un resumen cada 15 min. Las tramas
completas quedan en la cola y la central descarta los repetidos por `(node_id, seq)`.

---

## 7. Diagrama de distribución

```mermaid
flowchart TB
  subgraph Q["Quebrada Santa Gracia"]
    subgraph N01["«device» Nodo sensor N01 · Valle Lambert"]
      F1["«artifact» firmware sensor<br/>ESP32-S3 + SX1262"]
    end
    subgraph N03["«device» Nodo sensor N03 · Islón"]
      F3["«artifact» firmware sensor"]
    end
    subgraph N02["«device» Repetidor N02 · Cerro Rosario"]
      F2["«artifact» firmware repetidor<br/>transporte Reticulum"]
    end
  end

  subgraph GW["«device» Gateway Edge · Cerro Grande · Orange Pi AIpro (Ascend 310B, 5–12 W)"]
    RN["«device» T-Beam con firmware RNode (USB)"]
    subgraph GPY["«executionEnvironment» Python 3"]
      GA["«artifact» gateway/<br/>rns_gateway · ingesta · capa_critica · reenvio"]
      IB["«artifact» inferencia_borde<br/>borde.mindir (MindSpore Lite + CANN) o borde.npz"]
    end
    NPU["«device» NPU Ascend 310B"]
    LED["«device» Semáforo LED local"]
    GD[("Parquet + cola NDJSON<br/>sin base de datos")]
    IR["«device» Módem Iridium SBD"]
  end

  subgraph SRV["«device» Servidor central · PC INACAP o ECS de Huawei Cloud"]
    subgraph SPY["«executionEnvironment» Python 3 · uvicorn"]
      API["«artifact» central/ (FastAPI)<br/>127.0.0.1:8000"]
      PIPE["«artifact» central.pipeline<br/>Plata · Oro · modelo"]
      DIST["«artifact» frontend/dist<br/>build React"]
    end
    PG[("«executionEnvironment» PostgreSQL 17 (o RDS for PostgreSQL)<br/>localhost:5432 · base viqu_huawei")]
    CFD["«artifact» cloudflared<br/>túnel saliente"]
    INI["«artifact» iniciador pywebview<br/>Abrir ViQu-Huawei.exe"]
  end

  CF["«node» Cloudflare<br/>túnel + Access"]
  subgraph CLI["«device» Equipo del usuario"]
    NAV["«executionEnvironment» Navegador<br/>visualizador por rol"]
  end
  EXT["«node» Sistema externo<br/>consumidor de /api/datos/v1"]
  SATN["«node» Red Iridium"]
  subgraph HWC["«node» Huawei Cloud · LA-Santiago"]
    IOTDA["«executionEnvironment» IoTDA<br/>dispositivo ViQuEstado · sombra"]
    DCSN[("DCS for Redis")]
    OBS[("OBS<br/>respaldo Bronce y modelos")]
    MA["«executionEnvironment» ModelArts<br/>MindSpore → borde.mindir"]
  end

  F1 -- "LoRa 915 MHz · Reticulum" --> F2
  F3 -- "LoRa 915 MHz · Reticulum" --> F2
  F2 -- "LoRa · 11,4 km" --> RN
  RN -- "USB serie" --> GA
  GA --> GD
  GA -- "HTTPS · mTLS 1.3 · 4G" --> API
  GA --> IR
  GA --> IB
  IB -- "CANN" --> NPU
  GA --> LED
  GA -. "MQTT/TLS 8883 · copia y sombra" .-> IOTDA
  API -. "VIQU_REDIS_URL" .-> DCSN
  PIPE -. "obsutil" .-> OBS
  MA -. "borde.mindir" .-> IB
  IR -- "SBD ≤ 340 B" --> SATN
  SATN -.-> API
  API -- "psycopg" --> PG
  PIPE -- "psycopg" --> PG
  API --> DIST
  INI -- "HTTP local" --> API
  CFD -- "HTTP local" --> API
  CFD -- "HTTPS saliente" --> CF
  NAV -- "HTTPS + SSE" --> CF
  EXT -- "HTTPS + clave de API" --> CF
```

| Nodo | Estado real hoy | Notas |
|---|---|---|
| Nodos sensores, repetidor, gateway, módem Iridium | **Simulados** (`simulacion/en_vivo.py`) con el mismo código del gateway | Hardware físico previsto para 2027; TRL 3 |
| Servidor central | Funciona en el equipo de desarrollo (Windows 11) y por Docker | Servicio solo en 127.0.0.1; PostgreSQL solo en localhost |
| Túnel y Cloudflare Access | Preparado, pendiente de cuenta | `lanzador/tunel.py`, `docs/PUBLICACION.md` §4 |
| Variante en la nube | `docker-compose.yml`: servicios `postgres`, `historia` y `api` | Delante va un proxy HTTPS o el mismo túnel |
| Gateway Orange Pi AIpro + NPU Ascend | **Sin probar en placa**: el código usa MindSpore Lite 2.x y vuelve a numpy si falla | `docs/HUAWEI.md` §3 y §6 |
| Huawei Cloud (ECS, RDS, DCS, IoTDA, OBS, ModelArts) | Preparado con presupuesto cero; se enciende solo para la demo | `docs/HUAWEI_CLOUD.md`, `docker-compose.huawei.yml` |

En el piloto, gateway y central pueden ser el mismo equipo: sin `EDGE_CENTRAL_URL` la cola solo se acumula y
`central.pipeline` carga el Bronce local.

---

## 8. Diagrama de objetos

Instantánea del piloto. Los objetos del territorio y sus valores son los del repositorio (`geo/quebradas.json`,
`geo/red_piloto.json`, `config.ALERTA`). **La lectura y la alerta son valores de ejemplo** de una corrida simulada, no
mediciones.

```mermaid
flowchart TB
  q["santaGracia : Quebrada<br/>id = santa-gracia<br/>comuna = La Serena<br/>fase = 1<br/>largo_km = 64,49<br/>area_km2 = 1075,1<br/>tipo_evento = crecida"]
  t["descarga : Tramo<br/>id = santa-gracia-descarga<br/>posicion = descarga<br/>km_desde = 0,0<br/>km_hasta = 3,1"]
  n01["n01 : Estacion<br/>id = 1 · rol = sensor<br/>nombre = N01 … (Valle Lambert)<br/>posicion = cabecera<br/>lat = -29,852686 · lon = -71,121605<br/>cota_m = 180"]
  n03["n03 : Estacion<br/>id = 3 · rol = sensor<br/>nombre = N03 … (Islón)<br/>posicion = salida<br/>lat = -29,893974 · lon = -71,170437<br/>cota_m = 88"]
  n02["n02 : Estacion<br/>id = 2 · rol = relay<br/>nombre = N02 Repetidor (Cerro Rosario)<br/>cota_m = 581"]
  gw["gw : Estacion<br/>id = 0 · rol = gateway<br/>nombre = GW Edge (Cerro Grande, 513 m)<br/>cota_m = 513"]
  u["umbralesN03 : Umbrales<br/>amarillo_cm = 40<br/>rojo_cm = 80<br/>subida_amarilla_cm_15min = 10<br/>subida_roja_cm_15min = 25"]
  pi["rutaD201 : PuntoImpacto<br/>id = osm-w1116320487<br/>tipo = camino<br/>km_desembocadura = 1,81<br/>distancia_cauce_m = 42<br/>fuente = OpenStreetMap"]
  en["gwN02 : EnlaceRed<br/>a = 0 · b = 2<br/>d_km = 11,41<br/>margen_db = 43,5<br/>usado = true · cerrado = true"]
  l["lecturaN03 : LecturaTelemetria (ejemplo)<br/>node_id = 3<br/>nivel_cm = 86<br/>tasa_cm_min = 1,9<br/>lluvia_1h_mm = 14<br/>severidad = ROJO<br/>confirmado = true"]
  pr["prev30 : Prevision (ejemplo)<br/>horizonte_min = 30<br/>nivel_pred_cm = 104<br/>alerta_roja = true"]
  e["etaD201 : Eta (ejemplo)<br/>punto_id = osm-w1116320487<br/>minutos = 4<br/>metodo = distancia ÷ 5 m/s"]
  a["alerta1 : AlertaOperativa (ejemplo)<br/>node_id = 3<br/>estado = ROJO<br/>cambio = AMARILLO→ROJO<br/>confirmado = true"]

  q --- t
  q --- n01
  q --- n03
  q --- pi
  n03 --- u
  n02 --- en
  gw --- en
  l -.-> n03
  l --- pr
  l --- e
  e -.-> pi
  a -.-> n03
```

---

## 9. Modelo de datos (entidad-relación)

Las tres tablas con clave se crean en `central/sql/010_base.sql`. Las de la analítica las crea
`comun/almacen.escribir()` desde los DataFrames de Plata y Oro, por lo que su esquema sigue al código.

```mermaid
erDiagram
  NODO ||--o{ BRONZE_TRAMA : "envía"
  NODO ||--o{ GOLD_ALERTA : "origina"
  BRONZE_TRAMA ||--o| SILVER_LECTURAS : "se valida en"
  SILVER_LECTURAS }o--|| GOLD_SERIE_5MIN : "se agrega en"
  GOLD_SERIE_5MIN ||--o{ GOLD_PREDICCIONES : "alimenta"
  GOLD_SERIE_5MIN ||--o{ GOLD_EVENTOS : "delimita"

  NODO {
    int node_id PK
    text nombre
    text rol "sensor, relay o gateway"
    text quebrada
    float lat
    float lon
    int altura_sensor_cm
  }
  BRONZE_TRAMA {
    int node_id PK
    bigint seq PK
    text gateway
    timestamptz ts "hora del nodo"
    timestamptz rx "llegada al gateway"
    int bateria_mv
    int distancia_cm
    real lluvia_mm
    real humedad_pct
    int flags
    smallint vib_nivel
    real rssi_dbm
    real snr_db
    smallint saltos
    real latencia_s
    text payload_hex "los 24 B originales"
  }
  GOLD_ALERTA {
    text gateway PK
    text hmac PK
    text hmac_prev
    int node_id
    timestamptz ts
    text estado
    text cambio
    boolean confirmado
    text mensaje
    jsonb registro
  }
  SILVER_LECTURAS {
    int node_id
    bigint seq
    timestamptz ts
    float nivel_kf
    boolean lectura_valida
    boolean atipico
  }
  GOLD_SERIE_5MIN {
    int node_id
    timestamptz ts
  }
  GOLD_PREDICCIONES {
    int node_id
    timestamptz ts
  }
  GOLD_EVENTOS {
    int node_id
    timestamptz ts_inicio
  }
```

Otras tablas: `silver_estado_nodos`, `gold_red`, `gold_bateria_1h`, `gold_tendencia`, `gold_cuarentena`, las del
análisis histórico `gold_hist_*` y el esquema `historico` (`estacion`, `lluvia_diaria`, `lluvia_horaria`,
`lluvia_mensual`, `evento`, `caudal_horario`, `procedencia`, `estacion_excluida`, con las vistas
`lluvia_diaria_valida` y `lluvia_horaria_valida`). Las columnas de `gold_*` no se listan completas en el dibujo
porque las define el DataFrame: se consultan en el rol Tesista → Medallón.

---

## 10. Diagrama de estados de la alerta

Reglas deterministas de `comun/reglas.py` con la coherencia de `gateway/capa_critica.py`. Umbrales en `config.ALERTA`.

```mermaid
stateDiagram-v2
  [*] --> VERDE
  GRIS --> VERDE : vuelve un dato confiable
  VERDE --> AMARILLO : nivel ≥ 40 cm, subida ≥ 10 cm en 15 min,<br/>lluvia ≥ 5 mm en 1 h o geófono sobre su umbral
  AMARILLO --> ROJO : nivel ≥ 80 cm, subida ≥ 25 cm en 15 min,<br/>lluvia ≥ 12 mm en 1 h o cable de ruptura
  VERDE --> ROJO : cable de ruptura o salto con respaldo
  AMARILLO --> ROJO_SC : señal de rojo sin evidencia<br/>(sin respaldo físico, sin lluvia y sin vecino)
  ROJO_SC --> ROJO : aparece la evidencia
  ROJO --> AMARILLO : baja con histéresis
  AMARILLO --> VERDE : baja con histéresis
  ROJO_SC --> AMARILLO : baja con histéresis
  VERDE --> GRIS : sin dato confiable
  AMARILLO --> GRIS : sin dato confiable
  ROJO --> GRIS : sin dato confiable
  VERDE --> SIN_SENAL : calla sin riesgo vigente<br/>(aviso de mantención)
  SIN_SENAL --> VERDE : vuelve la señal
  VERDE --> ROJO_SC : calla con riesgo sin señal de flujo<br/>(solo lluvia) o con el repetidor callado
  AMARILLO --> ROJO_SC : calla con riesgo sin señal de flujo<br/>o con el repetidor callado
  VERDE --> ROJO : calla con señal de flujo del vecino<br/>o pronóstico de borde en rojo
  AMARILLO --> ROJO : calla con señal de flujo propia, del vecino<br/>o pronóstico de borde en rojo
```

- **GRIS** significa «sin dato confiable»: un sensor con falla nunca se muestra como verde.
- **ROJO_SC** es «ROJO sin confirmar»: se registra igual, con la indicación de verificar el sensor antes de escalar.
- El geófono por sí solo nunca da rojo; respalda un salto brusco de nivel en el Kalman.
- **Pérdida de señal** (`CapaCritica.vigilar`, `config.SILENCIO`): un sensor que calla más de 3 ciclos (nunca menos de
  5 min) se evalúa con el riesgo de la última hora. Sin riesgo es un aviso de mantención; con riesgo pasa a ROJO, porque
  puede ser el sensor arrastrado por el aluvión. Queda **confirmado** si hay una señal de flujo: la propia, la de un
  vecino de la misma quebrada o un pronóstico de borde en rojo; y **sin confirmar** si solo llovía o si también calló
  el repetidor. Que el pronóstico de borde baste para confirmar es una excepción a la regla de que el modelo no decide
  la alerta; está abierta como decisión del equipo (documento maestro §2.2).

---

## Documentos de diseño relacionados

- [VISUALIZADOR.md](../VISUALIZADOR.md): contrato `/api/v1`, modos y mapa.
- [DISENO_UX_UI.md](../DISENO_UX_UI.md) y [GUIA_ESTILO.md](../GUIA_ESTILO.md): diseño de la interfaz.
- [TRAMA.md](../TRAMA.md): trama de 24 B byte a byte.
- [RETICULUM.md](../RETICULUM.md) y [RED_LORA.md](../RED_LORA.md): malla y presupuesto de enlace.
- [FUNCIONAMIENTO.md](../FUNCIONAMIENTO.md): la secuencia completa, paso a paso (escrito para `prototipo_crea`; la
  parte de la app Streamlit no aplica a ViQu).
- [HARDWARE.md](../HARDWARE.md) y [NODO_V2.md](../NODO_V2.md): equipos de terreno.
