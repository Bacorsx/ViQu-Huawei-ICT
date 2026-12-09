"""Escribe datos/openapi.json desde la app FastAPI (sin levantar el servidor), para generar los tipos del frontend.

  python -m herramientas.exportar_openapi && (cd frontend && npm run contrato)
"""
import json

import config as C
from central.api import app

if __name__ == "__main__":
    ruta = C.DATOS / "openapi.json"
    ruta.write_text(json.dumps(app.openapi(), ensure_ascii=False, indent=1), encoding="utf-8")
    print(ruta, len(app.openapi()["components"]["schemas"]), "esquemas")
