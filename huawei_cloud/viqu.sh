#!/usr/bin/env bash
# ==============================================================================================================
#  Operación de ViQu-Huawei en el servidor (después de desplegar_ecs.sh). Ejecutar con sudo.
#
#  sudo huawei_cloud/viqu.sh estado                      servicios, /salud, sitio activo y si el modelo está al día
#  sudo huawei_cloud/viqu.sh registros [api|gateways|vivo] últimas líneas del servicio
#  sudo huawei_cloud/viqu.sh reiniciar                   reinicia los servicios (tras cambiar /etc/viqu-huawei/viqu.env)
#
#  ADAPTAR A OTRO LUGAR (otro clima, otra quebrada; docs/MANUAL_SITIOS.md)
#  sudo huawei_cloud/viqu.sh sitio listar                sitios disponibles y si cada archivo es válido
#  sudo huawei_cloud/viqu.sh sitio nuevo <id>            crea sitios/<id>.json desde la plantilla (luego editarlo)
#  sudo huawei_cloud/viqu.sh sitio validar <id>          revisa el archivo sin activarlo
#  sudo huawei_cloud/viqu.sh sitio activar <id>          valida, lo deja como VIQU_SITIO y reinicia
#  sudo huawei_cloud/viqu.sh sitio umbrales --nodo 3 --seccion s.csv --cota-dano 112.4 [--escribir]
#                                                        umbrales medidos de la sección real (herramientas/umbrales_sitio.py)
#
#  MÁS DATOS DE ENTRENAMIENTO (docs/DATOS_MODELO.md)
#  sudo huawei_cloud/viqu.sh datos estado                qué hay en la base y si el modelo quedó desactualizado
#  sudo huawei_cloud/viqu.sh datos ceaza                 descarga/actualiza la lluvia de CEAZA-Met (reanudable)
#  sudo huawei_cloud/viqu.sh datos dga <archivos…>       carga caudal y altura de la DGA (xlsx o csv)
#  sudo huawei_cloud/viqu.sh reentrenar                  historia + modelo central + modelo de borde (si hay datos nuevos)
#  sudo huawei_cloud/viqu.sh reentrenar --forzar         reentrena aunque no haya datos nuevos
#
#  OTROS
#  sudo huawei_cloud/viqu.sh simular [tormenta|…]        corrida en vivo simulada (para la demo); «simular detener»
#  sudo huawei_cloud/viqu.sh usuarios lista|crear <n> <rol>|nueva-clave <n>
#  sudo huawei_cloud/viqu.sh gateway-cert <nombre>       certificado mTLS de un gateway nuevo
#  sudo huawei_cloud/viqu.sh respaldo [obs://bucket/ruta] base + modelos + sitios; a OBS si se da el destino
#  sudo huawei_cloud/viqu.sh actualizar                  git pull + librerías + migraciones + reinicio
#  sudo huawei_cloud/viqu.sh pruebas                     batería de pruebas (usa la base _prueba, nunca la de operación)
#  sudo huawei_cloud/viqu.sh py <módulo> [args]          cualquier módulo de la app con su entorno (p. ej. comun.sitio)
# ==============================================================================================================
set -uo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
RAIZ="$(cd "$AQUI/.." && pwd)"
APP_DIR="$RAIZ/${VIQU_APP:-ViQu-Huawei}"
ETC=/etc/viqu-huawei
ENVF=$ETC/viqu.env
USUARIO=viqu
PY="$APP_DIR/.venv/bin/python"
SERVICIOS="viqu-huawei-api viqu-huawei-gateways viqu-huawei-vivo"

ayuda() { sed -n 2,33p "$0" | sed 's/^# \{0,1\}//'; }
[ $# -ge 1 ] || { ayuda; exit 0; }
[ "$(id -u)" = 0 ] || { echo "Ejecuta con sudo: sudo $0 $*"; exit 1; }
[ -x "$PY" ] || { echo "ViQu-Huawei no está instalado aquí: sudo huawei_cloud/desplegar_ecs.sh"; exit 1; }

# corre un módulo de la app como el usuario viqu, con las variables de los servicios
app() {
  ( set -a; [ -f "$ENVF" ] && . "$ENVF"; set +a
    cd "$APP_DIR" && exec runuser -u "$USUARIO" -- env PYTHONIOENCODING=utf-8 "$PY" "$@" )
}
activos() { for s in $SERVICIOS; do systemctl is-enabled --quiet "$s" 2>/dev/null && echo "$s"; done; }
reiniciar() { for s in $(activos); do systemctl restart "$s" && echo "      ✓ $s reiniciado"; done; }
pon() {
  if grep -q "^$1=" "$ENVF"; then sed -i "s|^$1=.*|$1=$2|" "$ENVF"; else echo "$1=$2" >> "$ENVF"; fi
}

cmd="$1"; shift
case "$cmd" in
  estado)
    for s in $(activos) nginx; do
      systemctl is-enabled --quiet "$s" 2>/dev/null || continue
      printf "  %-24s %s\n" "$s" "$(systemctl is-active "$s")"
    done
    echo; echo "  /salud: $(curl -s -m 5 http://127.0.0.1:8000/salud | head -c 400)"; echo
    app -m comun.sitio | head -8
    app -c "from central.modelo import estado_modelo as e; r=e(); print('  modelo:', 'al día' if r['al_dia'] else 'DESACTUALIZADO → reentrenar', '·', '; '.join(r['cambios']) or 'sin cambios en los datos')"
    ;;
  registros)
    journalctl -u "viqu-huawei-${1:-api}" -n "${2:-60}" --no-pager ;;
  reiniciar)
    reiniciar ;;

  sitio)
    sub="${1:-listar}"; shift || true
    case "$sub" in
      listar) app -m comun.sitio ;;
      nuevo)
        id="${1:?falta el id (letras minúsculas, números y guiones)}"
        [[ "$id" =~ ^[a-z0-9-]+$ ]] || { echo "El id va en minúsculas, números y guiones"; exit 2; }
        f="$APP_DIR/sitios/$id.json"
        [ -e "$f" ] && { echo "Ya existe $f"; exit 1; }
        sed -e "s/\"id\": \"plantilla-sin-umbral-regional\"/\"id\": \"$id\"/" \
            -e "s/\"nombre\": \"Plantilla: sitio nuevo sin umbral regional publicado\"/\"nombre\": \"$id (por completar)\"/" \
            "$APP_DIR/sitios/plantilla-sin-umbral-regional.json" > "$f"
        chown "$USUARIO:$USUARIO" "$f"
        echo "      ✓ $f creado desde la plantilla."
        echo "        Edítalo (tipo_fenomeno, umbral_regional, isoterma, alerta; docs/MANUAL_SITIOS.md §1-3) y luego:"
        echo "        sudo $0 sitio validar $id && sudo $0 sitio activar $id" ;;
      validar)
        id="${1:?falta el id}"; app -m comun.sitio --validar "sitios/$id.json" ;;
      activar)
        id="${1:?falta el id}"
        app -m comun.sitio --validar "sitios/$id.json" || { echo "No se activa: corrige el archivo"; exit 1; }
        pon VIQU_SITIO "$id"; echo "      ✓ VIQU_SITIO=$id en $ENVF"
        reiniciar; app -m comun.sitio | head -7
        echo "      Gateways en terreno: envía el mismo archivo por la sombra de IoTDA (propiedad «sitio», docs/HUAWEI_CLOUD.md §3.5)" ;;
      umbrales) app -m herramientas.umbrales_sitio "$@" ;;
      *) ayuda; exit 2 ;;
    esac ;;

  datos)
    sub="${1:-estado}"; shift || true
    case "$sub" in
      estado)
        app -c "
from central.modelo import estado_modelo, huella_datos
for t, v in huella_datos().items(): print(f'  historico.{t}: {v[\"filas\"]} filas')
r = estado_modelo(); print('  modelo:', 'al día' if r['al_dia'] else 'DESACTUALIZADO: ' + '; '.join(r['cambios']))" ;;
      ceaza) app -m herramientas.descarga_ceaza "$@" ;;
      dga)
        [ $# -ge 1 ] || { echo "Uso: $0 datos dga <archivo.xlsx|csv|carpeta> [--codigo N] [--validado]"; exit 2; }
        tmp=$(mktemp -d); chown "$USUARIO" "$tmp"; args=()
        for a in "$@"; do if [ -e "$a" ]; then cp -r "$a" "$tmp/"; args+=("$tmp/$(basename "$a")"); else args+=("$a"); fi; done
        chown -R "$USUARIO" "$tmp"; app -m herramientas.descarga_dga "${args[@]}"; rm -rf "$tmp" ;;
      *) ayuda; exit 2 ;;
    esac ;;

  reentrenar)
    if [ "${1:-}" != "--forzar" ]; then
      if app -c "from central.modelo import estado_modelo as e; import sys; sys.exit(0 if e()['al_dia'] else 1)"; then
        echo "      El modelo ya está al día con los datos de la base: no hace falta reentrenar (--forzar para hacerlo igual)."
        exit 0
      fi
    fi
    echo "▶ Respaldo previo del modelo vigente"; ts=$(date +%Y%m%d-%H%M%S)
    [ -d "$APP_DIR/datos/modelos" ] && cp -a "$APP_DIR/datos/modelos" "$APP_DIR/datos/modelos.antes-$ts"
    echo "▶ Historia + Silver/Gold + modelo central (XGBoost + SHAP), ~25 min"
    app -m central.pipeline historia || { echo "✗ Falló: el modelo anterior sigue en datos/modelos.antes-$ts"; exit 1; }
    echo "▶ Modelo de borde (MLP para el gateway; con MindSpore si está instalado)"
    app -m central.modelo_borde || echo "      ⚠ el modelo de borde no se reentrenó (el central sí)"
    reiniciar
    echo "      ✓ Listo. El modelo anterior quedó en datos/modelos.antes-$ts. Los gateways bajan el nuevo de GET /api/v1/borde." ;;

  simular)
    if [ "${1:-}" = "detener" ]; then app -m simulacion.control detener
    elif [ "${1:-}" = "estado" ]; then app -m simulacion.control estado
    else app -m simulacion.control iniciar --situacion "${1:-tormenta}" --factor "${2:-60}"; fi ;;

  usuarios)
    app -m comun.usuarios "$@" ;;

  gateway-cert)
    bash "$AQUI/certificados.sh" gateway "${1:?falta el nombre del gateway}" ;;

  respaldo)
    dest="/var/backups/viqu-huawei/$(date +%Y%m%d-%H%M%S)"; install -d -m 700 "$dest"
    url=$(app -c "import config as C; print(C.DB_URL)")
    if command -v pg_dump >/dev/null; then
      pg_dump --no-owner "$url" | gzip > "$dest/viqu_huawei.sql.gz" && echo "      ✓ base → $dest/viqu_huawei.sql.gz"
    else echo "      ⚠ falta pg_dump (postgresql-client): la base no se respaldó"; fi
    tar -C "$APP_DIR" -czf "$dest/modelos_y_sitios.tar.gz" datos/modelos sitios $( [ -d "$APP_DIR/datos/sitio" ] && echo datos/sitio )
    echo "      ✓ modelos y sitios → $dest/modelos_y_sitios.tar.gz"
    if [ -n "${1:-}" ]; then
      if command -v obsutil >/dev/null; then obsutil cp -r -f "$dest" "${1%/}/" && echo "      ✓ copiado a $1"
      else echo "      ⚠ falta obsutil (https://support.huaweicloud.com/intl/en-us/utiltg-obs/obs_11_0003.html): quedó solo en $dest"; fi
    fi ;;

  actualizar)
    git -C "$RAIZ" pull --ff-only || { echo "✗ git pull falló (cambios locales en el clon?)"; exit 1; }
    chown -R "$USUARIO:$USUARIO" "$APP_DIR"
    ( cd "$APP_DIR" && runuser -u "$USUARIO" -- bash lanzador/preparar_python.sh ) || exit 1
    app -m lanzador.instalar --sin-preguntas || exit 1
    chown -R "$USUARIO:$USUARIO" "$APP_DIR"
    reiniciar ;;

  pruebas)
    app -m pytest -q pruebas "$@" ;;

  py)
    app -m "$@" ;;

  -h|--help|ayuda) ayuda ;;
  *) echo "Comando desconocido: $cmd"; ayuda; exit 2 ;;
esac
