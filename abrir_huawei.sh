#!/usr/bin/env bash
# Abre ViQu en Linux (la primera vez: ./instalar_huawei.sh). Levanta el servidor solo en 127.0.0.1 y abre el iniciador:
# en una ventana propia si hay GTK o Qt para Python; si no, en Chrome, Chromium o Edge en modo app.
APP="${VIQU_APP:-ViQu-Huawei}"
cd "$(dirname "$0")/$APP" || { echo "No se encuentra la carpeta $APP junto a este archivo."; exit 1; }
if [ ! -x .venv/bin/python ]; then
  echo "$APP aún no está instalado en este equipo: ejecuta primero el instalador (./instalar_huawei.sh)"
  exit 1
fi
bash lanzador/preparar_python.sh >/dev/null || { echo "Faltan librerías: vuelve a ejecutar ./instalar_huawei.sh"; exit 1; }
if .venv/bin/python -c "import gi" >/dev/null 2>&1 || .venv/bin/python -c "import qtpy" >/dev/null 2>&1; then
  exec .venv/bin/python -m lanzador.iniciador "$@"
fi
exec .venv/bin/python -m lanzador.iniciador --navegador "$@"
