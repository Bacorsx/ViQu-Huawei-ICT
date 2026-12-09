"""Costos y gasto del sistema por fase de implementación, a 1, 5 y 10 años (capa «Costos y gasto» de la app).

Fuente única de la lista de materiales (docs/HARDWARE.md §7 la reproduce). Se usan los sensores que recomienda el
diagnóstico del especialista aunque el conjunto supere el tope de $500.000 (decisión del equipo, 2026-11-06).

Modelo (todo en CLP con IVA, precios de referencia A COTIZAR; lo importado = USD × TIPO_CAMBIO × IMPORTACION):
  inversión inicial  equipos (lista de materiales) + obra física e instalación de cada equipo
  recambios          cada pieza se repone al cumplir su vida útil (al inicio del año vida + 1, 2 × vida + 1, …); el
                     cable de ruptura, además, cada vez que un aluvión lo corta (eventos por quebrada al año)
  operación anual    visitas de mantención (por quebrada), conectividad 4G de los gateways, servidor y respaldo de la
                     central, energía de los gateways, personal de operación y una reserva para robos y daños
                     (porcentaje del valor de los equipos instalados)
Cada fase trae sus supuestos (FASES); la app permite cambiarlos. No incluye valor residual ni inflación.
"""
from __future__ import annotations

import math
from copy import deepcopy

import pandas as pd

TIPO_CAMBIO = 990           # CLP por USD: dólar observado del Banco Central, 26-10-2026
IMPORTACION = 1.35          # envío internacional e IVA sobre el precio de lista en USD (supuesto)
TOPE_CONJUNTO = 500_000     # 2 nodos sensores + 1 repetidor (tope del equipo)
TOPE_GATEWAY = 400_000
HORIZONTES = (1, 5, 10)


def importado(usd: float) -> int:
    return round(usd * TIPO_CAMBIO * IMPORTACION)


# Cotizaciones (precio de lista, sin envío) consultadas el 2026-11-06. Lo demás es precio de referencia a cotizar.
FECHA_COTIZACION = "2026-11-06"
COTIZADO = {
    "tbeam": (59.97, "Rokland (EE. UU.)", "https://store.rokland.com/products/lilygo-t-beam-supreme-esp32-s3-lora-development-board-sx1262-915mhz-gps-l76k-or-u-blox"),
    "ld2413": (18.66, "OpenELAB (Hi-Link)", "https://openelab.com/products/hilink-hlk-ld2413-level-radar"),
    "jsn": (10.65, "RobotShop", "https://www.robotshop.com/es/products/waterproof-ultrasonic-ranging-module-jsn-sr04t-20"),
    "sm24": (69.95, "SparkFun (SEN-11744)", "https://www.sparkfun.com/geophone-sm-24-with-insulating-disc.html"),
    "sen0193": (8.14, "ichome (DFRobot SEN0193)", "https://ichome.com/product-detail/dfrobot/sen0193"),
    "pluviometro": (19.50, "LaskaKit (Misol WH-SP-RG, € 16,93 sin IVA)", "https://www.laskakit.cz/ms-wh-sp-rg-srazkomer/"),
    "rpi5": (77.50, "Raspberry Pi, precio oficial desde 2026-10-01", "https://www.phoronix.com/news/Raspberry-Pi-5-2GB-Price-77.50"),
}


def cot(clave: str) -> tuple[int, str]:
    usd, tienda, url = COTIZADO[clave]
    return importado(usd), f"cotizado: USD {usd:.2f} en {tienda}, {FECHA_COTIZACION} · {url}"


REF = "referencia (a cotizar)"
# (función, componente, CLP, vida útil en años, fuente del precio). Vidas útiles: supuestos de referencia a la intemperie.
SENSOR = [
    ("Placa", "LilyGO T-Beam Supreme 915 MHz (ESP32-S3 + SX1262 + AXP2101 + GPS)", cot("tbeam")[0], 6, cot("tbeam")[1]),
    ("Antena", "Antena 915 MHz 3 dBi con pigtail SMA", 6_000, 8, REF),
    ("Nivel", "Radar HLK-LD2413 24 GHz", cot("ld2413")[0], 6, cot("ld2413")[1]),
    ("Nivel (respaldo)", "Ultrasónico impermeable JSN-SR04T", cot("jsn")[0], 3, cot("jsn")[1]),
    ("Temperatura", "DS18B20 sumergible con cable de 1 m", 3_500, 5, REF),
    ("Lluvia", "Pluviómetro de balancín (reed), Misol WH-SP-RG o equivalente", cot("pluviometro")[0], 5, cot("pluviometro")[1]),
    ("Detritos", "Cable de ruptura (alambre y conector)", 3_000, 99, REF),
    ("Vibración", "Geófono SM-24 10 Hz", cot("sm24")[0], 10, cot("sm24")[1]),
    ("Conversor", "ADS1115 16 bits (geófono y humedad)", 4_000, 8, REF),
    ("Humedad", "SEN0193 capacitivo, bordes sellados con epoxi", cot("sen0193")[0], 2, cot("sen0193")[1]),
    ("Energía en reposo", "powerTimer: PCB (Gerber de jfm92) + RV-3028-C7 + AO3401A, ~USD 12 c/u", importado(12), 8, REF),
    ("Batería", "LiFePO4 32650 3,2 V 6 Ah y portapila", 12_000, 5, REF),
    ("Carga solar", "Controlador MPPT CN3791 con protección térmica", 4_500, 6, REF),
    ("Panel", "Panel solar 6 W", 13_000, 10, REF),
    ("Caja", "Policarbonato IP67, prensaestopas y ventana plástica para el radar", 15_000, 10, REF),
    ("Montaje", "Mástil liviano, brazo al cauce, abrazaderas", 12_000, 10, REF),
    ("Varios", "Cables, conectores y tornillería", 6_000, 5, REF),
]
REPETIDOR = [
    ("Placa", "LilyGO T-Beam Supreme 915 MHz", cot("tbeam")[0], 6, cot("tbeam")[1]),
    ("Antena", "Omnidireccional 915 MHz 6 dBi (fibra de vidrio)", 14_000, 8, REF),
    ("Batería", "LiFePO4 2 × 32650 (12 Ah) y portapila", 24_000, 5, REF),
    ("Carga solar", "Controlador MPPT CN3791", 4_500, 6, REF),
    ("Panel", "Panel solar 10 W", 18_000, 10, REF),
    ("Caja", "Policarbonato IP67", 10_000, 10, REF),
    ("Montaje", "Mástil y abrazaderas", 8_000, 10, REF),
    ("Varios", "Cables y conectores", 4_000, 5, REF),
]
GATEWAY_PILOTO = [
    ("RNode", "LilyGO T-Beam Supreme con firmware RNode", cot("tbeam")[0], 6, cot("tbeam")[1]),
    ("Antena", "915 MHz 5,8 dBi con cable de 3 m, en el techo de INACAP", 15_000, 8, REF),
    ("Cable", "USB-C de 2 m", 3_000, 5, REF),
    ("Equipo", "Notebook de INACAP (existente): gateway y central del piloto", 0, 5, "existente"),
]
GATEWAY_TERRENO = [
    ("Equipo", "Raspberry Pi 5 de 2 GB (≈ 5–12 W)", cot("rpi5")[0], 5, cot("rpi5")[1]),
    ("Fuente", "Fuente oficial 27 W y disipador", 18_000, 5, REF),
    ("Disco", "SSD USB 128 GB (una microSD no aguanta escritura continua)", 28_000, 5, REF),
    ("RNode", "LilyGO T-Beam Supreme con firmware RNode", cot("tbeam")[0], 6, cot("tbeam")[1]),
    ("Antena", "915 MHz 5,8 dBi con cable de 3 m", 15_000, 8, REF),
    ("Enlace alternativo", "Módem 4G USB (Huawei E3372 o equivalente)", 35_000, 4, REF),
    ("Respaldo", "LiFePO4 12,8 V 20 Ah, cargador y conversor 12→5 V", 110_000, 8, REF),
    ("Caja", "Gabinete IP65, cables y conectores", 25_000, 10, REF),
]
EQUIPOS = {"sensor": ("Nodo sensor", SENSOR), "repetidor": ("Repetidor", REPETIDOR),
           "gateway_piloto": ("Gateway del piloto", GATEWAY_PILOTO), "gateway_terreno": ("Gateway de terreno", GATEWAY_TERRENO)}


def costo(equipo: str) -> int:
    return sum(x[2] for x in EQUIPOS[equipo][1])


def materiales(equipo: str) -> pd.DataFrame:
    return pd.DataFrame(EQUIPOS[equipo][1], columns=["funcion", "componente", "clp", "vida_anios", "fuente"])


def topes() -> list[dict]:
    conjunto = 2 * costo("sensor") + costo("repetidor")
    return [{"equipo": "Conjunto (2 sensores + 1 repetidor)", "costo": conjunto, "tope": TOPE_CONJUNTO},
            {"equipo": "Gateway del piloto", "costo": costo("gateway_piloto"), "tope": TOPE_GATEWAY},
            {"equipo": "Gateway de terreno", "costo": costo("gateway_terreno"), "tope": TOPE_GATEWAY}]


# Supuestos por fase (editables en la app). Cantidades: quebradas vigiladas (cada una con 2 sensores y 1 repetidor) y
# gateways. Montos en CLP; los mensuales se multiplican por 12.
FASES = {
    1: {"nombre": "Piloto", "alcance": "Una quebrada; el notebook de INACAP es gateway y central",
        "quebradas": 1, "gateways": 1, "tipo_gateway": "gateway_piloto",
        "instalacion_sensor": 0, "instalacion_repetidor": 0, "instalacion_gateway": 0,
        "visitas_quebrada_anio": 4, "costo_visita": 60_000, "conectividad_mes_gateway": 0, "servidor_mes": 0,
        "energia_anio_gateway": 0, "personal_mes": 0, "reserva_danos_pct": 5.0, "aluviones_quebrada_anio": 0.3,
        "nota": "Montaje temporal y operación a cargo del equipo de la tesis; usa la red y el equipo de la sede."},
    2: {"nombre": "Comuna", "alcance": "Las quebradas secundarias de una comuna (por defecto, Vicuña)",
        "quebradas": 6, "gateways": 2, "tipo_gateway": "gateway_terreno",
        "instalacion_sensor": 280_000, "instalacion_repetidor": 180_000, "instalacion_gateway": 200_000,
        "visitas_quebrada_anio": 2, "costo_visita": 90_000, "conectividad_mes_gateway": 12_000, "servidor_mes": 35_000,
        "energia_anio_gateway": 20_000, "personal_mes": 250_000, "reserva_danos_pct": 5.0, "aluviones_quebrada_anio": 0.3,
        "nota": "Obra física permanente (poste en la ladera con dado de hormigón, tierra y protecciones) e "
                "instalación pagada; un técnico a un cuarto de jornada."},
    3: {"nombre": "Comuna y aledañas", "alcance": "La comuna de la fase 2 y las que comparten límite con ella",
        "quebradas": 18, "gateways": 5, "tipo_gateway": "gateway_terreno",
        "instalacion_sensor": 280_000, "instalacion_repetidor": 180_000, "instalacion_gateway": 200_000,
        "visitas_quebrada_anio": 2, "costo_visita": 110_000, "conectividad_mes_gateway": 12_000, "servidor_mes": 60_000,
        "energia_anio_gateway": 20_000, "personal_mes": 600_000, "reserva_danos_pct": 5.0, "aluviones_quebrada_anio": 0.3,
        "nota": "Visitas más largas (más distancia) y un técnico a media jornada."},
    4: {"nombre": "Región", "alcance": "Quebradas secundarias de las 15 comunas de la Región de Coquimbo",
        "quebradas": 45, "gateways": 12, "tipo_gateway": "gateway_terreno",
        "instalacion_sensor": 280_000, "instalacion_repetidor": 180_000, "instalacion_gateway": 200_000,
        "visitas_quebrada_anio": 2, "costo_visita": 130_000, "conectividad_mes_gateway": 12_000, "servidor_mes": 120_000,
        "energia_anio_gateway": 20_000, "personal_mes": 1_500_000, "reserva_danos_pct": 5.0, "aluviones_quebrada_anio": 0.3,
        "nota": "Dos técnicos de jornada completa y servidor con respaldo en otro sitio."},
}
CATEGORIAS = {"equipos": "Equipos", "instalacion": "Obra física e instalación", "recambios": "Recambios por vida útil",
              "mantencion": "Visitas de mantención", "conectividad": "Conectividad 4G", "servidor": "Servidor y respaldo",
              "energia": "Energía de los gateways", "personal": "Personal de operación", "reserva": "Reserva por robos y daños"}


def supuestos(fase: int) -> dict:
    return deepcopy(FASES[fase])


def cantidades(s: dict) -> dict:
    return {"sensor": 2 * s["quebradas"], "repetidor": s["quebradas"], s["tipo_gateway"]: s["gateways"]}


def _recambio(equipo: str, anio: int) -> int:
    """Piezas de un equipo que se reponen al inicio de `anio` (1 = primer año, sin recambios)."""
    return sum(precio for _, _, precio, vida, _ in EQUIPOS[equipo][1] if anio > 1 and vida < 99 and (anio - 1) % vida == 0)


def proyectar(s: dict, anios: int = 10) -> pd.DataFrame:
    """Gasto año a año (CLP) por categoría, con el acumulado."""
    n = cantidades(s)
    valor_equipos = sum(costo(e) * k for e, k in n.items())
    instalacion = (n["sensor"] * s["instalacion_sensor"] + n["repetidor"] * s["instalacion_repetidor"]
                   + s["gateways"] * s["instalacion_gateway"])
    cable = next(p for f, _, p, *_ in SENSOR if f == "Detritos")
    filas = []
    for a in range(1, anios + 1):
        recambios = sum(_recambio(e, a) * k for e, k in n.items())
        recambios += round(s["aluviones_quebrada_anio"] * s["quebradas"] * (cable + s["costo_visita"] * 0.5))
        filas.append({
            "anio": a,
            "equipos": valor_equipos if a == 1 else 0,
            "instalacion": instalacion if a == 1 else 0,
            "recambios": recambios,
            "mantencion": s["quebradas"] * s["visitas_quebrada_anio"] * s["costo_visita"],
            "conectividad": 12 * s["gateways"] * s["conectividad_mes_gateway"],
            "servidor": 12 * s["servidor_mes"],
            "energia": s["gateways"] * s["energia_anio_gateway"],
            "personal": 12 * s["personal_mes"],
            "reserva": round(valor_equipos * s["reserva_danos_pct"] / 100),
        })
    df = pd.DataFrame(filas)
    df["total"] = df[list(CATEGORIAS)].sum(axis=1)
    df["acumulado"] = df["total"].cumsum()
    return df


def resumen(s: dict, anios: int = 10) -> dict:
    """Métricas para la app: inversión inicial, operación anual y costo total a 1, 5 y 10 años."""
    df = proyectar(s, anios)
    inversion = int(df.loc[0, ["equipos", "instalacion"]].sum())
    operacion = df[["mantencion", "conectividad", "servidor", "energia", "personal", "reserva"]].sum(axis=1)
    out = {"inversion": inversion, "operacion_anual": int(operacion.iloc[0]),
           "sensores": 2 * s["quebradas"], "quebradas": s["quebradas"], "gateways": s["gateways"]}
    for h in HORIZONTES:
        if h <= anios:
            total = int(df.loc[h - 1, "acumulado"])
            out[f"total_{h}"] = total
            out[f"quebrada_anio_{h}"] = math.ceil(total / h / max(s["quebradas"], 1))
            out[f"recambios_{h}"] = int(df.loc[: h - 1, "recambios"].sum())
    return out


def comparar(supuestos_por_fase: dict[int, dict] | None = None) -> pd.DataFrame:
    """Costo total a 1, 5 y 10 años de cada fase (con los supuestos dados o los de FASES)."""
    filas = []
    for f in FASES:
        s = (supuestos_por_fase or {}).get(f) or supuestos(f)
        r = resumen(s)
        filas.append({"fase": f, "nombre": s["nombre"], "quebradas": s["quebradas"], "sensores": r["sensores"],
                      "gateways": s["gateways"], "inversion": r["inversion"], "operacion_anual": r["operacion_anual"],
                      **{f"total_{h}": r[f"total_{h}"] for h in HORIZONTES},
                      "quebrada_anio_10": r["quebrada_anio_10"]})
    return pd.DataFrame(filas)
