-- Base única del sistema: PostgreSQL en la central. El gateway de terreno no usa base de datos (Parquet + cola).
-- Tablas fijas (con clave, cargas idempotentes): equipos, tramas recibidas de los gateways y registro de alertas.
-- Las tablas de la analítica (silver_*, gold_serie_5min, gold_predicciones, …) las crea comun/almacen.escribir().

-- Equipos de la red (config.NODOS); 011_postgis.sql agrega la geometría si PostGIS está instalado
CREATE TABLE IF NOT EXISTS nodo (
  node_id          int PRIMARY KEY,
  nombre           text NOT NULL,
  rol              text NOT NULL,             -- sensor | relay | gateway
  quebrada         text,
  lat              double precision,
  lon              double precision,
  altura_sensor_cm int
);

-- Bronze: cada trama aceptada por un gateway (docs/TRAMA.md), decodificada y con sus metadatos de red.
-- Llega por POST /central/bronze (gateway/reenvio.py) o, en simulación, desde el Bronze local del gateway.
CREATE TABLE IF NOT EXISTS bronze_trama (
  gateway      text NOT NULL,
  node_id      int NOT NULL,
  seq          bigint NOT NULL,
  ts           timestamptz NOT NULL,          -- hora del nodo (timestamp de la trama)
  rx           timestamptz NOT NULL,          -- llegada al gateway
  bateria_mv   int,
  distancia_cm int,
  lluvia_mm    real,
  humedad_pct  real,
  flags        int,
  flags_txt    text,
  vib_nivel    smallint,
  rssi_dbm     real,
  snr_db       real,
  saltos       smallint,
  via_node     smallint,
  latencia_s   real,
  proc_ms      real,
  bytes_aire   int,
  payload_hex  text NOT NULL,                 -- los 24 B originales: permiten volver a verificar el MAC
  recibido     timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (node_id, seq)
);
CREATE UNIQUE INDEX IF NOT EXISTS bronze_trama_nodo_ts ON bronze_trama (node_id, ts);   -- clave compuesta del diagnóstico
CREATE INDEX IF NOT EXISTS bronze_trama_ts ON bronze_trama USING brin (ts);

-- Registro de alertas del operador, encadenado con HMAC (comun/auditoria.py): solo entra si la cadena verifica
CREATE TABLE IF NOT EXISTS gold_alerta (
  gateway     text NOT NULL,
  hmac        text NOT NULL,
  hmac_prev   text NOT NULL,
  node_id     int NOT NULL,
  ts          timestamptz NOT NULL,
  estado      text NOT NULL,
  cambio      text,
  confirmado  boolean,
  mensaje     text,
  registro    jsonb NOT NULL,                 -- la línea completa: con ella se vuelve a verificar la cadena
  PRIMARY KEY (gateway, hmac)
);
CREATE INDEX IF NOT EXISTS gold_alerta_ts ON gold_alerta (ts);
