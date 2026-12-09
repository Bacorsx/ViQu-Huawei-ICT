#!/usr/bin/env bash
# ==============================================================================================================
#  ViQu-Huawei en un ECS de Huawei Cloud (o cualquier servidor Linux): de un clon del repositorio a la central
#  funcionando como servicio, en un solo comando. Detalle y pasos de la consola: huawei_cloud/LEEME.md.
#
#    sudo ./huawei_cloud/desplegar_ecs.sh                       # base PostgreSQL en el mismo ECS, solo 127.0.0.1
#    sudo ./huawei_cloud/desplegar_ecs.sh --https               # + nginx con HTTPS en 443 (usuario y clave por rol)
#    sudo ./huawei_cloud/desplegar_ecs.sh --gateways <ip-o-dns> # + recepción de gateways con mTLS en 8443
#    sudo ./huawei_cloud/desplegar_ecs.sh --rds "postgresql://usuario:clave@<ip-privada-rds>:5432/viqu_huawei"
#    sudo ./huawei_cloud/desplegar_ecs.sh --redis "redis://:clave@<ip-privada-dcs>:6379/0" --sitio santa-gracia
#
#  Qué hace (se puede repetir sin riesgo; lo ya hecho se conserva):
#   1. Instala la app con el instalador de Linux (../instalar_huawei.sh): Python, librerías, PostgreSQL (o usa RDS),
#      base con la historia ya procesada, modelo YA ENTRENADO y un usuario por rol con clave al azar.
#   2. Crea el usuario de sistema «viqu» (los servicios no corren como root) y /etc/viqu-huawei/viqu.env.
#   3. Instala los servicios systemd: viqu-huawei-api (siempre), viqu-huawei-gateways y viqu-huawei-vivo (con
#      --gateways) y nginx (con --https). Arrancan solos al reiniciar el ECS.
#   4. Comprueba /salud y deja el resumen. Operación diaria: huawei_cloud/viqu.sh (estado, sitios, datos, reentrenar…)
# ==============================================================================================================
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
RAIZ="$(cd "$AQUI/.." && pwd)"
APP_DIR="$RAIZ/${VIQU_APP:-ViQu-Huawei}"
ETC=/etc/viqu-huawei
ENVF=$ETC/viqu.env
USUARIO=viqu

SITIO="" RDS="" REDIS="" HTTPS=0 GATEWAYS="" NOMBRE_HTTPS=""
while [ $# -gt 0 ]; do
  case "$1" in
    --sitio) SITIO="$2"; shift 2 ;;
    --rds) RDS="$2"; shift 2 ;;
    --redis) REDIS="$2"; shift 2 ;;
    --https) HTTPS=1; if [ $# -gt 1 ] && [ "${2#--}" = "$2" ]; then NOMBRE_HTTPS="$2"; shift; fi; shift ;;
    --gateways) GATEWAYS="$2"; shift 2 ;;
    -h|--help) sed -n 2,19p "$0"; exit 0 ;;
    *) echo "Opción desconocida: $1 (ver --help)"; exit 2 ;;
  esac
done

ok()    { echo "      ✓ $*"; }
aviso() { echo "      ⚠ $*"; }
paso()  { echo; echo "── $*"; }
falla() { echo; echo "✗ $*"; exit 1; }

[ "$(id -u)" = 0 ] || falla "Ejecuta con sudo: sudo $0 $*"
[ -d "$APP_DIR" ] || falla "No está la carpeta $APP_DIR (¿clonaste el repositorio completo?)"
command -v systemctl >/dev/null || falla "Este equipo no tiene systemd: usa ../instalar_huawei.sh y ../abrir_huawei.sh"

instalar_paquetes() {          # nombres apt / dnf
  if command -v apt-get >/dev/null; then apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq $1 >/dev/null
  elif command -v dnf >/dev/null; then dnf install -y -q $2 >/dev/null
  elif command -v yum >/dev/null; then yum install -y -q $2 >/dev/null
  else return 1; fi
}

echo "=============================================================================="
echo " ViQu-Huawei · despliegue en servidor ($(. /etc/os-release 2>/dev/null; echo "${PRETTY_NAME:-Linux}"), $(uname -m))"
echo "=============================================================================="

# ---------------------------------------------------------------------------------------------- 0. requisitos
paso "Paso 1 de 5: herramientas del sistema"
instalar_paquetes "curl openssl ca-certificates git" "curl openssl ca-certificates git" || aviso "no se pudieron instalar curl/openssl/git: se sigue"
ok "curl, openssl y git"
mem=$(awk '/MemTotal/ {printf "%d", $2/1024/1024 + 0.5}' /proc/meminfo)
[ "${mem:-0}" -ge 2 ] && ok "memoria: ${mem} GB" || aviso "memoria: ${mem} GB (se recomiendan 2 GB o más; reentrenar pide 4 GB)"

# ---------------------------------------------------------------------------------------------- 1. RDS (opcional)
if [ -n "$RDS" ]; then
  paso "Base en RDS for PostgreSQL"
  "$AQUI/_cred_rds.py" "$APP_DIR/credenciales.json" "$RDS" || falla "No se pudo preparar credenciales.json con la URL de RDS"
  ok "credenciales.json apunta a RDS (base de prueba: la misma URL terminada en _prueba)"
fi

# ---------------------------------------------------------------------------------------------- 2. la app
paso "Paso 2 de 5: la app (Python, librerías, PostgreSQL, historia procesada, modelo y usuarios)"
chmod +x "$RAIZ"/*.sh "$APP_DIR"/lanzador/*.sh 2>/dev/null || true
VIQU_APP="$(basename "$APP_DIR")" bash "$RAIZ/instalar_huawei.sh" --sin-preguntas || falla "El instalador de la app no terminó (ver arriba)"

# ---------------------------------------------------------------------------------------------- 3. usuario y entorno
paso "Paso 3 de 5: usuario de sistema y configuración"
if ! id "$USUARIO" >/dev/null 2>&1; then
  useradd --system --home-dir "$APP_DIR" --shell /usr/sbin/nologin "$USUARIO"
  ok "usuario de sistema «$USUARIO» creado (los servicios no corren como root)"
else ok "usuario de sistema «$USUARIO» ya existía"; fi
chown -R "$USUARIO:$USUARIO" "$APP_DIR"
chmod 600 "$APP_DIR/credenciales.json"
# el usuario viqu debe poder llegar a la carpeta (p. ej. si se clonó en /root o /home/<usuario>)
d="$APP_DIR"; while [ "$d" != "/" ]; do d="$(dirname "$d")"; chmod o+x "$d" 2>/dev/null || true; done

install -d -m 750 -o root -g "$USUARIO" "$ETC"
if [ ! -f "$ENVF" ]; then
  install -m 640 -o root -g "$USUARIO" "$AQUI/viqu.env.ejemplo" "$ENVF"
  ok "$ENVF creado"
else ok "$ENVF ya existía: se conserva"; fi
pon() {   # pon CLAVE valor → reemplaza o agrega en viqu.env
  if grep -q "^$1=" "$ENVF"; then sed -i "s|^$1=.*|$1=$2|" "$ENVF"; else echo "$1=$2" >> "$ENVF"; fi
}
if [ -n "$SITIO" ]; then
  [ -f "$APP_DIR/sitios/$SITIO.json" ] || falla "No existe sitios/$SITIO.json (ver: huawei_cloud/viqu.sh sitio listar)"
  pon VIQU_SITIO "$SITIO"; ok "sitio activo: $SITIO"
fi
[ -n "$REDIS" ] && { pon VIQU_REDIS_URL "$REDIS"; ok "caché en DCS for Redis"; }

# ---------------------------------------------------------------------------------------------- 4. servicios
paso "Paso 4 de 5: servicios"
PY="$APP_DIR/.venv/bin/python"
unidad() {   # unidad <plantilla> → /etc/systemd/system/<plantilla>
  sed -e "s|@APP@|$APP_DIR|g" -e "s|@PY@|$PY|g" -e "s|@USUARIO@|$USUARIO|g" -e "s|@ETC@|$ETC|g" \
      "$AQUI/servicios/$1" > "/etc/systemd/system/$1"
}
unidad viqu-huawei-api.service
UNIDADES="viqu-huawei-api"
if [ -n "$GATEWAYS" ]; then
  bash "$AQUI/certificados.sh" central "$GATEWAYS"
  unidad viqu-huawei-gateways.service
  unidad viqu-huawei-vivo.service
  UNIDADES="$UNIDADES viqu-huawei-gateways viqu-huawei-vivo"
fi
systemctl daemon-reload
for u in $UNIDADES; do systemctl enable --quiet "$u"; systemctl restart "$u"; ok "$u activo y habilitado al arranque"; done

if [ "$HTTPS" = 1 ]; then
  instalar_paquetes nginx nginx || falla "No se pudo instalar nginx"
  NOMBRE_HTTPS="${NOMBRE_HTTPS:-$(curl -s -m 5 http://169.254.169.254/latest/meta-data/public-ipv4 2>/dev/null || hostname -I | awk '{print $1}')}"
  install -d -m 750 "$ETC/tls"
  if [ ! -f "$ETC/tls/web.crt" ]; then
    if [[ "$NOMBRE_HTTPS" =~ ^[0-9.]+$ ]]; then SAN="IP:$NOMBRE_HTTPS"; else SAN="DNS:$NOMBRE_HTTPS"; fi
    openssl req -x509 -newkey rsa:3072 -sha256 -days 825 -nodes -subj "/CN=$NOMBRE_HTTPS" \
      -addext "subjectAltName=$SAN" -keyout "$ETC/tls/web.key" -out "$ETC/tls/web.crt" 2>/dev/null
    chmod 600 "$ETC/tls/web.key"
    ok "certificado propio para $NOMBRE_HTTPS (el navegador avisará; con dominio, cámbialo por uno de Let's Encrypt)"
  fi
  if [ -d /etc/nginx/sites-available ]; then CONF=/etc/nginx/sites-available/viqu-huawei; else CONF=/etc/nginx/conf.d/viqu-huawei.conf; fi
  sed -e "s|@ETC@|$ETC|g" -e "s|@NOMBRE@|$NOMBRE_HTTPS|g" "$AQUI/servicios/nginx-viqu-huawei.conf" > "$CONF"
  v=$(nginx -v 2>&1 | grep -o '[0-9]*\.[0-9]*\.[0-9]*' | head -1)
  if [ "$(printf '%s\n1.25.1\n' "$v" | sort -V | head -1)" = "1.25.1" ]; then   # nginx ≥ 1.25.1: directiva http2 aparte
    sed -i -e 's/listen 443 ssl http2;/listen 443 ssl;\n    http2 on;/' "$CONF"
  fi
  if [ -d /etc/nginx/sites-enabled ]; then ln -sf "$CONF" /etc/nginx/sites-enabled/viqu-huawei; rm -f /etc/nginx/sites-enabled/default; fi
  nginx -t -q && systemctl enable --quiet nginx && systemctl restart nginx
  ok "nginx: https://$NOMBRE_HTTPS → 127.0.0.1:8000 (abre 443 en el grupo de seguridad)"
fi

# ---------------------------------------------------------------------------------------------- 5. comprobación
paso "Paso 5 de 5: comprobación"
for _ in $(seq 1 40); do curl -sf -m 3 http://127.0.0.1:8000/salud >/dev/null && break; sleep 1; done
if curl -sf -m 5 http://127.0.0.1:8000/salud >/dev/null; then
  ok "la API responde en 127.0.0.1:8000 ($(curl -s -m 5 http://127.0.0.1:8000/salud | head -c 160)…)"
else
  journalctl -u viqu-huawei-api -n 30 --no-pager || true
  falla "La API no responde: revisa el registro de arriba (huawei_cloud/viqu.sh registros)"
fi

echo
echo "=============================================================================="
echo " ViQu-Huawei quedó funcionando como servicio."
echo "   Claves iniciales de cada rol: $APP_DIR/datos/claves_iniciales.txt (cópialas y BORRA el archivo)"
if [ "$HTTPS" = 1 ]; then echo "   Abrir: https://$NOMBRE_HTTPS"
else echo "   Abrir desde tu PC con un túnel SSH:  ssh -L 8000:127.0.0.1:8000 <usuario>@<ip-del-ecs>  → http://127.0.0.1:8000"; fi
[ -n "$GATEWAYS" ] && echo "   Gateways: https://$GATEWAYS:8443 con mTLS. Certificado de cada gateway: huawei_cloud/viqu.sh gateway-cert <nombre>"
echo "   Operación: sudo huawei_cloud/viqu.sh estado | sitio | datos | reentrenar | respaldo | actualizar"
echo "=============================================================================="
