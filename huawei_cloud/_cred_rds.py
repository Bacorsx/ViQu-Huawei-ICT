#!/usr/bin/env python3
"""Deja credenciales.json apuntando a una base de RDS for PostgreSQL (lo usa desplegar_ecs.sh --rds).

  _cred_rds.py <ruta/credenciales.json> postgresql://usuario:clave@<ip-privada>:5432/viqu_huawei

La base de pruebas es la misma URL con «_prueba» al final del nombre: créala también en RDS (las pruebas la vacían,
nunca tocan la de operación). Si la clave tiene símbolos, escríbelos codificados (%40 por @, etc.).
"""
import json
import shutil
import sys
from pathlib import Path
from urllib.parse import urlsplit


def main(ruta: str, url: str) -> int:
    u = urlsplit(url)
    if u.scheme not in ("postgresql", "postgres") or not (u.username and u.password and u.hostname and u.path[1:]):
        print("URL inválida: debe ser postgresql://usuario:clave@host:5432/base", file=sys.stderr)
        return 1
    cred = Path(ruta)
    if not cred.exists():
        shutil.copy(cred.parent / "credenciales.ejemplo.json", cred)
    c = json.loads(cred.read_text(encoding="utf-8-sig"))
    pg = c.setdefault("postgres", {})
    pg["url"] = url
    pg["url_prueba"] = f"{u.scheme}://{u.netloc}{u.path}_prueba"
    pg["servicio"] = "rds"
    cred.write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
    cred.chmod(0o600)
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1], sys.argv[2]))
