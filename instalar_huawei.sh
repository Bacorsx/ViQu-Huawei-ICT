#!/usr/bin/env bash
# ==============================================================================================================
#  INSTALADOR de ViQu (Vigía de Quebrada) para Linux (Ubuntu, Debian, Fedora, openSUSE, Arch…), en un equipo sin
#  nada instalado. Detalle: ViQu-Huawei/INSTALACION.md. Uso: ./instalar_huawei.sh. Luego: ./abrir_huawei.sh
#
#  1. Revisión previa: Internet, curl o wget, sudo, gestor de paquetes. Si falta algo, deja el enlace de descarga.
#  2. Python 3.12+ (del sistema, o 3.13 con uv) y TODAS las librerías de ViQu-Huawei/requirements.txt, de Internet.
#  3. Revisión completa (ViQu-Huawei/lanzador/verificar.py): librerías, espacio, puertos, PostgreSQL, datos y modelo.
#  4. ViQu-Huawei/lanzador/instalar.py: credenciales al azar, PostgreSQL de la distribución (si falta), bases viqu y
#     viqu_prueba, historia procesada y modelo YA ENTRENADO. No entrena nada.
#  Pide la clave de administrador (sudo) solo para instalar paquetes del sistema y crear el usuario de la base.
#  Se puede repetir sin riesgo.
# ==============================================================================================================
set -u
RAIZ="$(cd "$(dirname "$0")" && pwd)"
APP="${VIQU_APP:-ViQu-Huawei}"
cd "$RAIZ/$APP" || { echo "No se encuentra la carpeta $APP junto a este archivo."; exit 1; }
falla() {
  echo
  echo "La instalación no terminó. Resuelve lo marcado con ✗ usando los enlaces de arriba y vuelve a ejecutar"
  echo "./instalar_huawei.sh: lo que ya quedó hecho no se repite. (Ayuda: $APP/INSTALACION.md, «Si algo falla»)"
  exit 1
}
echo
echo "=============================================================================="
echo " Instalación de $APP · Vigía de Quebrada (detalle: $APP/INSTALACION.md)"
echo "=============================================================================="
echo
echo "Paso 1 de 4: revisión previa"
FALTA=""
if [ "$(uname -m)" = "x86_64" ] || [ "$(uname -m)" = "aarch64" ]; then echo "      ✓ arquitectura $(uname -m)"
else echo "      ✗ arquitectura $(uname -m): la app necesita x86_64 o aarch64"; FALTA=1; fi
if command -v curl >/dev/null || command -v wget >/dev/null; then echo "      ✓ curl o wget"
else echo "      · falta curl: se instala en el paso 2 si hace falta"; fi
red=0
if command -v curl >/dev/null; then curl -sfI -m 20 https://pypi.org/simple/pip/ >/dev/null && red=1
elif command -v wget >/dev/null; then wget -q --spider -T 20 https://pypi.org/simple/pip/ && red=1
elif command -v python3 >/dev/null; then python3 -c "import urllib.request;urllib.request.urlopen('https://pypi.org/simple/pip/',timeout=20)" 2>/dev/null && red=1
fi
if [ "$red" = 1 ]; then echo "      ✓ Internet (pypi.org responde)"
elif [ -x .venv/bin/python ]; then echo "      ⚠ Internet: pypi.org no responde; se sigue con lo ya instalado"
else echo "      ✗ Internet: pypi.org no responde y hay que descargar Python y las librerías"
     echo "        → Revisa la conexión o el proxy (prueba https://pypi.org en el navegador)."; FALTA=1; fi
if [ "$(id -u)" = 0 ] || command -v sudo >/dev/null; then echo "      ✓ permisos de administrador (sudo)"
else echo "      ⚠ no hay sudo: no se podrán instalar paquetes del sistema (PostgreSQL, python3-venv)"
     echo "        → Pide permisos a quien administra el equipo o instala PostgreSQL: https://www.postgresql.org/download/linux/"; fi
if command -v apt-get >/dev/null || command -v dnf >/dev/null || command -v zypper >/dev/null || command -v pacman >/dev/null; then
  echo "      ✓ gestor de paquetes"
else echo "      ⚠ no se reconoce el gestor de paquetes (apt, dnf, zypper o pacman)"
     echo "        → Instala tú PostgreSQL 13+: https://www.postgresql.org/download/linux/"; fi
[ -n "$FALTA" ] && falla

echo
echo "Paso 2 de 4: Python y librerías (descargadas de Internet; unos minutos la primera vez)"
if ! bash lanzador/preparar_python.sh; then
  echo "        → Python: https://www.python.org/downloads/ · uv (descarga Python sin tocar el sistema): https://docs.astral.sh/uv/getting-started/installation/"
  falla
fi

echo
echo "Paso 3 de 4: revisión completa"
.venv/bin/python -m lanzador.verificar || falla

echo
echo "Paso 4 de 4: credenciales, PostgreSQL, bases de datos, datos y modelo entrenado"
.venv/bin/python -m lanzador.instalar "$@" || falla
echo
echo "Usuarios del visualizador (uno por rol, con clave al azar; si ya existen no se tocan)"
.venv/bin/python -m comun.usuarios crear-todos --archivo datos/claves_iniciales.txt   || echo "      ⚠ No se pudieron crear los usuarios: créalos en el iniciador (tarjeta Usuarios)."
chmod +x "$RAIZ"/*.sh lanzador/preparar_python.sh 2>/dev/null
if ! .venv/bin/python -c "import gi" >/dev/null 2>&1 && ! .venv/bin/python -c "import qtpy" >/dev/null 2>&1; then
  echo "      · Sin GTK/Qt para Python: ViQu se abrirá en el navegador (Chrome, Chromium o Edge) en vez de una ventana propia."
fi
echo "Para abrir $APP: ./abrir_huawei.sh"
