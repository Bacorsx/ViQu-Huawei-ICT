"""Coherencia antes del rojo (gateway/capa_critica.py): un rojo sin evidencia física queda «sin confirmar»."""
import config as C
from gateway.capa_critica import CapaCritica, mensaje_operador

ALT = {n: C.NODOS[n]["altura_sensor_cm"] for n in (1, 3)}


def reg(nid, seq, t, nivel, lluvia=0.0, vib=0):
    return {"node_id": nid, "seq": seq, "timestamp": t, "distancia_cm": int(ALT[nid] - nivel), "lluvia_mm": lluvia,
            "flags_txt": "", "vib_nivel": vib}


def capa():
    alertas = []
    cc = CapaCritica(registrar=alertas.append)
    for i in range(12):
        cc.procesar(reg(1, i, i * 300, 5)); cc.procesar(reg(3, i, i * 300, 5))
    return cc, alertas


def subir(cc, nid, t0, lluvia=0.0, vib=0, desde=12):
    r = None
    for k in range(4):                                  # salto sostenido (el Kalman lo acepta a la tercera lectura)
        r = cc.procesar(reg(nid, desde + k, t0 + 60 * k, 120, lluvia=lluvia, vib=vib))
    return r


def test_rojo_sin_lluvia_ni_vecino_queda_sin_confirmar():
    cc, alertas = capa()
    r = subir(cc, 3, 12 * 300)
    assert r["estado"] == "ROJO" and r["confirmado"] is False
    assert alertas[-1]["cambio"].endswith("(sin confirmar)")
    m = mensaje_operador(r, "Quebrada A")
    assert m.startswith("[ROJO sin confirmar]") and "verificar el sensor" in m and "Plan Comunal" not in m


def test_lluvia_o_vibracion_confirman():
    cc, _ = capa()
    assert subir(cc, 3, 12 * 300, lluvia=2.0)["confirmado"]           # 4 × 2 mm en la hora ≥ umbral amarillo de lluvia
    cc, _ = capa()
    assert subir(cc, 3, 12 * 300, vib=1)["confirmado"]                # el geófono respalda el salto


def test_vecino_en_amarillo_confirma():
    cc, _ = capa()
    for k in range(4):                                                # la cabecera sube a amarillo antes
        cc.procesar(reg(1, 12 + k, 12 * 300 + 60 * k, 50))
    assert subir(cc, 3, 12 * 300 + 600)["confirmado"]


def test_la_evidencia_posterior_confirma_el_rojo_vigente():
    cc, alertas = capa()
    subir(cc, 3, 12 * 300)
    r = cc.procesar(reg(3, 16, 12 * 300 + 300, 120, lluvia=6.0))
    assert r["confirmado"] and alertas[-1]["cambio"] == "ROJO sin confirmar→ROJO confirmado"
