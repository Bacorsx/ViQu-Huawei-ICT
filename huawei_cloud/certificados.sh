#!/usr/bin/env bash
# Certificados del enlace gateway → central (mTLS 1.3, docs/RETICULUM.md §4). CA propia del proyecto, guardada solo
# en el ECS (/etc/viqu-huawei/pki, nunca en git). Con identificadores de clave (SKI/AKI) y SAN: la verificación
# estricta de X.509 de Python 3.13+ rechaza certificados sin ellos.
#
#   sudo ./certificados.sh central <ip-o-dns-publico>   # CA (si falta) + certificado del servidor (puerto 8443)
#   sudo ./certificados.sh gateway <nombre>             # certificado de cliente de un gateway → pki/gateways/<nombre>/
set -euo pipefail
PKI=/etc/viqu-huawei/pki
DIAS=825
[ "$(id -u)" = 0 ] || { echo "Ejecuta con sudo"; exit 1; }
[ $# -eq 2 ] || { sed -n 2,7p "$0"; exit 2; }
install -d -m 750 -g viqu "$PKI" 2>/dev/null || install -d -m 750 "$PKI"
cd "$PKI"

if [ ! -f ca.key ]; then
  openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -sha256 -days 3650 -nodes \
    -subj "/O=ViQu/CN=CA del proyecto ViQu" -keyout ca.key -out ca_proyecto.crt \
    -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign" \
    -addext "subjectKeyIdentifier=hash" 2>/dev/null
  chmod 600 ca.key
  echo "      ✓ CA del proyecto creada ($PKI/ca_proyecto.crt)"
fi

emitir() {   # emitir <archivo-base> <CN> <SAN> <serverAuth|clientAuth>
  local ext; ext=$(mktemp)
  printf "basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\nextendedKeyUsage=%s\nsubjectAltName=%s\nsubjectKeyIdentifier=hash\nauthorityKeyIdentifier=keyid\n" "$4" "$3" > "$ext"
  openssl req -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -subj "/O=ViQu/CN=$2" -keyout "$1.key" -out "$1.csr" 2>/dev/null
  openssl x509 -req -in "$1.csr" -CA ca_proyecto.crt -CAkey ca.key -CAcreateserial -days $DIAS -sha256 \
    -extfile "$ext" -out "$1.crt" 2>/dev/null
  rm -f "$1.csr" "$ext"
  chmod 640 "$1.key"
}

case "$1" in
  central)
    if [ -f central.crt ] && openssl x509 -in central.crt -noout -ext subjectAltName 2>/dev/null | grep -q "$2"; then
      echo "      ✓ certificado de la central para $2 ya existe"
    else
      if [[ "$2" =~ ^[0-9.]+$ ]]; then SAN="IP:$2"; else SAN="DNS:$2"; fi
      emitir central "$2" "$SAN" serverAuth
      chgrp viqu central.key 2>/dev/null || true
      echo "      ✓ certificado de la central para $2"
    fi
    echo "      Huella para los gateways (EDGE_CENTRAL_HUELLA): $(openssl x509 -in central.crt -noout -fingerprint -sha256 | cut -d= -f2)"
    ;;
  gateway)
    [[ "$2" =~ ^[A-Za-z0-9_-]+$ ]] || { echo "Nombre de gateway: letras, números, - o _"; exit 2; }
    install -d -m 750 "gateways/$2"
    emitir "gateways/$2/$2" "$2" "DNS:$2" clientAuth
    cp ca_proyecto.crt "gateways/$2/"
    H=$(openssl x509 -in central.crt -noout -fingerprint -sha256 2>/dev/null | cut -d= -f2 || echo "(crea antes el de la central)")
    cat > "gateways/$2/gateway.env" <<EOF
# Variables del gateway «$2» (copiar al gateway junto con los .crt/.key de esta carpeta; nunca a git)
EDGE_CENTRAL_URL=https://<ip-o-dns-de-la-central>:8443
EDGE_CENTRAL_CA=ca_proyecto.crt
EDGE_CENTRAL_CERT=$2.crt
EDGE_CENTRAL_CLAVE=$2.key
EDGE_CENTRAL_HUELLA=$H
EOF
    echo "      ✓ gateway «$2»: copia la carpeta $PKI/gateways/$2/ al gateway por un medio seguro (scp)"
    ;;
  *) sed -n 2,7p "$0"; exit 2 ;;
esac
