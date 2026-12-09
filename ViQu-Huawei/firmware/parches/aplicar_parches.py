# Script previo de PlatformIO: aplica los parches de parches/*.patch a las
# bibliotecas descargadas en .pio/libdeps (idempotente). Si es la primera
# compilación y la biblioteca aún no está descargada, ejecutar antes:
#   pio pkg install -e <entorno>
import subprocess
from pathlib import Path

Import("env")  # noqa: F821  (lo inyecta PlatformIO)

raiz = Path(env["PROJECT_DIR"])  # noqa: F821
libdeps = Path(env.subst("$PROJECT_LIBDEPS_DIR")) / env["PIOENV"]  # noqa: F821
for parche in sorted((raiz / "parches").glob("microreticulum_*.patch")):
    destino = libdeps / "microReticulum"
    if not destino.exists():
        print(f"[parches] {destino} aún no existe: ejecutar 'pio pkg install -e {env['PIOENV']}' y volver a compilar")  # noqa: F821
        continue
    ya = subprocess.run(["git", "apply", "--reverse", "--check", str(parche)], cwd=destino, capture_output=True).returncode == 0
    if not ya:
        subprocess.run(["git", "apply", str(parche)], cwd=destino, check=True)
        print(f"[parches] aplicado {parche.name}")
