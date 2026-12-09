"""Las pruebas usan SIEMPRE la base de prueba (credenciales.json → postgres.url_prueba), nunca la de operación."""
import json
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
try:
    _pg = json.loads((RAIZ / "credenciales.json").read_text(encoding="utf-8-sig")).get("postgres", {})
    if _pg.get("url_prueba"):
        os.environ["EDGE_DB_URL"] = _pg["url_prueba"]
except (OSError, ValueError):
    pass
os.environ.setdefault("EDGE_DATOS", str(RAIZ / "datos" / "_pruebas"))
os.environ.setdefault("EDGE_RED", "piloto")              # la fase elegida en la app no cambia las pruebas
os.environ.setdefault("EDGE_VIVO", str(RAIZ / "datos" / "_pruebas" / "vivo"))
