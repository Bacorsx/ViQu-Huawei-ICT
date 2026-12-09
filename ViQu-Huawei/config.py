"""Configuración central de ViQu (Vigía de Quebrada): monitoreo hidrometeorológico y alerta temprana de crecidas.

Versión aparte de prototipo_crea/ (que no se modifica): mismo backend Medallón, base propia `viqu` y visualizador
React por rol (frontend/). Los valores son tentativos y se ajustarán con las pruebas de laboratorio y terreno.
"""
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
GEO = RAIZ / "geo"                        # geometría versionada: sitio, red por fase, hidrografía y sombreado
FRONTEND_DIST = RAIZ / "frontend" / "dist"  # build del visualizador (lo sirve la API, central/api.py)
# Despliegue del servidor: «local» (edge, este equipo o el de la institución) o «nube». Solo informa al visualizador.
DESPLIEGUE = os.environ.get("VIQU_DESPLIEGUE", "local")
TRL = int(os.environ.get("VIQU_TRL", "3"))      # TRL 3: validación en simulación; TRL 4+: prototipo físico en terreno
# Carpeta de datos de la corrida (EDGE_DATOS permite tener la historia por lotes y la
# corrida con firmware separadas); los modelos entrenados pueden venir de otra carpeta.
DATOS = Path(os.environ.get("EDGE_DATOS", RAIZ / "datos"))
BRONZE = DATOS / "bronze"                 # archivo local del gateway (Parquet): el gateway no usa base de datos
MODELOS = Path(os.environ.get("EDGE_MODELOS", DATOS / "modelos"))
CUARENTENA = DATOS / "cuarentena"         # tramas rechazadas en el gateway, con su motivo
AIRE_LOG = DATOS / "aire.jsonl"           # tráfico LoRa registrado por el medio virtual


def _url_base() -> str:
    """UNA sola base de datos: PostgreSQL en la central (Bronze recibido, Silver, Gold, predicciones y alertas).
    Se toma de EDGE_DB_URL o, si no está, de credenciales.json → postgres.url (no se sube a git)."""
    if os.environ.get("EDGE_DB_URL"):
        return os.environ["EDGE_DB_URL"]
    try:
        import json
        return json.loads((RAIZ / "credenciales.json").read_text(encoding="utf-8-sig"))["postgres"]["url"]
    except (OSError, ValueError, KeyError, TypeError):
        return ""


DB_URL = _url_base()

for _d in (BRONZE, MODELOS, CUARENTENA):
    _d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Seguridad. Reticulum cifra cada paquete hacia el gateway; además cada nodo firma
# su telemetría con HMAC usando una clave propia derivada de esta clave maestra.
# SOLO PARA EL PROTOTIPO: en terreno la maestra vive solo en el gateway (fuera del
# repositorio) y cada nodo recibe únicamente su clave derivada (gateway/aprovisionar.py).
# ---------------------------------------------------------------------------
CLAVE_MAESTRA_PRUEBA = "000102030405060708090a0b0c0d0e0f"
CLAVE_MAESTRA_HEX = os.environ.get("EDGE_CLAVE_MAESTRA", CLAVE_MAESTRA_PRUEBA)
# Ingreso al visualizador: SIEMPRE usuario y clave (el servidor decide el rol). SESION_LIBRE = True devuelve el
# antiguo «modo prototipo» (sin usuarios creados, el rol se elige sin clave y solo desde este equipo): lo activan
# las pruebas con monkeypatch, nunca la operación. La demo de feria no pasa por aquí (datos grabados, sin servidor).
SESION_LIBRE = False


def usa_clave_de_prueba() -> bool:
    """El gateway en modo terreno se niega a partir con la clave del repositorio (gateway/rns_gateway.py)."""
    return CLAVE_MAESTRA_HEX.lower() == CLAVE_MAESTRA_PRUEBA

# ---------------------------------------------------------------------------
# Red del prototipo (Plan 2027, etapa 15): gateway en CERRO GRANDE (513 m, junto a la estación CEAZA-Met CGR) con vista
# a las quebradas; repetidores donde el relieve lo exige; INACAP queda solo como CENTRAL (servidor y base).
#   sensores de la quebrada ─→ repetidor(es) ─→ gateway en Cerro Grande ─(4G; respaldo satelital Iridium SBD)─→ central
# Sensores y repetidores solo transmiten tramas LoRa sobre Reticulum. El gateway es el único equipo con enlace
# alternativo hacia la central (gateway/enlace.py). La red concreta (qué repetidores, por dónde va cada sensor) la
# calcula herramientas/planificar_red.py con el relieve real y queda en geo/red_<fase>.json.
# Usar Cerro Grande requiere acuerdo con CEAZA; todo se confirma midiendo RSSI/SNR en terreno (TRL 5).
# SITIO DEL PILOTO (herramientas/geografia.py; a confirmar con el reconocimiento en terreno):
#   Quebrada Santa Gracia (La Serena): se activó el 18-07-2026 y cortó la ruta D-201. Los sensores van sobre el cauce
#   real, a 7 km uno del otro (km 3,1 y 10,1 desde la desembocadura): N03 en San Roque (Islón), antes de las casas y la
#   ruta; N01 en Valle Lambert.
# ---------------------------------------------------------------------------
SENSORES_PILOTO = {
    1: {"nombre": "N01 Sensor Q. Santa Gracia · aguas arriba (Valle Lambert)", "lat": -29.852686, "lon": -71.121605,
        "altura_sensor_cm": 300, "quebrada": "Quebrada Santa Gracia", "posicion": "cabecera", "orden": 0,
        "km_cauce": 0.0, "km_desembocadura": 10.1},
    3: {"nombre": "N03 Sensor Q. Santa Gracia · salida (Islón)", "lat": -29.893974, "lon": -71.170437,
        "altura_sensor_cm": 250, "quebrada": "Quebrada Santa Gracia", "posicion": "salida", "orden": 1,
        "km_cauce": 7.0, "km_desembocadura": 3.1},
}
# Cerro Grande, La Serena: coordenadas de la estación CEAZA-Met «La Serena [Cerro Grande]» (CGR), cota 513 m
GATEWAY_SITIO = {"nombre": "GW Edge (Cerro Grande, 513 m)", "lat": -29.938475, "lon": -71.223505, "cota_m": 513}
# INACAP Sede La Serena, Av. Francisco de Aguirre 0389 (OpenStreetMap, way 90926645): servidor de la central
CENTRAL = {"nombre": "Central (INACAP La Serena)", "lat": -29.9063735, "lon": -71.2669885}
# Supuestos de la planificación (herramientas/planificar_red.py). Antenas dentro del límite SUBTEL (≤ 5 dBi).
RED = {
    "margen_min_db": 10.0,          # un salto se da por «cerrado» con ≥ 10 dB sobre el límite de demodulación
    "saltos_max": 3,                # sensor → (repetidor) → (repetidor) → gateway
    "distancia_max_km": 25.0,
    "radio_candidatos_km": 15.0,
    "celda_candidatos_m": 300.0,
    "candidatos_max": 60,
    "antena": {"sensor": {"altura_m": 3.0, "ganancia_dbi": 3.0},     # poste en la orilla
               "relay": {"altura_m": 6.0, "ganancia_dbi": 5.0},      # mástil en la cumbre
               "gateway": {"altura_m": 6.0, "ganancia_dbi": 5.0}},
}
# Placa del nodo sensor (docs/NODO_V2.md §3): corriente en reposo entre mediciones (mA). Los prototipos de banco son
# T-Beam + powerTimer; la placa propia ViQu V2 no necesita la powerTimer (reposo ≈ 20 µA, estimado: medir en banco).
NODO_PLACAS = {
    "tbeam_powertimer": {"nombre": "T-Beam Supreme + powerTimer", "reposo_ma": 0.00005, "deep_sleep_ma": 0.6},
    "tbeam": {"nombre": "T-Beam Supreme sin powerTimer", "reposo_ma": 0.6, "deep_sleep_ma": 0.6},
    "viqu_v2": {"nombre": "Placa propia ViQu V2", "reposo_ma": 0.02, "deep_sleep_ma": 0.02},
}
NODO_PLACA = os.environ.get("EDGE_PLACA", "tbeam_powertimer")
# Respaldo satelital del gateway (gateway/enlace.py): Iridium SBD, mensajes salientes de hasta 340 B. Costo del
# módem, la antena y el plan: a cotizar con el proveedor (no se inventan precios).
SATELITE = {"servicio": "Iridium SBD", "max_bytes": 340, "resumen_cada_min": 15, "costo_mensaje_clp": None,
            "costo_modem_clp": None, "costo_plan_mes_clp": None}
# Fases de despliegue de la red (herramientas/planificar_red.py → geo/red_<fase>.json). Se elige en la
# app (Red y equipos → Fase de la red), que la guarda en datos/fase_red.json; EDGE_RED la fija por proceso (pruebas).
FASES = {
    "piloto": {"nombre": "Piloto", "texto": "Quebrada Santa Gracia: 2 sensores, 1 repetidor y el gateway de Cerro Grande."},
    "zona": {"nombre": "Zona La Serena", "texto": "Cuatro quebradas (Santa Gracia, Marquesa, de Talca y El Arrayán) "
             "con el mismo gateway: sensores de las otras tres en ubicación ilustrativa."},
    "compartida": {"nombre": "Red compartida", "texto": "La zona más sensores de clientes privados que vigilan una "
                   "quebrada cercana con la misma red (clientes y ubicaciones ilustrativos)."},
}
# Clientes de la red: el público (municipio, COGRID) y privados que contratan el monitoreo de una quebrada cercana.
# ILUSTRATIVOS: muestran el modelo de red compartida (docs/RED_LORA.md §6), no acuerdos existentes. Un cliente privado
# ve solo sus sensores; el COGRID ve todos, porque una crecida en la quebrada de un privado también es riesgo público.
CLIENTES = {
    "publico": {"nombre": "Red pública (municipio y COGRID)"},
    "privado_a": {"nombre": "Cliente privado A", "quebrada": "Quebrada Martínez", "km_desde_salida": 3.0,
                  "rubro": "infraestructura vial (cruce de la quebrada con un camino)"},
    "privado_b": {"nombre": "Cliente privado B", "quebrada": "Estero El Culebrón", "km_desde_salida": 2.0,
                  "rubro": "instalación industrial junto al estero"},
}
FASE_ARCHIVO = DATOS / "fase_red.json"


def _fase_guardada() -> str:
    try:
        import json
        f = json.loads(FASE_ARCHIVO.read_text(encoding="utf-8")).get("fase")
    except (OSError, ValueError, AttributeError):
        return "piloto"
    return f if f in FASES else "piloto"


FASE_RED = os.environ.get("EDGE_RED") or _fase_guardada()
RED_PLAN = GEO / f"red_{FASE_RED}.json"


def _red_planificada() -> dict:
    try:
        import json
        return json.loads(RED_PLAN.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


_PLAN = _red_planificada()
_VIA = {s["id"]: next((v for q in _PLAN.get("cobertura", {}).values() for v in q if v["id"] == s["id"]), {})
        for s in _PLAN.get("sensores", [])}
if _PLAN:
    # solo lo que llega al gateway principal (id 0): los gateways adicionales de la fase «zona» aún no se simulan
    NODOS_BASE = {
        **{r["id"]: {"nombre": r["nombre"], "rol": "relay", "lat": r["lat"], "lon": r["lon"], "altura_sensor_cm": None,
                     "quebrada": None, "via": list(r.get("via") or []), "cota_m": r.get("cota_m")}
           for r in _PLAN["repetidores"] if r.get("gateway", 0) == 0},
        **{s["id"]: {**SENSORES_PILOTO.get(s["id"], {}), "nombre": s["nombre"], "rol": "sensor", "lat": s["lat"],
                     "lon": s["lon"], "quebrada": s["quebrada"], "posicion": s["posicion"],
                     "via": list(_VIA[s["id"]].get("via") or []), "via_respaldo": _VIA[s["id"]].get("via_respaldo"),
                     "ilustrativo": s.get("ilustrativo", False), "cliente": s.get("cliente", "publico")}
           for s in _PLAN["sensores"] if _VIA.get(s["id"], {}).get("gateway") == 0},
    }
    for _nid, _n in NODOS_BASE.items():           # ubicación ilustrativa en otras quebradas: orden y tramo supuestos
        if _n["rol"] == "sensor" and _nid not in SENSORES_PILOTO:
            _n |= {"altura_sensor_cm": 250, "orden": 0 if _n["posicion"] == "cabecera" else 1,
                   "km_cauce": 0.0 if _n["posicion"] == "cabecera" else 7.0}
    # pérdida por terreno de cada par (id 0 = gateway principal), del perfil real (Deygout sobre GLO-30)
    PERDIDA_TERRENO_DB = {(e["a"], e["b"]): e["perdida_db"] for e in _PLAN.get("enlaces", [])}
else:                                              # sin planificación: la red anterior del piloto (Cerro Los Loros)
    NODOS_BASE = {
        1: {**SENSORES_PILOTO[1], "rol": "sensor", "via": [2]},
        2: {"nombre": "N02 Repetidor (Cerro Los Loros, 517 m)", "rol": "relay", "lat": -29.8655027, "lon": -71.1998713,
            "altura_sensor_cm": None, "quebrada": None, "via": []},
        3: {**SENSORES_PILOTO[3], "rol": "sensor", "via": [2]},
    }
    PERDIDA_TERRENO_DB = {(1, 2): 22.5, (2, 3): 18.9, (0, 2): 0.0, (0, 3): 25.4, (1, 3): 27.8}
# Nodos conectados después (capa 1 → «Conectar nodo nuevo», gateway/aprovisionar.py). Son los equipos que el gateway
# acepta además de los del piloto; no llevan claves (la clave de cada nodo se deriva de la maestra en el gateway).
# Los simuladores solo reproducen NODOS_BASE: un nodo nuevo es un equipo real que aparece cuando envía su primera trama.
NODOS_REGISTRADOS = DATOS / "nodos_registrados.json"


def _registrados() -> dict:
    try:
        import json
        crudos = json.loads(NODOS_REGISTRADOS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {int(k): v for k, v in crudos.items() if int(k) not in NODOS_BASE}


NODOS = NODOS_BASE | _registrados()

# Corrida en vivo (simulacion/en_vivo.py y central/pipeline.py vivo): carpeta propia del «terreno simulado»
DIR_VIVO = Path(os.environ.get("EDGE_VIVO", RAIZ / "datos" / "vivo"))
GATEWAY = {**GATEWAY_SITIO,
           # perfil de terreno (diagnóstico p. 8): mini-PC sin ventilador de 5–12 W, un solo motor embebido (Parquet +
           # cola), sin PostgreSQL ni servicios pesados; PostgreSQL solo en la central
           "consumo_w": (5, 12), "base": "Parquet + cola"}
# SF10: en cañones sin línea de vista SF7–SF8 no alcanzan (Hernández Ortiz et al., 2026; diagnóstico §2)
# ganancia_antena_dbi / perdida_cable_db: los de la antena y el cable realmente instalados (deben coincidir con los
# declarados en el Test Report y en la página del código QR de SUBTEL, docs/NORMATIVA.md)
LORA = {"frecuencia_mhz": 915.0, "ancho_banda_khz": 125, "sf": 10, "cr": 5, "potencia_dbm": 17,
        "ganancia_antena_dbi": 3.0, "perdida_cable_db": 0.5}

# Norma técnica de Equipos de Alcance Reducido (SUBTEL, Res. Exenta 1.985 de 2017 y modificaciones; diagnóstico p. 12).
# Se adopta el límite más estricto (literal j.3) y antena de hasta 5 dBi. VERIFICAR con la norma vigente antes de
# instalar: estos valores son los que informa el diagnóstico, no una certificación.
NORMA_RADIO = {
    "banda_mhz": (915.0, 928.0),
    "pire_max_dbm": 27.0,                # 500 mW (literal j.3: espectro ensanchado o modulación digital)
    "pire_max_subbanda_dbm": 30.0,       # 1 W en 913–919 y 925–928 MHz (literal j.4); no se usa como límite del diseño
    "ganancia_antena_max_dbi": 5.0,
    "potencia_max_sx1262_dbm": 22.0,
}


def pire_dbm(radio: dict | None = None) -> float:
    """Potencia isótropa radiada equivalente: potencia del transmisor + ganancia de antena − pérdidas del cable."""
    r = radio or LORA
    return r["potencia_dbm"] + r.get("ganancia_antena_dbi", 0.0) - r.get("perdida_cable_db", 0.0)


def verificar_potencia(radio: dict | None = None) -> list[str]:
    """Incumplimientos de la configuración de radio frente a NORMA_RADIO (lista vacía = cumple)."""
    r, n = radio or LORA, NORMA_RADIO
    fallas = []
    if not n["banda_mhz"][0] <= r["frecuencia_mhz"] <= n["banda_mhz"][1]:
        fallas.append(f"frecuencia {r['frecuencia_mhz']} MHz fuera de {n['banda_mhz'][0]}–{n['banda_mhz'][1]} MHz")
    if r["potencia_dbm"] > n["potencia_max_sx1262_dbm"]:
        fallas.append(f"potencia {r['potencia_dbm']} dBm sobre el máximo del SX1262 ({n['potencia_max_sx1262_dbm']} dBm)")
    if r.get("ganancia_antena_dbi", 0.0) > n["ganancia_antena_max_dbi"]:
        fallas.append(f"antena de {r['ganancia_antena_dbi']} dBi sobre {n['ganancia_antena_max_dbi']} dBi")
    if pire_dbm(r) > n["pire_max_dbm"]:
        fallas.append(f"p.i.r.e. {pire_dbm(r):.1f} dBm sobre {n['pire_max_dbm']} dBm")
    return fallas

# Encuadre legal (Ley 21.364, SINAPRED; diagnóstico p. 13): plataforma complementaria y de apoyo a la decisión. La
# facultad de declarar alertas y ordenar evacuaciones es de SENAPRED con los COGRID; el sistema no la ejerce.
ENCUADRE = {
    "nombre": "Plataforma de telemetría hidrometeorológica complementaria y sistema de apoyo a la toma de decisiones",
    "usuarios": "Unidades de Gestión del Riesgo municipales (COGRID), SENAPRED, organizaciones de usuarios de agua e "
                "infraestructura crítica",
    "aviso": "Prototipo de apoyo a la decisión · uso restringido a personal autorizado (COGRID / SENAPRED). "
             "No es un sistema de alerta a la población ni emite órdenes de evacuación.",
    "accion_rojo": "informar al encargado comunal de emergencias (COGRID): evaluar la activación del protocolo del "
                   "Plan Comunal de Emergencia",
    "accion_amarillo": "vigilar la quebrada y verificar el estado de los sensores",
    "accion_sin_confirmar": "verificar el sensor en terreno o por cámara antes de escalar al COGRID (sin lluvia, "
                            "vibración ni vecino que respalde el nivel)",
}

INTERVALO_NORMAL_S = 300      # 5 min
INTERVALO_RAPIDO_S = 60       # transmisión adaptativa cuando el nivel sube rápido

# ---------------------------------------------------------------------------
# Reglas deterministas de alerta (semáforo). Referenciales, a calibrar.
# ---------------------------------------------------------------------------
ALERTA = {
    "amarillo": {"nivel_cm": 40, "subida_15min_cm": 10, "lluvia_1h_mm": 5},
    "rojo":     {"nivel_cm": 80, "subida_15min_cm": 25, "lluvia_1h_mm": 12},
}
# Fuentes externas con clave (comun/credenciales.py, herramientas/descargar_fuentes.py). Las rutas del servicio de la DMC
# vienen de su documentación pública (climatologia.meteochile.gob.cl/application/documentacion/getDocumento/<n>); si la
# DMC las cambia, se corrigen aquí sin tocar el código.
FUENTES = {
    "dmc": {"base": "https://climatologia.meteochile.gob.cl/application/servicios",
            "estaciones": "getEstacionesRedEma",                 # red de estaciones automáticas (código, lat, lon, altura, región)
            "datos_mes": "getDatosRecientesEma/{codigo}/{anio}/{mes:02d}",   # datos cada 15 min de un mes (hora UTC)
            "region": "Coquimbo", "lat_min": -32.4, "lat_max": -29.0},
}
# Vibración del suelo (geófono SM-24 + ADS1115), precursora de un flujo de detritos. El nodo compara la velocidad RMS
# con estos umbrales y la envía como dos flags (FLAG_VIB_AMARILLO / FLAG_VIB_ROJO); deben coincidir con
# firmware/src/ConfigNodo.h (vib_amarillo_um_s, vib_rojo_um_s). Sobre el amarillo el nodo pasa a modo rápido.
VIBRACION = {
    "amarillo": {"vib_um_s": 40},
    "rojo":     {"vib_um_s": 250},
}
# Velocidad del frente de crecida por el cauce (flujo de detritos: 3–10 m/s). Es UNA sola para todo ViQu: el escenario
# simulado la usa para llevar lo que pasa por la cabecera hasta el sensor de salida, y la app para estimar la llegada a
# los puntos de impacto (ONDA, más abajo). Antes eran dos (5 m/s en el simulador y 3 m/s en la llegada) y no
# calzaban: el desfase N01→N03 medido en la simulación es de 20 min (≈ 5,8 m/s; herramientas/desfase.py).
# 5 m/s queda del lado seguro para la llegada: si el frente es más lento (2–4 m/s en crecidas de agua), llega después
# de lo anunciado, no antes. La reemplaza la celeridad medida en terreno (datos/sitio/onda.json).
VELOCIDAD_FLUJO_MS = 5.0

# Filtro de Kalman (estado: nivel y velocidad de cambio)
# max_rechazos: saltos seguidos y coherentes (±tolerancia_cm) que se descartan como eco antes de aceptar el nivel nuevo
# (un salto con vibración del suelo o corte reciente del cable se acepta de inmediato: comun/kalman.hay_respaldo).
KALMAN = {"q_nivel": 0.01, "q_vel": 0.002, "r_medicion": 4.0, "p_alerta": 25.0, "gate_sigma": 4.0, "max_rechazos": 2,
          "tolerancia_cm": 15.0}
TRIP_ACTIVO_S = 7200          # el corte del cable de ruptura cuenta como señal de aluvión durante 2 h; después, mantención
KALMAN_FILTRO = {k: v for k, v in KALMAN.items() if k != "p_alerta"}

# Horizontes de predicción en minutos. Antes se justificaban con un tiempo de concentración de 15–60 min (diagnóstico
# pp. 9–10), pero eso no se sostiene (piezas U14 y H4 de la lectura completa, 2026-12-05): los estudios en cuencas
# semiáridas miden Tc de horas, y la morfometría de ViQu da para las subcuencas de N01 y N03 ≈ 7 h (rango de tres
# fórmulas, 6,7–16 h: geo/hidro.json, tc_rango_min). Lo que justifica 15–120 min es la anticipación que dan los
# sensores: la subida que ya empezó en el propio sitio y el paso de la crecida de N01 a N03 (7 km de cauce, ≈ 40 min a
# 5 m/s), que se MIDE con herramientas/desfase.py. Más allá de 2 h el nivel depende de lluvia que aún no cae: un
# horizonte de 3–6 h solo tendría sentido como pre-aviso con el pronóstico de lluvia, no como alerta.
HORIZONTES_MIN = (15, 30, 60, 120)
# Puerta de regresión del registro de modelos (central/registro_modelos.py): una versión nueva no reemplaza a la
# vigente si la precisión, la detección o el PR-AUC de la alerta roja, o el NSE en eventos, caen más que esto (0,02 =
# 2 puntos porcentuales) en algún horizonte.
MODELO_REGRESION = {"tolerancia": 0.02}
# El modelo es EXPERIMENTAL: falta validarlo en terreno durante varias temporadas (redes de bajo costo comparables
# llevan años de prueba antes de darse por validadas). Se muestra junto a cada predicción.
MODELO_EXPERIMENTAL = {
    "experimental": True,
    "motivo": "Modelo experimental: entrenado con nivel simulado y lluvia real de CEAZA-Met, con pocos eventos "
              "documentados en la región. Falta validarlo con nivel medido en terreno durante varias temporadas.",
}

# Componentes exploratorios (anexo del informe y diagnóstico p. 26): disponibles para análisis, apagados en el camino
# productivo. Gumbel y Mann-Kendall se usan solo en el análisis histórico fuera de línea (central/historico.py); el método
# racional y las imágenes satelitales quedaron fuera del código.
EXPLORATORIO = {"mann_kendall": False}

# Análisis histórico de la lluvia (central/historico.py, informe §6.2, §6.6, §10.2 y §10.4). Fuera de línea: entrena y
# contextualiza; la alerta en operación no lo usa (diagnóstico: separar dominios).
HISTORICO = {
    "seco_h": 6,                 # horas sin lluvia que separan dos tormentas en una estación
    "min_mm": 10.0,              # una tormenta con menos lluvia no se cataloga (no produce crecidas)
    "radio_piloto_km": 25.0,     # estaciones cuya lluvia se usa como CONTEXTO regional del piloto (entrenamiento)
    # Representatividad de esa lluvia (pieza U17, brecha de la lectura completa 2026-12-05): en tormentas convectivas
    # la lluvia de una estación representa la de un punto solo a ≈ 2–3 km; a 10–11 km el pico de caudal puede errar
    # hasta −70 %. La estación CEAZA más cercana al piloto está a ≈ 7 km: ninguna es «local». Por eso cada tormenta real
    # lleva la distancia de su estación y una banda, y las métricas del modelo se informan por banda. La lluvia de la
    # quebrada en operación es la del pluviómetro de cada nodo, no la de CEAZA.
    "km_representativa": 3.0,    # ≤ 3 km: representa la lluvia de la quebrada («local»)
    "km_cercana": 10.0,          # ≤ 10 km: «cercana» (sirve para totales, no para el pico); más lejos: «regional»
    "radio_evento_km": 25.0,     # una tormenta «tuvo evento» si hay uno documentado a esta distancia y en sus fechas
    "max_tormentas": 60,         # tormentas reales en la historia de entrenamiento (una por evento regional)
    "seco_entre_h": 48,          # horas secas entre tormentas reales en la historia de entrenamiento
    "anios_min_gumbel": 10,      # años completos mínimos para ajustar Gumbel en una estación
    "meses_min_anio": 10,        # meses con dato para que un año cuente como completo
    "retornos": (10, 25, 50),    # períodos de retorno de referencia (informe §6.2)
    "radio_caudal_km": 30.0,     # estaciones CEAZA cuya lluvia se compara con el caudal de una estación DGA
    "caudal_antes_h": 24,        # horas de caudal antes del evento (caudal base)
    "caudal_despues_h": 96,      # horas después del fin de la lluvia (punta y recesión)
    # umbrales intensidad-duración publicados, I = a·D^b (I en mm/h, D en h): referencia para medir detección y falsas
    # alarmas con los eventos documentados.
    #   Caine, N. (1980). The rainfall intensity-duration control of shallow landslides and debris flows. Geografiska
    #     Annaler A, 62(1–2), 23–27.
    #   Guzzetti, F. et al. (2008). The rainfall intensity–duration control of shallow landslides and debris flows: an
    #     update. Landslides, 5(1), 3–17.
    "umbrales_literatura": {"Caine (1980)": (14.82, -0.39), "Guzzetti et al. (2008)": (2.20, -0.44)},
    # La regla de disparo del simulador (simulacion/hidrologia.py: ≥ 9 mm en 1 h con el suelo cargado), evaluada con la
    # lluvia real y los eventos documentados igual que los umbrales publicados: así se ve si el simulador dispara
    # aluviones con lluvias que en la región sí los produjeron.
    "regla_simulador_mm_1h": 9.0,
}

# Umbral REGIONAL de lluvia para flujos de detritos en la Región de Coquimbo (regresión logística sobre 224 casos de
# 1991–2017, 95,1 % bien clasificados):
#   Mardones, P. (2019). Análisis estadístico de precipitaciones desencadenantes de flujos de detritos en la Región de
#   Coquimbo. Memoria de Geología, Universidad de Chile (PDF en la raíz del repositorio; ec. 5.2, p. 76, y ec. 7.1, p. 89).
#     ln(P / (1 − P)) = −17,094 + 0,005·I0 + 0,072·Pd + 0,209·Pac1
#   P: probabilidad de flujo; I0: altura de la isoterma 0 °C [m s. n. m.]; Pd: lluvia del día [mm];
#   Pac1: lluvia del día anterior [mm]. P ≥ 0,5 es el corte de la memoria (tabla 5.18); 0,9 su caso extremo (ec. 5.5).
# Los nodos no miden la isoterma. Con I0 = 2.500 m (la de referencia, «normal» en simulacion/terreno.py) y sin lluvia
# previa, P = 0,5 se alcanza con 64 mm en el día; con 18 mm el día anterior, con 12 mm. En operación el gateway usa la
# isoterma pronosticada o, sin ella, una conservadora (ISOTERMA_OPERACION, más abajo).
UMBRAL_REGIONAL = {
    "constante": -17.094, "b_isoterma": 0.005, "b_lluvia_dia": 0.072, "b_lluvia_dia_anterior": 0.209,
    "isoterma_ref_m": 2500.0, "corte": 0.5, "corte_extremo": 0.9,
    "fuente": "Mardones (2019), Memoria de Geología, Universidad de Chile, ec. 5.2",
}


def prob_flujo_regional(lluvia_dia_mm, lluvia_dia_anterior_mm, isoterma_m=None):
    """Probabilidad de flujo de detritos según el umbral regional de Mardones (2019). Acepta números o arreglos."""
    import numpy as _np
    u = UMBRAL_REGIONAL
    iso = u["isoterma_ref_m"] if isoterma_m is None else isoterma_m
    z = (u["constante"] + u["b_isoterma"] * _np.asarray(iso, float) + u["b_lluvia_dia"] * _np.asarray(lluvia_dia_mm, float)
         + u["b_lluvia_dia_anterior"] * _np.asarray(lluvia_dia_anterior_mm, float))
    return 1.0 / (1.0 + _np.exp(-z))

# ---------------------------------------------------------------------------
# ViQu · métricas Oro para el visualizador (central/oro.py). Supuestos rotulados, a calibrar en terreno (TRL 4–5).
# ---------------------------------------------------------------------------
# Saturación del suelo = humedad volumétrica (SEN0193, %) / humedad de saturación. 44 % es el tope del modelo de suelo
# de la simulación (simulacion/hidrologia.py) y un valor típico de porosidad de suelos franco-arenosos.
SUELO = {"theta_sat_pct": 44.0}
# Celeridad de la onda de crecida para el ETA a los puntos de impacto aguas abajo: la misma del simulador
# (VELOCIDAD_FLUJO_MS), supuesta hasta medir el desfase real entre N01 y N03.
ONDA = {"celeridad_m_s": VELOCIDAD_FLUJO_MS,
        "metodo": f"distancia por el cauce ÷ celeridad supuesta de {VELOCIDAD_FLUJO_MS:g} m/s (la del simulador; a calibrar)",
        "etiqueta": f"estimado · {VELOCIDAD_FLUJO_MS:g} m/s"}
# Celeridad MEDIDA (herramientas/desfase.py --escribir → datos/sitio/onda.json): reemplaza el supuesto en la llegada Y
# en el simulador, para que los dos sigan iguales.
ONDA_SITIO = DATOS / "sitio" / "onda.json"


def _aplicar_onda_sitio():
    import json as _json
    try:
        o = _json.loads(ONDA_SITIO.read_text(encoding="utf-8"))
        v = float(o["celeridad_m_s"])
    except (OSError, ValueError, KeyError, TypeError):
        return
    if 0.2 <= v <= 15:                         # fuera de esto es un error de medición, no una onda de crecida
        global VELOCIDAD_FLUJO_MS
        VELOCIDAD_FLUJO_MS = v
        ONDA.update(celeridad_m_s=v, metodo=f"distancia por el cauce ÷ celeridad medida de {v:g} m/s ({o.get('fuente', '')})",
                    etiqueta=f"medido · {v:g} m/s")


_aplicar_onda_sitio()
# Ciclo de consolidación del servidor (s): el visualizador marca el dato como VIEJO si supera 2 ciclos.
CICLO_S = int(os.environ.get("VIQU_CICLO_S", "300"))

# ===========================================================================
# ViQu-Huawei (rama ViQu-Huawei): mejoras del análisis de madurez (Investigacion/10_Madurez) y adaptación a Huawei.
# ===========================================================================
# Modo de operación. «simulacion»: los datos vienen del escenario simulado (TRL 3). «terreno»: solo equipos reales
# (gateway con RNode por USB; TRL 4+). La API y el visualizador lo muestran siempre, y los datos de terreno se rotulan
# como tales en el entrenamiento (métricas por origen).
MODO = os.environ.get("VIQU_MODO", "simulacion")
MODOS = ("simulacion", "terreno")

# Pérdida de señal (falencia B1): un sensor que deja de transmitir mientras hay riesgo es la firma del aluvión que
# arrastra el equipo (evaluación externa, P4 y P7). El gateway lo vigila aunque no lleguen tramas.
#   - silencio = más de `ciclos` intervalos esperados sin trama (1 min en modo rápido o con alerta, 5 min en seco);
#   - con riesgo (alerta vigente ≥ amarillo, lluvia de la quebrada, umbral regional o pronóstico de rojo) → ROJO por
#     pérdida de señal; confirmado si había una señal de flujo propia o del vecino, o un pronóstico de rojo; si el
#     repetidor también calló, queda sin confirmar (posible corte de radio, rayo o batería: pregunta de Rodolfo, P5);
#   - sin riesgo → aviso de mantención («verificar equipo»), sin cambiar el semáforo.
SILENCIO = {"ciclos": 3, "min_s": 300, "ventana_riesgo_s": 3600}   # min_s: nunca menos de 5 min (pérdidas sueltas de LoRa)

# Umbral de la alerta roja del modelo (falencia B3). F-beta: beta = 1 es F1; beta = 2 pesa la detección el doble.
# Comparación del 2026-11-19 (herramientas/comparar_umbral.py, validación anidada, mismos datos):
#   60 min: F1 96,0 % precisión / 72,4 % detección (8 falsas alarmas, 74 omisiones)
#           F2 63,5 % / 82,5 % (127 falsas alarmas, 47 omisiones)
# F2 baja las omisiones pero multiplica las falsas alarmas y deja la precisión bajo la meta del 90 % en todos los
# horizontes. Se mantiene F1 para el rojo previsto; F2 queda como candidato para un PRE-AVISO (amarillo previsto),
# que es la manera de priorizar la detección sin perder la credibilidad del rojo (docs/HUAWEI.md).
MODELO_UMBRAL = {"beta": 1.0}

# Isoterma 0 °C estimada (falencia C3): con la temperatura del aire medida a la cota del nodo y el gradiente estándar.
# Si no hay temperatura del aire, se usa UMBRAL_REGIONAL["isoterma_ref_m"]. La trama V1 no trae temperatura del aire:
# la trama V2 (docs/TERRENO.md §5) la agrega; mientras tanto puede cargarse desde la estación CEAZA vecina.
ISOTERMA = {"gradiente_c_por_km": 6.5, "min_m": 500.0, "max_m": 5500.0}

# Isoterma en OPERACIÓN (gateway, comun/isoterma.IsotermaOperativa). La lectura completa de la literatura dejó la
# isoterma fija de 2.500 m como brecha (pieza U12): entre tormentas va de ≈ 600–900 m a ≈ 4.000 m, y con
# b_isoterma = 0,005/m pesa mucho (30 mm en el día: P = 0,08 con 2.500 m y P = 0,52 con 3.000 m). Por eso:
#   - con enlace, la central le baja al gateway la isoterma PRONOSTICADA (Open-Meteo freezing_level_height, modelo, no
#     medición) en la respuesta de cada envío; el gateway usa la mayor de las horas a ±12 h de la lectura (la del día);
#   - sin pronóstico vigente (sin enlace o pronóstico vencido) usa un valor CONSERVADOR alto, no el promedio;
#   - recorta a 3.500 m: sobre eso el umbral queda fuera de su calibración (isotermas de días secos o de verano);
#   - con menos de 10 mm entre el día y el anterior el umbral no se evalúa (con isoterma alta daría P ≥ 0,5 sin lluvia);
#   - además de P informa su rango con la banda de isotermas posibles.
# Es una excepción acotada al principio de «sin información externa en operación»: el pronóstico solo puede SUBIR la
# isoterma respecto de la conservadora si llega y está vigente; sin él el gateway decide igual, solo, y más prudente.
ISOTERMA_OPERACION = {
    "ventana_s": 12 * 3600,           # la isoterma del día: máximo del pronóstico a ±12 h de la lectura
    "cobertura_s": 3 * 3600,          # el pronóstico vale si trae una hora a ≤ 3 h de la lectura
    "max_valida_m": 3500.0,           # tope de calibración del umbral (herramientas/reanalisis.ISOTERMA_MAX_M)
    "conservadora_m": 3000.0,         # sin pronóstico vigente: alta, del lado seguro (más amarillos, nunca menos)
    "banda_sin_pronostico_m": (2000.0, 3500.0),   # rango de isotermas de temporal cuando no hay pronóstico
    "lluvia_min_mm": 10.0,            # día + anterior; con menos, el umbral regional no se usa
    "max_horas": 240,                 # tope de horas de pronóstico que acepta el gateway
}

# La lluvia sobre el umbral regional (Mardones, 2019) da amarillo aunque la lluvia horaria no llegue a su umbral
# (falencia B5): con el suelo cargado basta menos lluvia.
LLUVIA_REGIONAL_AMARILLO = True

# Umbrales del sitio (falencias B4 y U4): si existe datos/sitio/umbrales.json (herramientas/umbrales_sitio.py y
# herramientas/banco/geofono_ruido.py), reemplaza los valores de referencia de ALERTA y VIBRACION. Así los umbrales
# salen de la sección real del cauce y del ruido de fondo medido, no de un supuesto.
SITIO_DIR = DATOS / "sitio"
UMBRALES_SITIO = SITIO_DIR / "umbrales.json"


def _aplicar_umbrales_sitio():
    import json as _json
    try:
        u = _json.loads(UMBRALES_SITIO.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    for estado in ("amarillo", "rojo"):
        for k, v in (u.get("alerta", {}).get(estado) or {}).items():
            if k in ALERTA[estado] and isinstance(v, (int, float)):
                ALERTA[estado][k] = float(v)
        for k, v in (u.get("vibracion", {}).get(estado) or {}).items():
            if k in VIBRACION[estado] and isinstance(v, (int, float)):
                VIBRACION[estado][k] = float(v)
    return u.get("fuente")


# SITIO activo (comun/sitio.py, docs/MANUAL_SITIOS.md): lo que cambia de un ambiente a otro (tipo de fenómeno, umbral
# regional de lluvia, isoterma, celeridad y umbrales de referencia) está en sitios/<id>.json, no en el código. Se aplica
# ANTES de lo medido en terreno (datos/sitio/umbrales.json y onda.json), que manda sobre él.
SITIO_ID = os.environ.get("VIQU_SITIO", "santa-gracia")
UMBRAL_REGIONAL_ACTIVO = True           # False si el sitio no tiene umbral regional: la regla de lluvia acumulada se apaga


def _aplicar_sitio(sitio_id: str) -> dict:
    from comun import sitio as _S
    try:
        s = _S.cargar(sitio_id)
    except FileNotFoundError:
        raise SystemExit(f"VIQU_SITIO={sitio_id}: no existe sitios/{sitio_id}.json (ver docs/MANUAL_SITIOS.md)")
    return aplicar_sitio(s)


def aplicar_sitio(s: dict) -> dict:
    """Aplica un sitio YA VALIDADO (comun/sitio.validar): al arrancar o al vuelo (sombra de IoTDA). Lo medido en
    terreno (umbrales.json, onda.json) sigue mandando."""
    global UMBRAL_REGIONAL_ACTIVO, VELOCIDAD_FLUJO_MS, SITIO, SITIO_EVIDENCIAS
    from comun import sitio as _S
    u = s.get("umbral_regional")
    UMBRAL_REGIONAL_ACTIVO = u is not None
    if u is not None:
        UMBRAL_REGIONAL.update(_S.UMBRALES_REGIONALES[u])
    for k, v in (s.get("isoterma") or {}).items():
        ISOTERMA_OPERACION[k] = tuple(v) if isinstance(v, list) else float(v)
    if s.get("celeridad_m_s") is not None and not ONDA["etiqueta"].startswith("medido"):
        VELOCIDAD_FLUJO_MS = float(s["celeridad_m_s"])
        ONDA.update(celeridad_m_s=VELOCIDAD_FLUJO_MS,
                    metodo=f"distancia por el cauce ÷ celeridad supuesta del sitio, {VELOCIDAD_FLUJO_MS:g} m/s (a calibrar)",
                    etiqueta=f"estimado · {VELOCIDAD_FLUJO_MS:g} m/s")
    for estado, vals in ((s.get("alerta") or {}) if not globals().get("PERFIL", "").startswith("maqueta") else {}).items():
        ALERTA[estado].update({k: float(v) for k, v in vals.items()})
    SITIO, SITIO_EVIDENCIAS = s, _S.TIPOS_FENOMENO[s["tipo_fenomeno"]]["evidencias"]
    if "FUENTE_UMBRALES" in globals():              # al vuelo: lo medido vuelve a mandar sobre el archivo
        _aplicar_umbrales_sitio()
    return s


SITIO: dict = {}
SITIO_EVIDENCIAS: tuple = ()
_aplicar_sitio(SITIO_ID)

FUENTE_UMBRALES = _aplicar_umbrales_sitio() or "valores de referencia (config.ALERTA, a calibrar en terreno)"

# Huawei (docs/HUAWEI.md). Todo es opcional: sin estas variables, ViQu funciona igual que antes.
#   modelo_borde: perceptrón multicapa por horizonte que corre en el gateway (Orange Pi AIpro / Atlas 200I DK A2 con
#     Ascend, vía MindSpore Lite; sin Ascend, en CPU con numpy). Lo entrena central/modelo_borde.py.
#   iotda: copia de los estados de la capa crítica a Huawei Cloud IoTDA por MQTT (no reemplaza el enlace mTLS).
HUAWEI = {
    "modelo_borde_dir": MODELOS / "borde",
    "backend_borde": os.environ.get("VIQU_BACKEND_BORDE", "auto"),      # auto | ascend | cpu-mslite | numpy
    "capas_ocultas": (32, 16),
    "iotda": {"servidor": os.environ.get("VIQU_IOTDA_HOST", ""), "puerto": 8883,
              "device_id": os.environ.get("VIQU_IOTDA_DEVICE", ""), "servicio": "ViQuEstado"},
}

# Ventana de la «subida» del semáforo (cm en 15 min). El perfil maqueta la acorta.
VENTANA_SUBIDA_S = 900

# Perfil «maqueta» (docs/PROTOTIPO_Y_MAQUETA.md): la misma lógica en la escala de la demostración física (canal de
# ~1,5 m, niveles de 0–20 cm y escenarios de 30 s). VIQU_PERFIL=maqueta en el gateway (Orange Pi) y en la central.
# Los intervalos del nodo también deben acortarse en el firmware (ConfigNodo.h) para que coincidan.
PERFIL = os.environ.get("VIQU_PERFIL", "quebrada")
# Cada maqueta es un perfil propio del modelo de borde (comun/perfiles.py): su id empieza con «maqueta»
# (maqueta, maqueta-sede, …). El modelo no cambia: el perfil lo adapta y su calibración se reentrena aparte.
if PERFIL.startswith("maqueta"):
    INTERVALO_NORMAL_S, INTERVALO_RAPIDO_S = 10, 5
    VENTANA_SUBIDA_S = 30
    SILENCIO.update(ciclos=3, min_s=20, ventana_riesgo_s=600)
    TRIP_ACTIVO_S = 120
    ALERTA["amarillo"].update(nivel_cm=6, subida_15min_cm=3, lluvia_1h_mm=1.0)
    ALERTA["rojo"].update(nivel_cm=12, subida_15min_cm=6, lluvia_1h_mm=3.0)
    KALMAN.update(tolerancia_cm=3.0, r_medicion=0.25)
    LORA["sf"] = 7                      # igual que el firmware sensor_maqueta
    KALMAN_FILTRO = {k: v for k, v in KALMAN.items() if k != "p_alerta"}
    FUENTE_UMBRALES = "perfil maqueta (escala de la demostración física)"
    for _n in NODOS.values():                 # radar a 45 cm del fondo de la poza de medición (alcantarilla)
        if _n.get("rol") == "sensor":
            _n["altura_sensor_cm"] = 45
