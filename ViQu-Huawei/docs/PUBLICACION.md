# Publicar ViQu: local, Internet (sin puertos abiertos) y nube

## Reglas

- **Nada escucha hacia la red.** El servidor de ViQu (`lanzador/servicio.py`) escucha solo en `127.0.0.1:8000`, y
  PostgreSQL solo en `localhost` (desde el 2026-11-15; el respaldo de la configuración anterior está junto a
  `postgresql.conf`). `python -m lanzador.verificar` lo revisa en «Puertos de ViQu solo en este equipo».
- **Lo que viene de Internet entra solo por un túnel saliente.** Antes de llegar a ViQu pasa por dos controles:
  Cloudflare Access (correo autorizado) y el usuario de ViQu.
- **El modo prototipo funciona solo dentro del equipo.** En ese modo se elige el rol sin clave. Desde afuera siempre
  se exige usuario y clave (`python -m comun.usuarios crear`).

## 1. Local, en el equipo del backend

- `Abrir ViQu.exe` → el iniciador → la vista por rol en una ventana o en el navegador: `http://127.0.0.1:8000`.
- El servidor sigue corriendo aunque se cierre el iniciador. Se apaga con «Apagar ViQu» o con
  `python -m lanzador.servicio detener`.

## 2. API pública de datos, al estilo de CEAZA-Met

Son servicios web de solo lectura, que otros sistemas consumen por URL:

| Ruta | Clave | Qué entrega |
|---|---|---|
| `/api/datos/v1/estaciones` | no | Estaciones de la red |
| `/api/datos/v1/estado` | no | Estado actual por estación |
| `/api/datos/v1/serie?estacion=1&variable=nivel_cm,lluvia_mm&desde=…&hasta=…&formato=csv` | sí | Serie de 5 min (capa Oro), hasta 31 días |
| `/api/datos/v1/alertas?desde=…&formato=csv` | sí | Cambios de alerta (sin el acta del COGRID) |
| `/api/datos/v1/catalogo` | no | Fuentes de datos que usa ViQu |
| `/api/datos/docs` | — | Documentación interactiva |

- **Claves:** se crean con `python -m comun.claves crear "Institución" --limite 120`, que muestra la clave una sola vez.
  Se gestionan con `listar` y `revocar <id>`. Se guarda solo su SHA-256.
- **Límites:** sin clave, 20 consultas por minuto por IP; con clave, el límite propio de cada una. Al superarlo, la
  respuesta es 429.
- **Navegadores de otros dominios:** solo los orígenes que estén en `credenciales.json → publicacion.origenes`
  (`https://…`) pueden consumir la API.

## 3. Controles de acceso (`central/seguridad.py`)

- **Local o remota:** una solicitud es local si nace en `127.0.0.1` y no trae las cabeceras del túnel o de un proxy. Las
  cabeceras `CF-Connecting-IP` y `X-Forwarded-For` solo se creen si la conexión viene del propio equipo, donde corre
  el túnel; desde cualquier otra IP no se pueden falsificar.
- **Lo que exige una solicitud remota:**
  - sesión para todo `/api/v1` (salvo `contexto` y `sesion`);
  - bloqueo de `/docs`, `/openapi.json`, `/central/*` (salvo la instancia mTLS) y `/api/v1/sistema`;
  - un tope de 600 consultas por minuto por IP.
- **Ingreso:** 5 intentos fallidos por usuario o por IP bloquean 15 minutos. Los tokens duran 12 h y se revocan con
  `POST /api/v1/sesion/salir`.
- **Cabeceras de seguridad:**
  - CSP (sin scripts externos ni iframes);
  - `X-Frame-Options: DENY`, `nosniff` y `Referrer-Policy: no-referrer`;
  - HSTS cuando llega por HTTPS.
- **Registro de accesos:** `datos/accesos.jsonl`, encadenado con HMAC («viqu-accesos»). Guarda cada solicitud remota,
  cada escritura y cada consulta a la API pública. El Analista lo ve en Analista → Accesos; si se altera una línea,
  aparece como «alterado».
- **Recepción de los gateways:** solo por la instancia HTTPS con mTLS (TLS 1.3 y certificado de gateway obligatorio;
  ver `central/api.py`).

## 4. Internet: túnel con nombre + Cloudflare Access (pendiente de cuenta)

Hoy no hay cuenta de Cloudflare: el iniciador muestra «Publicar en Internet» deshabilitado y explica qué falta
(`python -m lanzador.tunel estado`). Cuando exista la cuenta:

1. Agregar un dominio a Cloudflare (por ejemplo, `tudominio.cl`).
2. Iniciar sesión en este equipo: `cloudflared tunnel login`.
3. Crear el túnel: `cloudflared tunnel create viqu`. Anotar el ID y la ruta del `.json` en `credenciales.json`:
   ```json
   "publicacion": {"dominio": "viqu.tudominio.cl", "tunel_id": "…", "credenciales_tunel": "C:/Users/…/.cloudflared/….json",
                   "access_configurado": true, "origenes": ["https://viqu.tudominio.cl"]}
   ```
4. Enrutar el DNS: `cloudflared tunnel route dns viqu viqu.tudominio.cl`.
5. En Cloudflare Zero Trust → Access → Applications, crear una aplicación «self-hosted» para `viqu.tudominio.cl`. La
   política es «Allow» para los correos autorizados (COGRID, SENAPRED, municipio), con código de un solo uso. Si la
   API pública debe quedar abierta a sistemas, se agrega una regla aparte para `/api/datos/*` con «Service Auth» o
   «Bypass», y los límites y claves los controla ViQu.
6. `python -m lanzador.tunel iniciar` (o el interruptor del iniciador).

El túnel rápido `trycloudflare` **no** se usa: publica una URL sin ningún control de acceso.

## 5. Nube (Docker)

- `docker compose up -d postgres` → `docker compose run --rm historia` → `docker compose up -d api`.
- La API publica solo `127.0.0.1:8000` del servidor de la nube. Delante va un proxy HTTPS (Caddy o Nginx) o el mismo
  túnel. PostgreSQL no se publica.
- Las variables `VIQU_DESPLIEGUE=nube` y `EDGE_DB_URL` (con la clave real, no la de ejemplo) se definen en el
  `.env` del servidor. El visualizador muestra «Nube» en la barra de mando.
