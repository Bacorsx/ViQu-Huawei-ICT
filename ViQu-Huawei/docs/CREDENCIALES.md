# Claves de acceso a fuentes externas

Las claves **nunca se suben a git**. Van en `credenciales.json` (en la carpeta `prototipo_crea/`, ignorado por
`.gitignore`) o en variables de entorno, que tienen prioridad. La app solo muestra si cada clave está puesta y sus 4 últimos
caracteres; nunca el correo ni la clave completa.

## Base de datos (PostgreSQL)

La única base del sistema es PostgreSQL 17, instalado como servicio de Windows `postgresql-17` (puerto 5432, inicio
automático). Su sección en `credenciales.json`:

```json
"postgres": {
  "url": "postgresql://vigia:<clave>@127.0.0.1:5432/red_alerta",
  "url_prueba": "postgresql://vigia:<clave>@127.0.0.1:5432/red_alerta_prueba",
  "superusuario": "postgres",
  "superusuario_clave": "<clave del superusuario, solo para administrar>",
  "servicio": "postgresql-17"
}
```

- `url`: la base de operación (`red_alerta`), con el usuario `vigia` de la app, que no es superusuario.
- `url_prueba`: la usan **siempre** las pruebas (`pruebas/conftest.py`), así nunca tocan la base de operación.
- `EDGE_DB_URL`, si está definida, tiene prioridad sobre `url`.
- Las claves se generaron al azar al instalar. Para cambiar la de `vigia`:
  `ALTER ROLE vigia PASSWORD '…'` (como `postgres`) y actualizar las dos URL.

## Paso a paso (fuentes externas)

1. Crea el archivo desde la plantilla:
   ```bash
   python -m herramientas.descargar_fuentes --crear      # copia credenciales.ejemplo.json → credenciales.json
   ```
2. Ábrelo y pega tus datos:
   ```json
   {
     "dmc": {"usuario": "tu-correo@dominio.cl", "token": "tu-apikey-de-la-dmc"},
     "open_meteo": {"apikey": ""}
   }
   ```
   También sirven las variables de entorno `DMC_USUARIO`, `DMC_TOKEN` y `OPEN_METEO_APIKEY`. En PowerShell:
   `$env:DMC_USUARIO = "tu-correo@dominio.cl"; $env:DMC_TOKEN = "tu-apikey"`.
3. Comprueba la clave y descarga:
   ```bash
   python -m herramientas.descargar_fuentes --probar     # ¿la DMC acepta la clave?
   python -m herramientas.descargar_fuentes              # estaciones DMC de la región y sus datos en las fechas de los eventos
   python -m herramientas.eventos_reales --sin-red       # suma las estaciones DMC a docs/EVENTOS_REALES.md
   ```
   O, con el visor abierto: capa 2 → **Fuentes** → **Descargar ahora** (en modo protegido pide la llave técnica).

## Qué fuente pide clave

| Fuente | ¿Clave? | Dónde se obtiene | Qué hace la app con ella |
|---|---|---|---|
| **DMC**, Dirección Meteorológica de Chile | Sí: `usuario` (tu correo) y `token` (apiKey personal) | https://climatologia.meteochile.gob.cl → "Iniciar sesión" y la sección de Web Services. Si no aparece el registro, pide la clave a la DMC | Estaciones automáticas de la Región de Coquimbo (`getEstacionesRedEma`) y sus datos cada 15 min en los meses de los eventos reales (`getDatosRecientesEma/{código}/{año}/{mes}`): lluvia y temperatura. Las rutas se pueden corregir en `config.FUENTES["dmc"]` |
| **Open-Meteo** | Opcional | https://open-meteo.com (plan comercial) | Sin clave usa el servicio libre. Con `apikey`, el pronóstico (`regional/pronostico.py`) usa el servicio comercial |
| **CEAZA-Met** | No | https://www.ceazamet.cl | Lluvia y temperatura horarias de los eventos reales (`herramientas/eventos_reales.py`) |
| **DGA**, caudales | No tiene descarga con clave | https://snia.mop.gob.cl/BNAConsultas/reportes (Excel, a mano) o por Ley de Transparencia | Pendiente: lector del Excel |
| **CR2** | No | https://explorador.cr2.cl (CSV por estación, a mano) | `python -m herramientas.calibrar_clima --csv` |
| **SERNAGEOMIN**, catastro | No | Servicio ArcGIS REST (no responde desde este equipo) | `catastro()` en `herramientas/eventos_reales.py`, desde otra red |

## Detalles del servicio DMC

- Los datos de un mes vienen cada 15 min con la hora en UTC. La lluvia del minuto (`aguaCaidaDelMinuto`) no alcanza para el
  total con esa frecuencia, así que la serie horaria se arma con el acumulado de 6 h (`aguaCaida6Horas`), repartido en partes
  iguales, y se marca su resolución ("6 h"). Si el registro viene minuto a minuto, se suma la lluvia del minuto.
- Lo descargado queda en `datos/fuentes/dmc/` (caché, no se versiona); el estado, en `datos/fuentes/estado.json`.
- Sin clave o con la clave rechazada, el programa lo dice y termina sin error: la app sigue con CEAZA-Met y ERA5.
- La DMC pide citarla como fuente cuando se publiquen sus datos.
