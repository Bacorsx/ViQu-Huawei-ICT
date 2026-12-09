# ViQu-Huawei en Huawei Cloud: instalar, operar y adaptar

Esta carpeta convierte un clon del repositorio en la **central de ViQu-Huawei funcionando en un ECS** (Elastic Cloud
Server) de Huawei Cloud: API, visualizador, base con la historia procesada y modelo ya entrenado. Queda como servicio
que arranca sola al reiniciar.

Desde el mismo servidor se puede:
- **agregar datos de entrenamiento** y reentrenar;
- **adaptar ViQu a otro lugar** (otro clima, otra quebrada) sin programar;
- respaldar en OBS y actualizar.

Sirve igual en cualquier servidor Linux con systemd (Ubuntu 22.04 o más nuevo, Debian, EulerOS o Huawei Cloud EulerOS).

| Archivo | Para qué |
|---|---|
| `desplegar_ecs.sh` | Instalación completa en un comando, que se puede repetir sin riesgo |
| `viqu.sh` | Operación diaria: estado, sitios, datos, reentrenar, simular, usuarios, respaldo, actualizar |
| `certificados.sh` | CA propia y certificados mTLS de la central y de cada gateway |
| `servicios/` | Servicios systemd (API, recepción de gateways, procesamiento) y nginx |
| `viqu.env.ejemplo` | Variables de los servicios (queda en `/etc/viqu-huawei/viqu.env`, fuera del repositorio) |

## 1. Qué corre dónde

```
 Terreno (quebrada)                          Huawei Cloud, región LA-Santiago (pago por uso)
 sensores ─LoRa─► repetidor ─► gateway ──mTLS 8443──►  ECS: viqu-huawei-gateways ─► PostgreSQL (local o RDS)
                               │  capa crítica              viqu-huawei-vivo  (Silver/Gold + predicción c/5 min)
                               │  modelo de borde           viqu-huawei-api   (127.0.0.1:8000) ◄─ nginx 443 ◄─ COGRID
                               └──MQTT TLS 8883──►   IoTDA (copia de estados; sombra → cambio de sitio a distancia)
                                                      OBS (respaldos) · ModelArts (entrenar el modelo de borde)
```

El gateway **alerta solo**, sin la nube: la central es para mirar, analizar y reentrenar. El ECS no recibe nada
del gateway sin un certificado de la CA del proyecto.

## 2. Instalar en un ECS

**En la consola de Huawei Cloud** (detalle y cómo no gastar: `ViQu-Huawei/docs/HUAWEI_CLOUD.md`):

1. **VPC** con una subred.
2. **ECS** de pago por uso con Ubuntu 24.04 (o 22.04) y 2 vCPU / 4 GB (por ejemplo, la familia s6 o t6). Con 2 GB
   la app corre, pero reentrenar necesita 4 GB. Disco de 40 GB.
3. **EIP** (IP pública) para entrar por SSH.
4. **Grupo de seguridad**:
   - 22 solo desde la IP del equipo;
   - 443 si se usa `--https`;
   - 8443 solo si hay gateways reales.

   Nada más: la base y la API escuchan solo dentro del ECS.

**En el ECS** (por SSH):

```bash
git clone <url-del-repositorio> viqu && cd viqu
sudo ./huawei_cloud/desplegar_ecs.sh --https
```

Tarda de 5 a 10 minutos. Deja:
- Python, las librerías y PostgreSQL;
- la historia procesada (149 567 filas de entrenamiento) y el modelo **ya entrenado**: no se entrena nada al instalar;
- un usuario por rol con clave al azar, en `ViQu-Huawei/datos/claves_iniciales.txt` (cópialas y borra el archivo);
- los servicios activos;
- la comprobación de `/salud`.

### Opciones de instalación

| Opción | Qué agrega |
|---|---|
| (ninguna) | Solo 127.0.0.1. Se entra con un túnel: `ssh -L 8000:127.0.0.1:8000 root@<eip>` y luego http://127.0.0.1:8000 |
| `--https [ip-o-dominio]` | nginx en 443 con certificado propio (el navegador avisa; con dominio, reemplázalo por uno de Let's Encrypt) |
| `--gateways <ip-o-dominio>` | CA del proyecto, certificado de la central, recepción mTLS en 8443 y procesamiento cada 5 min |
| `--rds "postgresql://u:clave@<ip-privada>:5432/viqu_huawei"` | Usa RDS for PostgreSQL en vez de la base local (crea también `viqu_huawei_prueba`) |
| `--redis "redis://:clave@<ip-privada>:6379/0"` | Caché compartida en DCS for Redis |
| `--sitio <id>` | Sitio activo (por omisión `santa-gracia`) |

## 3. Operación diaria (`viqu.sh`)

```bash
sudo huawei_cloud/viqu.sh estado           # servicios, /salud, sitio activo y si el modelo está al día
sudo huawei_cloud/viqu.sh registros api    # últimas líneas (api, gateways o vivo)
sudo huawei_cloud/viqu.sh simular tormenta # corrida en vivo simulada para la demo; «simular detener»
sudo huawei_cloud/viqu.sh usuarios lista
sudo huawei_cloud/viqu.sh respaldo obs://<bucket>/viqu   # base + modelos + sitios (local y en OBS con obsutil)
sudo huawei_cloud/viqu.sh actualizar       # git pull + librerías + migraciones + reinicio
sudo huawei_cloud/viqu.sh pruebas          # batería de pruebas, en la base _prueba
```

## 4. Agregar datos de entrenamiento

El modelo central (XGBoost + SHAP, 4 horizontes) y el de borde (MLP de 1216 parámetros) se entrenan con la historia
de la base. Cuando la base cambia, `estado` lo avisa («modelo DESACTUALIZADO»).

| Paso | Comando |
|---|---|
| Ver qué hay | `sudo huawei_cloud/viqu.sh datos estado` |
| Lluvia de CEAZA-Met (todas las estaciones de la Región de Coquimbo, reanudable) | `sudo huawei_cloud/viqu.sh datos ceaza` |
| Caudal y altura de la DGA (xlsx o csv bajados de BNA Consultas, cualquier región) | `sudo huawei_cloud/viqu.sh datos dga archivo.xlsx` |
| Reentrenar (solo si hay datos nuevos; respalda antes el modelo vigente) | `sudo huawei_cloud/viqu.sh reentrenar` |
| Modelo de borde con MindSpore en ModelArts | `ViQu-Huawei/docs/MODELARTS.md`; el `borde.mindir` resultante va a `datos/modelos/borde/` |

`reentrenar` corre la historia completa: unos 25 minutos y 4 GB de RAM. El modelo anterior queda en
`datos/modelos.antes-<fecha>`. Los gateways bajan el modelo de borde nuevo de `GET /api/v1/borde`.

## 5. Adaptar a otro lugar

Lo que cambia de un lugar a otro se **configura**, no se programa (`ViQu-Huawei/docs/MANUAL_SITIOS.md`). Cada sitio
es un archivo `sitios/<id>.json` con cuatro cosas:
- el **tipo de fenómeno**: pluvial, nival, glaciar o volcánico. Decide qué evidencia confirma un rojo;
- el **umbral regional** de lluvia;
- la **isoterma**;
- la **celeridad** y los **umbrales** del semáforo.

```bash
sudo huawei_cloud/viqu.sh sitio nuevo quebrada-x         # copia la plantilla
sudo nano ViQu-Huawei/sitios/quebrada-x.json             # tipo_fenomeno, umbral_regional, isoterma, alerta
sudo huawei_cloud/viqu.sh sitio validar quebrada-x
sudo huawei_cloud/viqu.sh sitio activar quebrada-x       # valida, lo deja en viqu.env y reinicia
sudo huawei_cloud/viqu.sh sitio umbrales --nodo 3 --seccion seccion.csv --cota-dano 112.4 --escribir
```

El último comando reemplaza los umbrales de referencia por los de la sección medida del cauce.

En los gateways de terreno, el mismo archivo se envía por la **sombra del dispositivo en IoTDA** (propiedad `sitio`).
El gateway lo valida igual, lo aplica o lo rechaza con el motivo (`ViQu-Huawei/docs/HUAWEI_CLOUD.md` §3.5).

**Gateways nuevos:**
1. `sudo huawei_cloud/viqu.sh gateway-cert gw02` deja en `/etc/viqu-huawei/pki/gateways/gw02/` el certificado, la
   clave y un `gateway.env` con la URL y la huella de la central.
2. Copia esa carpeta al gateway por scp.

**Sensores nuevos:** se registran en el gateway («Conectar nodo nuevo», `gateway/aprovisionar.py`), que tiene la
clave maestra.

## 6. Correspondencia con lo que dicen la presentación y el formulario

| Lo que decimos | Cómo se muestra en este despliegue | Estado |
|---|---|---|
| Central diseñada para Huawei Cloud, región LA-Santiago, pago por uso | `desplegar_ecs.sh` en un ECS; servicios systemd | Probado en un Ubuntu limpio (ver §8); despliegue en la cuenta de Huawei en diciembre de 2026 |
| RDS for PostgreSQL y DCS for Redis opcionales | `--rds`, `--redis` | Código y opción listos; sin probar en RDS/DCS reales |
| IoTDA: copia de estados y sitio a distancia por la sombra | `gateway/huawei_iotda.py` en el gateway | Pruebas automáticas con mensajes simulados (`pruebas/test_iotda_sombra.py`); falta la instancia IoTDA real |
| Enlace gateway → central con mTLS 1.3 | `--gateways`, `certificados.sh`, servicio en 8443 | Probado en el despliegue de prueba |
| Las reglas de alerta se adaptan por configuración | `viqu.sh sitio nuevo/validar/activar` | Funciona; solo Santa Gracia está configurado y probado |
| Más datos → reentrenar | `viqu.sh datos …` y `viqu.sh reentrenar` | Funciona; la IA de borde aprendió de lluvia de Coquimbo: otro clima necesita sus propios datos |
| Modelo de borde con MindSpore, preparado para Ascend | ModelArts / Orange Pi AIpro (`docs/MODELARTS.md`) | Entrenado con MindSpore en CPU; latencia en Ascend pendiente de la placa |

## 7. Límites (lo que esta carpeta no hace)

- **Posiciones de sensores y red del piloto:** están en `config.py` y `geo/`, todo para Santa Gracia. Otra quebrada
  necesita:
  - recalcular la red con `python -m herramientas.planificar_red`;
  - ajustar `SENSORES_PILOTO`.

  El archivo del sitio cambia las reglas, no el mapa.
- **CEAZA-Met cubre la Región de Coquimbo.** En otra región, la lluvia histórica entra por otra fuente (DGA, DMC) y
  requiere su propio cargador.
- **El nivel del agua de entrenamiento es simulado (TRL 3).** Con datos reales del sitio hay que recalibrar
  (`herramientas/calibrar_perfil.py`) antes de usar el pronóstico para decidir.
- **El certificado de `--https` es propio.** Para una demo pública conviene un dominio con Let's Encrypt
  (`certbot --nginx`).

## 8. Cómo se probó

El 9 de diciembre de 2026 se corrió `desplegar_ecs.sh --https localhost --gateways localhost` en un Ubuntu 26.04
limpio (WSL con systemd, como root, sin PostgreSQL ni nada instalado), a partir de una copia de esta carpeta como si
fuera un clon.

**Instalación**
- Terminó sin errores: la base quedó cargada con 1 088 330 filas en 31 tablas, el modelo quedó copiado, se crearon
  5 usuarios y los 4 servicios quedaron activos.
- Repetirla no cambia nada: lo que ya estaba hecho se conserva.

**Comprobaciones**
- En el servidor, `viqu.sh pruebas` da 293 pruebas pasadas y 1 omitida.
- Por HTTPS, sin sesión:
  - la API responde 401;
  - `/docs` responde 403;
  - `POST /central/bronze` responde 403;
  - la portada responde 200.
- Con la sesión del rol COGRID, la API responde 200.
- En el puerto 8443:
  - sin certificado, la conexión se rechaza;
  - con el certificado de `gw01`, llega a la recepción.
- Sitios: `sitio nuevo`, `sitio validar` y `sitio activar` cambian el sitio activo y reinician los servicios.
- `respaldo` deja la base y los modelos en `/var/backups/viqu-huawei/`.
- `reentrenar` no hace nada cuando no hay datos nuevos.
- `simular tormenta` deja la corrida activa y sana, y `simular detener` la detiene.
- Tras reiniciar el sistema, los servicios vuelven solos.

**Errores que la prueba encontró y quedaron corregidos** (también en la carpeta de desarrollo, con prueba
automática):
- `POST /central/bronze` a través de nginx se aceptaba como si fuera mTLS.
- Una solicitud con la cabecera `Forwarded` se trataba como local.
- `simulacion.control iniciar` lanzado desde la consola se cerraba solo, y al terminar fallaba con
  `UnboundLocalError`.

**No se probó:**
- en una cuenta real de Huawei Cloud (ECS, RDS, DCS, IoTDA, OBS);
- en un ECS ARM (Kunpeng);
- un `reentrenar --forzar` completo, que tarda unos 25 minutos.

## 9. Apagar para no gastar

En la consola: detener el ECS (el disco sigue cobrando poco) o liberarlo junto con la EIP, RDS y DCS después de la
demo. Antes, `sudo huawei_cloud/viqu.sh respaldo obs://<bucket>/viqu`.
