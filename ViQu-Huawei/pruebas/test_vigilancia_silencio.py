"""Pérdida de señal (gateway/capa_critica.vigilar, rama ViQu-Huawei, falencia B1 del análisis de madurez)."""
import config as C
from gateway.capa_critica import CapaCritica, mensaje_operador

ALT = {n: C.NODOS[n]["altura_sensor_cm"] for n in (1, 3)}


def reg(nid, seq, t, nivel, lluvia=0.0, vib=0, flags=""):
    return {"node_id": nid, "seq": seq, "timestamp": t, "distancia_cm": int(ALT[nid] - nivel), "lluvia_mm": lluvia,
            "flags_txt": flags, "vib_nivel": vib}


def capa(lluvia=0.0):
    alertas = []
    cc = CapaCritica(registrar=alertas.append)
    for i in range(12):
        cc.procesar(reg(1, i, i * 300, 5, lluvia)); cc.procesar(reg(3, i, i * 300, 5, lluvia))
    return cc, alertas


def test_silencio_sin_riesgo_es_solo_mantencion():
    cc, alertas = capa()
    t = 11 * 300
    assert cc.vigilar(t + 2 * 300) == []                              # dentro de 3 ciclos: nada
    avisos = cc.vigilar(t + 20 * 60)
    assert {a["node_id"] for a in avisos} == {1, 3}
    assert all(a["estado"] == "VERDE" and a["aviso"] == "mantencion" for a in avisos)
    assert "verificar el equipo" in avisos[0]["motivos"][0]
    assert cc.vigilar(t + 40 * 60) == []                              # el mismo silencio se informa una vez
    assert "verificar el equipo" in mensaje_operador(avisos[0], "Q")


def test_silencio_con_lluvia_da_rojo_sin_confirmar():
    cc, alertas = capa(lluvia=1.0)                                    # 12 mm en la última hora en ambos sensores
    avisos = cc.vigilar(11 * 300 + 20 * 60)
    a = next(x for x in avisos if x["node_id"] == 3)
    assert a["estado"] == "ROJO" and a["confirmado"] is False and a["sin_senal"]
    assert "pérdida de señal" in a["motivos"][0] and "llovía" in a["motivos"][0]
    assert mensaje_operador(a, "Q").startswith("[ROJO sin confirmar · SIN SEÑAL]")


def test_silencio_tras_amarillo_del_vecino_confirma():
    cc, _ = capa()
    for k in range(4):                                               # la cabecera sube a amarillo por nivel
        cc.procesar(reg(1, 12 + k, 12 * 300 + 60 * k, 50))
    # la salida calla mientras la cabecera estaba en amarillo: aluvión que se llevó el sensor de salida
    avisos = cc.vigilar(12 * 300 + 4 * 60 + 16 * 60)
    a = next(x for x in avisos if x["node_id"] == 3)
    assert a["estado"] == "ROJO" and a["confirmado"] is True
    assert "N01" in a["motivos"][0]


def test_pronostico_rojo_confirma_el_silencio():
    cc, _ = capa()
    cc.pronostico[3] = {"t": 11 * 300, "rojo": True, "horizonte_min": 30}
    a = next(x for x in cc.vigilar(11 * 300 + 20 * 60) if x["node_id"] == 3)
    assert a["estado"] == "ROJO" and a["confirmado"] and "modelo pronosticaba rojo a 30 min" in a["motivos"][0]


def test_repetidor_callado_deja_sin_confirmar():
    cc, _ = capa()
    cc.pronostico[3] = {"t": 11 * 300, "rojo": True, "horizonte_min": 30}
    cc.t_repetidor[2] = 0                                            # el repetidor tampoco transmite hace rato
    a = next(x for x in cc.vigilar(11 * 300 + 20 * 60) if x["node_id"] == 3)
    assert a["estado"] == "ROJO" and a["confirmado"] is False
    assert any("repetidor también" in m for m in a["motivos"])


def test_senal_recuperada_se_informa():
    cc, _ = capa()
    cc.vigilar(11 * 300 + 20 * 60)
    r = cc.procesar(reg(3, 12, 11 * 300 + 25 * 60, 5))
    assert any(m.startswith("señal recuperada") for m in r["motivos"])
    assert cc.sensores[3].silencio is False


def test_modo_rapido_acorta_la_espera():
    cc, _ = capa()
    cc.procesar(reg(3, 12, 12 * 300, 5, flags="modo_rapido"))
    assert cc.vigilar(12 * 300 + 4 * 60) == []                      # menos de 5 min: puede ser una pérdida suelta
    assert cc.vigilar(12 * 300 + 6 * 60)                            # en seco habría que esperar 15 min
