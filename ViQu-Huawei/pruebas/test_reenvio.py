"""Reenvío diferido gateway → central (gateway/reenvio.py): cola persistente, reintentos, mTLS 1.3 y fijación."""
import datetime as dt
import json
import ssl
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from gateway.reenvio import Cola, Enlace, HuellaNoCoincide, Reenviador, huella


def regs(a, b):
    return [{"node_id": 1, "seq": s, "timestamp": 1789732800 + s, "rx_epoch": 1789732802 + s, "payload_hex": "00"} for s in range(a, b)]


def test_cola_persiste_y_avanza_con_el_cursor(tmp_path):
    c = Cola(tmp_path)
    c.agregar(regs(0, 5))
    lote, fin = c.pendientes(3)
    assert [r["seq"] for r in lote] == [0, 1, 2]
    c.confirmar(fin)
    otra = Cola(tmp_path)                                   # el gateway se reinició
    lote, fin = otra.pendientes(10)
    assert [r["seq"] for r in lote] == [3, 4]
    otra.confirmar(fin)
    assert otra.tamano() == 0 and not (tmp_path / "cola.ndjson").exists()   # se compactó al vaciarse


def test_linea_a_medio_escribir_queda_para_despues(tmp_path):
    c = Cola(tmp_path)
    c.agregar(regs(0, 2))
    with open(tmp_path / "cola.ndjson", "a", encoding="utf-8") as f:
        f.write('{"node_id": 1, "se')                       # corte de energía a mitad de una escritura
    lote, _ = c.pendientes(10)
    assert len(lote) == 2


class Central(BaseHTTPRequestHandler):
    recibidos: list = []
    caida = False

    def do_POST(self):
        if Central.caida:
            self.send_response(503); self.end_headers(); return
        cuerpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Central.recibidos += cuerpo["registros"]
        datos = json.dumps({"aceptados": len(cuerpo["registros"])}).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(datos))); self.end_headers(); self.wfile.write(datos)

    def log_message(self, *a):
        pass


def _servidor(ctx=None):
    s = HTTPServer(("127.0.0.1", 0), Central)
    if ctx is not None:
        s.socket = ctx.wrap_socket(s.socket, server_side=True)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def test_reintenta_con_la_central_caida_y_entrega_al_volver(tmp_path):
    Central.recibidos, Central.caida = [], True
    s = _servidor()
    c = Cola(tmp_path)
    c.agregar(regs(0, 7))
    r = Reenviador(c, Enlace(f"http://127.0.0.1:{s.server_port}"), lote=3)
    with pytest.raises(ConnectionError):
        r.ciclo()
    assert c.tamano() == 7                                  # nada se perdió
    Central.caida = False
    while not r.ciclo():
        pass
    assert [x["seq"] for x in Central.recibidos] == list(range(7)) and c.tamano() == 0
    s.shutdown()


def _cert(nombre, firmante=None, clave_firmante=None, es_ca=False):
    clave = ec.generate_private_key(ec.SECP256R1())
    sujeto = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, nombre)])
    ahora = dt.datetime.now(dt.timezone.utc)
    b = (x509.CertificateBuilder().subject_name(sujeto).issuer_name(firmante.subject if firmante else sujeto)
         .public_key(clave.public_key()).serial_number(x509.random_serial_number())
         .not_valid_before(ahora - dt.timedelta(minutes=5)).not_valid_after(ahora + dt.timedelta(days=1))
         .add_extension(x509.BasicConstraints(ca=es_ca, path_length=None), critical=True))
    # identificadores de clave: los exige la verificación estricta de X.509 (Python 3.13+, como cualquier CA real)
    b = b.add_extension(x509.SubjectKeyIdentifier.from_public_key(clave.public_key()), critical=False)
    pub_firmante = (clave_firmante or clave).public_key()
    b = b.add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(pub_firmante), critical=False)
    if es_ca:
        b = b.add_extension(x509.KeyUsage(digital_signature=True, key_cert_sign=True, crl_sign=True, content_commitment=False,
                                          key_encipherment=False, data_encipherment=False, key_agreement=False,
                                          encipher_only=False, decipher_only=False), critical=True)
    else:
        b = b.add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), critical=False)
    cert = b.sign(clave_firmante or clave, hashes.SHA256())
    return cert, clave


def _escribir(tmp_path, nombre, cert, clave):
    (tmp_path / f"{nombre}.crt").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    (tmp_path / f"{nombre}.key").write_bytes(clave.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                                  serialization.NoEncryption()))
    return str(tmp_path / f"{nombre}.crt"), str(tmp_path / f"{nombre}.key")


def test_mtls_13_con_huella_fijada(tmp_path):
    ca, ca_k = _cert("CA del proyecto", es_ca=True)
    srv, srv_k = _cert("localhost", ca, ca_k)
    gw, gw_k = _cert("GW01", ca, ca_k)
    ca_f, _ = _escribir(tmp_path, "ca", ca, ca_k)
    srv_f, srv_kf = _escribir(tmp_path, "central", srv, srv_k)
    gw_f, gw_kf = _escribir(tmp_path, "gw", gw, gw_k)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.load_cert_chain(srv_f, srv_kf)
    ctx.load_verify_locations(ca_f)
    ctx.verify_mode = ssl.CERT_REQUIRED                     # la central exige el certificado del gateway
    Central.recibidos, Central.caida = [], False
    s = _servidor(ctx)
    url = f"https://localhost:{s.server_port}"
    buena = huella(srv.public_bytes(serialization.Encoding.DER))
    assert Enlace(url, ca_f, gw_f, gw_kf, buena).enviar("GW01", regs(0, 2)) == 2
    with pytest.raises(HuellaNoCoincide):                   # certificado válido para la CA, pero no el fijado
        Enlace(url, ca_f, gw_f, gw_kf, "00" * 32).enviar("GW01", regs(2, 3))
    with pytest.raises((ssl.SSLError, ConnectionError, OSError)):   # sin certificado de cliente no entra
        Enlace(url, ca_f, None, None, buena).enviar("GW01", regs(3, 4))
    assert len(Central.recibidos) == 2
    s.shutdown()
