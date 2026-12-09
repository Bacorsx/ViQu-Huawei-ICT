"""Página de cumplimiento y código QR exigidos por SUBTEL (Res. Exenta 737 de 2025, ubicación flexibilizada por la
Res. Exenta 2.219; diagnóstico p. 12–13).

  python -m herramientas.generar_qr_subtel --url https://<dominio>/equipos/nodo-sensor --modelo "Nodo sensor VQ-S1"

Genera en docs/cumplimiento_subtel/salida/:
  * <modelo>.html  la página en español con las tres secciones obligatorias (fabricante e importador, características
                   técnicas, documentos: Test Report y Declaración de Conformidad), llenada con config.LORA;
  * <modelo>.png   el código QR hacia esa página, si está instalada la biblioteca `qrcode` (pip install qrcode[pil]):
                   corrección de errores H (30 %), módulos cuadrados en negro sobre blanco, sin marco decorativo.
Impreso, el QR debe medir al menos 1 × 1 cm (recomendado 2 × 2 cm) y va en el gabinete, el empaque o la
documentación del equipo. La página debe quedar publicada de forma permanente en la URL del QR.

Es una plantilla: los datos legales (razón social, RUT, domicilio en Chile, laboratorio y número del Test Report) los
completa el responsable antes de transferir, vender, donar o importar equipos. Para pruebas académicas de laboratorio
con módulos comprados en el comercio local no se exige (diagnóstico p. 12).
"""
from __future__ import annotations

import argparse
import html
import re
from pathlib import Path

import config as C

PLANTILLA = C.RAIZ / "docs" / "cumplimiento_subtel" / "pagina_qr.html"
SALIDA = C.RAIZ / "docs" / "cumplimiento_subtel" / "salida"
PENDIENTE = "[COMPLETAR]"


def datos_tecnicos(modelo: str, rol: str) -> dict:
    r = C.LORA
    return {
        "MODELO": modelo,
        "ROL": rol,
        "MODULACION": "LoRa (espectro ensanchado por chirp, CSS); Reticulum sobre LoRa punto a punto",
        "FRECUENCIA": f"{r['frecuencia_mhz']:.1f} MHz (banda 915–928 MHz)",
        "ANCHO_BANDA": f"{r['ancho_banda_khz']} kHz",
        "POTENCIA": f"{r['potencia_dbm']} dBm conducidos",
        "ANTENA": f"{r['ganancia_antena_dbi']} dBi, omnidireccional",
        "PIRE": f"{C.pire_dbm():.1f} dBm (límite {C.NORMA_RADIO['pire_max_dbm']:.0f} dBm)",
        "MODULO_RF": "Semtech SX1262 en LilyGO T-Beam (ESP32-S3)",
        "NORMA": "Res. Exenta N° 1.985/2017 de SUBTEL (literal j.3) y Res. Exenta N° 737/2025",
    }


def generar(url: str, modelo: str, rol: str) -> dict:
    fallas = C.verificar_potencia()
    if fallas:
        raise SystemExit("La configuración de radio no cumple la norma: " + "; ".join(fallas))
    valores = {**datos_tecnicos(modelo, rol), "URL": url}
    txt = PLANTILLA.read_text(encoding="utf-8")
    txt = re.sub(r"\{\{(\w+)\}\}", lambda m: html.escape(valores.get(m.group(1), PENDIENTE)), txt)
    SALIDA.mkdir(parents=True, exist_ok=True)
    nombre = re.sub(r"[^A-Za-z0-9_-]+", "_", modelo).strip("_")
    pagina = SALIDA / f"{nombre}.html"
    pagina.write_text(txt, encoding="utf-8")
    res = {"pagina": str(pagina), "qr": None, "pendientes": txt.count(PENDIENTE)}
    try:
        import qrcode
        from qrcode.constants import ERROR_CORRECT_H
        q = qrcode.QRCode(error_correction=ERROR_CORRECT_H, box_size=20, border=4)   # 4 módulos de margen (zona quieta)
        q.add_data(url)
        q.make(fit=True)
        png = SALIDA / f"{nombre}.png"
        q.make_image(fill_color="black", back_color="white").save(png)
        res["qr"] = str(png)
    except ImportError:
        res["aviso"] = "sin la biblioteca qrcode: pip install qrcode[pil] y volver a ejecutar para obtener el PNG"
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--url", required=True, help="dirección permanente donde se publicará la página")
    ap.add_argument("--modelo", default="Nodo sensor Edge-IoT")
    ap.add_argument("--rol", default="nodo sensor", choices=["nodo sensor", "repetidor", "radio del gateway"])
    a = ap.parse_args()
    r = generar(a.url, a.modelo, a.rol)
    print(f"Página: {r['pagina']}  ({r['pendientes']} campos [COMPLETAR])")
    print(f"QR: {r['qr']}" if r["qr"] else r["aviso"])


if __name__ == "__main__":
    main()
