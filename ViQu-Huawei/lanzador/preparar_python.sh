#!/usr/bin/env bash
# Linux (y macOS): deja listo el entorno .venv de esta carpeta con Python 3.12 o superior y las librerías de
# requirements.txt. Lo usan ../instalar_huawei.sh (primera vez) y ../abrir_huawei.sh (cada vez; si ya está todo, no hace nada).
#
# Cómo consigue Python, en orden:
#   1. un python3.14 / 3.13 / 3.12 / python3 del sistema (>= 3.12) que pueda crear entornos (módulo venv);
#   2. si el Python del sistema es >= 3.12 pero le falta venv (Debian/Ubuntu lo separan): instala python3-venv con sudo;
#   3. si no hay Python >= 3.12 (p. ej. Ubuntu 22.04 trae 3.10): usa uv (https://docs.astral.sh/uv) para descargar
#      Python 3.13 en la carpeta del usuario, sin tocar el Python del sistema.
set -u
cd "$(dirname "$0")/.." || exit 1
LIBS="import psycopg, pandas, numpy, scipy, sklearn, xgboost, shap, fastapi, uvicorn, pyarrow, webview, RNS, cryptography, openpyxl"
[ -f requirements-huawei.txt ] && LIBS="$LIBS, paho.mqtt, redis"     # ViQu-Huawei: IoTDA y DCS for Redis
PY=.venv/bin/python

version_ok() { "$1" -c 'import sys; sys.exit(sys.version_info < (3, 12))' >/dev/null 2>&1; }
sudo_() { if [ "$(id -u)" = 0 ]; then "$@"; else sudo "$@"; fi; }
instalar_paquetes() {          # instalar_paquetes <apt> <dnf> <zypper> <pacman>
  if command -v apt-get >/dev/null; then sudo_ apt-get update -qq && sudo_ env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq $1
  elif command -v dnf >/dev/null; then sudo_ dnf install -y -q $2
  elif command -v zypper >/dev/null; then sudo_ zypper --non-interactive install $3
  elif command -v pacman >/dev/null; then sudo_ pacman -S --noconfirm --needed $4
  else return 1; fi
}

if [ -x "$PY" ] && version_ok "$PY" && "$PY" -c "$LIBS" >/dev/null 2>&1; then
  echo "      OK: $PWD/$PY"
  exit 0
fi

if ! { [ -x "$PY" ] && version_ok "$PY" && "$PY" -m pip --version >/dev/null 2>&1; }; then
  echo "      Se crea el entorno de Python .venv (una sola vez)."
  rm -rf .venv
  creado=""
  for c in python3.14 python3.13 python3.12 python3; do
    command -v "$c" >/dev/null || continue
    version_ok "$c" || continue
    if "$c" -m venv .venv >/dev/null 2>&1 && [ -x "$PY" ] && "$PY" -m pip --version >/dev/null 2>&1; then
      creado="$c"; break
    fi
    rm -rf .venv
    # Debian/Ubuntu: el módulo venv viene aparte (python3-venv o python3.X-venv)
    if command -v apt-get >/dev/null; then
      v=$("$c" -c 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}")')
      echo "      A $c le falta el módulo venv: se instala python$v-venv (pide la clave con sudo)."
      instalar_paquetes "python3-venv python$v-venv" "" "" "" || true
      if "$c" -m venv .venv >/dev/null 2>&1 && "$PY" -m pip --version >/dev/null 2>&1; then creado="$c"; break; fi
      rm -rf .venv
    fi
  done
  if [ -n "$creado" ]; then
    echo "      Python del sistema: $(command -v "$creado") ($("$PY" --version))"
  else
    echo "      No hay Python 3.12 o superior en el sistema: se usa uv para descargar Python 3.13 (sin tocar el sistema)."
    UV=$(command -v uv || true)
    [ -n "$UV" ] || UV="$HOME/.local/bin/uv"
    if [ ! -x "$UV" ]; then
      if ! command -v curl >/dev/null && ! command -v wget >/dev/null; then
        echo "      Falta curl: se instala (pide la clave con sudo)."
        instalar_paquetes curl curl curl curl || { echo "      ✗ No se pudo instalar curl."; exit 1; }
      fi
      if command -v curl >/dev/null; then curl -LsSf https://astral.sh/uv/install.sh | env UV_NO_MODIFY_PATH=1 sh
      else wget -qO- https://astral.sh/uv/install.sh | env UV_NO_MODIFY_PATH=1 sh; fi
      [ -x "$UV" ] || { echo "      ✗ No se pudo instalar uv."; exit 1; }
    fi
    "$UV" venv --seed --python 3.13 .venv || { echo "      ✗ uv no pudo crear el entorno."; exit 1; }
    echo "      Python de uv: $("$PY" --version)"
  fi
fi

echo "      Instalando las librerías de requirements.txt (unos minutos la primera vez, con Internet)…"
"$PY" -m pip install --upgrade pip -q || exit 1
"$PY" -m pip install -r requirements.txt || { echo "      ✗ pip no pudo instalar requirements.txt (mensaje arriba)."; exit 1; }
if [ -f requirements-huawei.txt ]; then
  "$PY" -m pip install -r requirements-huawei.txt || { echo "      ✗ pip no pudo instalar requirements-huawei.txt."; exit 1; }
fi
"$PY" -c "$LIBS" || exit 1
echo "      OK: $PWD/$PY"
