# Seguridad física del nodo (ESP32-S3): Secure Boot v2 y Flash Encryption

Riesgo que cubre (diagnóstico p. 14, Ley 21.663): un nodo robado en la quebrada al que se le **vuelca la flash** por
el puerto serie. Sin protección, el atacante obtiene la clave del nodo (`CLAVE_NODO`) y puede fabricar tramas
válidas de ese `node_id`, o instalar un firmware propio. Con Flash Encryption la flash solo se lee cifrada, y con
Secure Boot v2 el chip solo arranca firmware firmado con la clave del proyecto.

Lo que ya mitiga el diseño, aunque no se active esto:
- **Clave por nodo** (`docs/TRAMA.md` §4): la clave extraída de un nodo no sirve para los demás, y basta con
  reaprovisionar ese `node_id`.
- **`seq` monotónico**: no se pueden reinyectar tramas viejas capturadas en el aire.
- **Coherencia entre sensores en el gateway** (Etapa 4): un rojo por salto de nivel de un solo nodo, sin geófono,
  cable ni confirmación del vecino, queda como «ROJO sin confirmar».

> **Estado: documentado, no ejecutado.** Quemar los eFuses es **irreversible**: un error deja la placa inutilizable o
> sin posibilidad de reprogramarla. Se hace primero en una placa de prueba, con la versión de ESP-IDF que use el
> proyecto y siguiendo la guía oficial de Espressif (*Secure Boot v2* y *Flash Encryption* para ESP32-S3).

## 1. Requisitos

- El firmware compila hoy con `framework = arduino`, que trae un bootloader ya construido y no permite activar
  Secure Boot. Para producción se usa **Arduino como componente de ESP-IDF** (`framework = arduino, espidf` en
  PlatformIO), que compila el bootloader con la configuración de seguridad.
- `esptool` (incluye `espsecure` y `espefuse`): `pip install esptool`.

## 2. Configuración (`firmware/sdkconfig.defaults` del entorno de producción)

```ini
CONFIG_SECURE_BOOT=y
CONFIG_SECURE_BOOT_V2_ENABLED=y              # RSA-PSS 3072 bits, firma del bootloader y de la aplicación
CONFIG_SECURE_BOOT_SIGNING_KEY="secure_boot_signing_key.pem"
CONFIG_SECURE_FLASH_ENC_ENABLED=y            # AES-XTS-256 con clave generada dentro del chip (nunca sale)
CONFIG_SECURE_FLASH_ENCRYPTION_MODE_RELEASE=y   # en pruebas: _DEVELOPMENT (permite reprogramar con límites)
CONFIG_SECURE_UART_ROM_DL_MODE=y             # modo de descarga seguro: no permite leer la flash por serie
CONFIG_NVS_ENCRYPTION=y                      # cifra la partición NVS (seq, rutas, identidad Reticulum)
```

Además, en el entorno de producción de `platformio.ini`, la `CLAVE_NODO` pasa de *build flag* (queda en el binario)
a la partición NVS cifrada, escrita una sola vez en el aprovisionamiento.

## 3. Procedimiento (una vez por placa)

```bash
espsecure generate_signing_key --version 2 --scheme rsa3072 secure_boot_signing_key.pem   # UNA vez por proyecto
pio run -e produccion_sensor                    # compila bootloader y aplicación firmados
pio run -e produccion_sensor -t upload          # el primer arranque cifra la flash y quema los eFuses
espefuse --port /dev/ttyACM0 summary            # verificar SECURE_BOOT_EN, SPI_BOOT_CRYPT_CNT y DIS_DOWNLOAD_*
```

- La clave de firma (`secure_boot_signing_key.pem`) **nunca** va al repositorio (`firmware/.gitignore`). Se guarda
  cifrada, fuera de línea, con una copia de respaldo. Sin ella no se puede volver a programar ningún nodo.
- Las actualizaciones posteriores se firman con la misma clave. OTA por LoRa no es posible (1,4 MB): la hace un técnico
  en el sitio.

## 4. Lo que no cubre

- El repetidor y el gateway también se roban: el gateway guarda la clave maestra. Va en un recinto cerrado (bocatoma,
  retén o municipio), con el disco cifrado y la clave en una variable de entorno o un archivo de acceso restringido.
- Un atacante con la placa puede destruirla o tapar el sensor. Eso lo detecta el gateway como falla o silencio del
  nodo, y lo mitiga la instalación (jaula, mástil fuera del cauce).
