# ViQu en Huawei Cloud con presupuesto cero (competencia Huawei ICT 2026–2027)

Guía para correr el prototipo en Huawei Cloud **sin fondos propios**. El tema 1 de la línea Innovation («Creating
Innovative AI Applications Powered by Huawei Cloud») pide desarrollar con **CodeArts** y su agente de código, usar
**RDS** y **Redis** y desplegar en Huawei Cloud. Esta guía dice qué se monta, en qué orden y cómo no gastar.

Lo fuerte de ViQu no cambia en la nube:
- la **capa crítica del gateway decide el semáforo** sin nube (reglas + Kalman, < 1 ms);
- la nube **no puede poner un estado**: solo baja parámetros validados (variables del sitio, isoterma);
- si la nube se cae, el gateway sigue alertando y guarda para reenviar.

> Los pasos en la consola (crear la cuenta, aceptar condiciones, pagar, crear claves) los hace el equipo. Ninguna clave
> va a git: todas van en `.env` del servidor o en variables de entorno del gateway.

## 1. Qué corre dónde

```
nodos LoRa ─RNS─► gateway (Orange Pi AIpro · Ascend)  ── decide el semáforo, sin nube
                    │  ├─ HTTPS mTLS ─────────────────────────► ECS: central (docker compose: api + visualizador)
                    │  │                                            ├─ RDS for PostgreSQL  (Bronze/Silver/Gold)
                    │  │                                            ├─ DCS for Redis       (estado en vivo, caché de fuentes)
                    │  │                                            └─ OBS                 (respaldo Bronze y modelos)
                    │  └─ MQTT TLS ───────────────────────────► IoTDA (copia de estados + sombra con la config del sitio)
                    └─ modelo de borde MindSpore Lite ◄────────── ModelArts (entrena con MindSpore → borde.mindir)
```

| Servicio | Uso en ViQu | Archivo | Si no está |
|---|---|---|---|
| **ECS** (Ubuntu, 2 vCPU / 4 GB) | Central: API + visualizador con Docker | `docker-compose.yml` + `docker-compose.huawei.yml` | PC local |
| **RDS for PostgreSQL** | Base Medallón | `VIQU_DB_URL` → `EDGE_DB_URL` | contenedor `postgres` |
| **DCS for Redis** | Estado del gateway y caché de fuentes compartidos entre procesos | `comun/cache.py`, `VIQU_REDIS_URL` | archivos en `datos/` |
| **IoTDA** | Copia de estados; **sombra del dispositivo** para cambiar las variables del sitio a distancia | `gateway/huawei_iotda.py` | no se usa |
| **OBS** | Respaldo de `datos/bronze/` y de `modelos/` | `obsutil` | disco local |
| **ModelArts** | Entrenamiento del modelo de borde con MindSpore | `docs/MODELARTS.md` | CPU local |
| **CodeArts** | Requisitos, código con el agente, build, revisión, despliegue (§6) | — | GitHub |
| **SWR** (opcional) | Imagen Docker de la central | `Dockerfile` | build en el ECS |

## 2. Cómo no gastar (presupuesto cero)

1. **Pedir recursos antes de crear nada.** Consultar a la **Huawei ICT Academy de INACAP** (instructor del equipo) y
   a la organización de la competencia por cupones o créditos de Huawei Cloud para equipos inscritos. Revisar también
   el **Free Tier** y las pruebas gratuitas vigentes de la cuenta (cambian: verificar en la página de Huawei Cloud de la
   región). *No asumir créditos que no estén confirmados por escrito.*
2. **Alerta de presupuesto** en *Billing Center → Budgets*: aviso al 50 % y al 80 % de lo disponible.
3. **Todo en pago por uso y en una sola región** (LA-Santiago): nada mensual ni anual.
4. **Encender solo para trabajar y para la demo.** Detener el ECS al terminar. RDS y DCS cobran mientras existan:
   crear la base y Redis la semana de la grabación y de la final, sacar respaldo a OBS y **eliminarlos** después.
5. **Lo más chico que exista:** RDS de un nodo (sin réplica) y la menor clase; DCS de un nodo y la menor memoria; ECS
   de uso general pequeño; IP elástica con cobro por tráfico; disco de sistema mínimo.
6. **Entre demos**, la central corre en el PC del equipo (o en el ECS con el contenedor `postgres`): el mismo código,
   sin RDS ni Redis. Solo cambian dos variables de `.env`.
7. **Calculadora de precios de Huawei Cloud** antes de crear cada recurso: anotar el costo por hora en
   `docs/COSTOS.md` (no se inventan precios aquí).

## 3. Paso a paso (consola de Huawei Cloud, región LA-Santiago)

### 3.1 Red
1. **VPC** con una subred privada. Todo (ECS, RDS, DCS) en la misma VPC: la base y Redis **sin IP pública**.
2. **Grupo de seguridad** del ECS: entrada 22 (SSH) solo desde la IP del equipo y 443 (o el túnel) para la demo. RDS
   (5432) y DCS (6379) aceptan solo desde el grupo del ECS.

### 3.2 Central en el ECS
Recomendado (sin Docker, con la historia procesada y el modelo ya entrenado del paquete, en 5–10 min):
```bash
git clone <repositorio> viqu && cd viqu
sudo ./huawei_cloud/desplegar_ecs.sh --https            # + --gateways <ip-publica> con gateways reales
sudo huawei_cloud/viqu.sh estado
```
Opciones (RDS, DCS, sitio), operación diaria, datos nuevos y sitios nuevos: `../huawei_cloud/LEEME.md`.

Alternativa con Docker (genera la historia desde las fuentes, ~25 min):
```bash
sudo apt-get update && sudo apt-get install -y docker.io docker-compose-v2 git
cd viqu/ViQu-Huawei && cp .env.ejemplo .env      # y completar las claves
docker compose build
```
Sin RDS (más barato): `docker compose up -d postgres`, luego `docker compose run --rm historia` y `docker compose up -d api`.

### 3.3 RDS for PostgreSQL
1. Crear la instancia en la misma VPC y subred, un nodo, la menor clase; base `viqu` y un usuario propio.
2. En `.env`: `VIQU_DB_URL=postgresql://<usuario>:<clave>@<ip-privada-rds>:5432/viqu`.
3. ```bash
   docker compose -f docker-compose.yml -f docker-compose.huawei.yml run --rm historia
   docker compose -f docker-compose.yml -f docker-compose.huawei.yml up -d api
   ```
   (`docker-compose.huawei.yml` usa `!reset`: Docker Compose 2.24 o más nuevo.)
4. Comprobar: `curl -s 127.0.0.1:8000/salud` debe mostrar el motor PostgreSQL y las tablas.

### 3.4 DCS for Redis
1. Instancia de un nodo, la menor memoria, misma VPC; anotar IP privada y clave.
2. En `.env`: `VIQU_REDIS_URL=redis://:<clave>@<ip-privada-dcs>:6379/0` y reiniciar la API.
3. Comprobar: `/salud` → `"cache": {"redis": true, ...}`. Si Redis falla, ViQu sigue con archivos (no se cae).

Qué guarda: la instantánea del gateway (`viqu:estado_borde`, vence a los 5 min) y las consultas a fuentes externas
(`viqu:fuente:*`). Con eso, varios procesos de la API (o un reinicio) ven el mismo estado.

### 3.5 IoTDA (copia de estados y configuración a distancia)
1. Instancia de IoTDA (la estándar o la de prueba que ofrezca la cuenta).
2. **Producto** con un servicio `ViQuEstado` y estas propiedades:
   - subida (del gateway): `node_id`, `estado`, `nivel_kf`, `subida_15min`, `lluvia_1h`, `vib_nivel`, `confirmado`,
     `prob_flujo_regional`, `sin_senal`, `pronostico_rojo`, `pronostico_horizonte_min`;
   - bajada (escribibles): `sitio` (objeto) e `isoterma` (objeto).
3. **Dispositivo** para el gateway. Autenticación recomendada: **certificado X.509** (subir el certificado de la CA del
   proyecto a IoTDA); si no, secreto. *Verificar en la guía de IoTDA el formato de `client_id` para X.509.*
4. En el gateway (nunca en git):
   ```bash
   export VIQU_IOTDA_HOST=<dominio-mqtt-de-la-instancia> VIQU_IOTDA_DEVICE=<device_id>
   export VIQU_IOTDA_CERT=/ruta/gateway.crt VIQU_IOTDA_CERT_CLAVE=/ruta/gateway.key   # o VIQU_IOTDA_SECRET=...
   pip install -r requirements-huawei.txt
   ```
5. **Cambiar las variables del sitio desde la nube:** en IoTDA, *Dispositivo → Sombra → Propiedades deseadas* (o la
   API «properties set»), poner `sitio` con el contenido completo de un `sitios/<id>.json`. El gateway lo valida igual
   que `python -m comun.sitio --validar` y lo aplica al vuelo; responde `result_code 0` (aplicado) o `1` (rechazado,
   con el motivo). Cualquier otra propiedad (por ejemplo, un `estado`) se rechaza. Detalle: `docs/MANUAL_SITIOS.md` §5.
   Al reconectarse, el gateway pide su sombra y aplica lo deseado que haya quedado pendiente.

### 3.6 OBS y ModelArts
- **OBS:** un bucket privado; respaldar con `obsutil sync datos/bronze obs://<bucket>/bronze` y lo mismo con `modelos/`.
- **ModelArts:** entrenar el modelo de borde con MindSpore según `docs/MODELARTS.md` y bajar `borde.mindir` al gateway.

## 4. Lista de encendido para la demo (y de apagado después)

| Antes de la demo | Después |
|---|---|
| Encender ECS; crear o reanudar RDS y DCS | Respaldar la base a OBS (`pg_dump`) |
| `/salud`: PostgreSQL, tablas, `redis: true`, sitio | Eliminar RDS y DCS si no hay otra demo cerca |
| Gateway conectado a IoTDA (dispositivo «en línea») | Detener el ECS |
| Probar un cambio de sitio por la sombra y su rechazo | Revisar el gasto en Billing Center |

## 5. Seguridad

- Base y Redis solo con IP privada; API detrás de HTTPS o de un túnel; recepción de gateways con mTLS 1.3.
- Claves en `.env` del ECS y en variables del gateway; opcional: guardarlas en **DEW (CSMS)** y leerlas al arrancar.
- IoTDA con X.509 por dispositivo; la sombra solo acepta `sitio` e `isoterma`, validados.

## 6. CodeArts en el ciclo de desarrollo (lo pide el tema 1)

El formulario pregunta cómo se usó Huawei Cloud en **análisis de requisitos, generación de código, build, solución de
problemas y despliegue**. Usarlo de verdad y guardar evidencia (capturas, enlaces, historial):

| Etapa | Qué hacer en CodeArts | Evidencia |
|---|---|---|
| Requisitos | Cargar los requisitos de `docs/ingenieria/01_REQUISITOS.md` como historias en CodeArts Req; pedir al agente que detecte vacíos | captura del tablero |
| Código | Usar el agente de código para tareas acotadas con pruebas (por ejemplo, un tipo de fenómeno nuevo en `comun/sitio.py` con su prueba) | diff + prueba que pasa |
| Build | CodeArts Pipeline: `pytest`, `tsc`, build del frontend y de la imagen Docker (a SWR) | registro del pipeline |
| Revisión | CodeArts Check sobre el repositorio | informe |
| Solución de problemas | Pedir al agente el diagnóstico de una falla real del pipeline y documentar la corrección | conversación + commit |
| Despliegue | CodeArts Deploy al ECS (`docker compose ... up -d api`) | registro del despliegue |

**No declarar en el formulario ni en la presentación un uso que no se hizo.** Si una etapa queda pendiente, decirlo
como plan.

## 7. Límites

- Los precios, cupones y el Free Tier cambian: verificar antes de crear cada recurso.
- La región LA-Santiago puede no ofrecer todos los servicios o tamaños (por ejemplo, algunas especificaciones de
  ModelArts): si falta uno, usar la región más cercana que lo tenga solo para ese servicio.
- `docker-compose.huawei.yml` no se probó en este PC (no hay Docker): probar en el ECS antes de la demo.
