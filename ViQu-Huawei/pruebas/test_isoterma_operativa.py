"""Isoterma del umbral regional en operación (pieza U12): pronóstico que baja la central, conservadora sin él."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import config as C
from comun.isoterma import IsotermaOperativa, prob_regional_operativa
from comun.reglas import evaluar
from gateway.reenvio import Enlace, Reenviador

T0 = 1_789_732_800.0
U = C.ISOTERMA_OPERACION


def serie(cotas, desde=T0 - 6 * 3600):
    return {"serie": [[desde + h * 3600, z] for h, z in enumerate(cotas)], "fuente": "prueba"}


def test_sin_pronostico_usa_la_conservadora_y_su_banda():
    v = IsotermaOperativa().valor(T0)
    assert v["origen"] == "conservadora" and v["cota_m"] == U["conservadora_m"]
    assert v["rango_m"] == tuple(U["banda_sin_pronostico_m"])
    assert v["cota_m"] > C.UMBRAL_REGIONAL["isoterma_ref_m"]          # del lado seguro, no el promedio


def test_pronostico_vigente_usa_la_mayor_del_dia_y_lo_vencido_vuelve_a_la_conservadora():
    iso = IsotermaOperativa()
    assert iso.actualizar(serie([2000, 2200, 2600, 2400] + [2100] * 20))
    v = iso.valor(T0)
    assert v["origen"] == "pronostico" and v["cota_m"] == 2600 and v["rango_m"] == (2000, 2600)
    assert iso.valor(T0 + 48 * 3600)["origen"] == "conservadora"     # el pronóstico ya no cubre la hora


def test_pronostico_se_recorta_y_lo_malformado_no_borra_el_anterior():
    iso = IsotermaOperativa()
    assert iso.actualizar(serie([5200] * 24))
    assert iso.valor(T0)["cota_m"] == U["max_valida_m"]               # fuera de calibración: se recorta
    assert not iso.actualizar({"serie": [["x", None], [1, float("nan")]]})
    assert not iso.actualizar({"serie": "nada"}) and not iso.actualizar(None)
    assert iso.valor(T0)["origen"] == "pronostico"


def test_fija_manda_sobre_el_pronostico():
    iso = IsotermaOperativa(2500, "referencia")
    iso.actualizar(serie([3400] * 24))
    assert iso.valor(T0)["cota_m"] == 2500 and iso.valor(T0)["origen"] == "fija"
    iso.fijar(None)
    assert iso.valor(T0)["cota_m"] == 3400


def test_probabilidad_con_rango_y_minimo_de_lluvia():
    con = IsotermaOperativa().valor(T0)
    assert prob_regional_operativa(4, 3, con) == (None, None)        # < 10 mm: fuera de la calibración
    p, (lo, hi) = prob_regional_operativa(30, 0, con)
    assert lo <= p <= hi and p == pytest.approx(0.516, abs=0.01)     # 30 mm con 3.000 m (con 2.500 m: 0,08)
    ref = IsotermaOperativa(2500).valor(T0)
    assert prob_regional_operativa(30, 0, ref)[0] == pytest.approx(0.081, abs=0.01)


def test_motivo_dice_con_que_isoterma():
    _, motivos = evaluar(5, 0, 1.0, prob_flujo=0.6, nota_regional="isoterma 3000 m (conservadora)")
    assert "isoterma 3000 m" in motivos[0]


def test_la_central_baja_la_isoterma_y_el_reenviador_la_entrega(tmp_path):
    from gateway.reenvio import Cola

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            cuerpo = json.dumps({"aceptados": 1, "isoterma": serie([2800] * 24)}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        cola = Cola(tmp_path)
        cola.agregar([{"node_id": 1, "seq": 1, "timestamp": T0, "rx_epoch": T0, "payload_hex": "00"}])
        iso = IsotermaOperativa()
        r = Reenviador(cola, Enlace(f"http://127.0.0.1:{srv.server_port}"), al_isoterma=iso.actualizar)
        r.ciclo()
        r.entregar_bajada()
        assert iso.valor(T0)["origen"] == "pronostico" and iso.valor(T0)["cota_m"] == 2800
    finally:
        srv.shutdown()


def test_capa_critica_informa_la_isoterma():
    from gateway.capa_critica import CapaCritica
    nid = next(n for n, d in C.NODOS.items() if d.get("rol") == "sensor")
    capa = CapaCritica(registrar=lambda r: None)
    alto = C.NODOS[nid]["altura_sensor_cm"]
    res = None
    for k in range(6):
        res = capa.procesar({"node_id": nid, "seq": k, "timestamp": T0 + 300 * k, "distancia_cm": alto - 5,
                             "lluvia_mm": 6.0, "vib_nivel": 0, "flags_txt": ""})
    assert res["isoterma_origen"] == "conservadora" and res["isoterma_m"] == U["conservadora_m"]
    assert res["prob_flujo_regional"] is not None and len(res["prob_flujo_rango"]) == 2
