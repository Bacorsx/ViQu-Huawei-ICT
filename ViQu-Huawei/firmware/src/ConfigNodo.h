// Configuración del nodo. En el T-Beam los valores vienen de las build_flags de
// platformio.ini; en el PC, del archivo nodo.cfg que lee main_native.cpp.
#pragma once

#include <stdint.h>
#include <string>

namespace edge {

enum Rol : uint8_t { ROL_SENSOR = 1, ROL_REPETIDOR = 2 };

struct ConfigNodo {
    uint16_t node_id = 1;
    Rol rol = ROL_SENSOR;
    uint16_t altura_sensor_cm = 300;       // altura del sensor de nivel (radar) sobre el lecho

    uint32_t intervalo_normal_s = 300;     // 5 min
    uint32_t intervalo_rapido_s = 60;      // modo rápido cuando el nivel cambia
    uint32_t duracion_rapido_s = 1800;     // se mantiene 30 min tras el último cambio
    float    umbral_adaptativo_cm = 4.0f;  // cambio de la mediana que activa el modo rápido
    float    lluvia_rapido_mm = 0.2f;      // lluvia en el intervalo que activa el modo rápido (diagnóstico: el
                                           // pluviómetro también acelera el muestreo); 0,2 mm = un pulso
    uint16_t bateria_baja_mv = 3100;       // LiFePO4 1S (3,2 V nominal): bajo ~3,1 V queda < 10 % de carga

    float    vib_amarillo_um_s = 40.0f;    // geófono: FLAG_VIB_AMARILLO y modo rápido (config.VIBRACION)
    float    vib_rojo_um_s = 250.0f;       // geófono: FLAG_VIB_ROJO

    uint32_t latido_repetidor_s = 900;     // estado del repetidor cada 15 min
    uint32_t anuncio_cada_s = 6 * 3600;    // anuncio Reticulum del propio nodo
    uint32_t espera_ruta_ms = 4000;        // espera máxima de respuesta a la solicitud de ruta
    uint32_t ventana_tx_ms = 300;          // tiempo despierto tras enviar (vaciar la cola)
    uint8_t  max_envios_por_ciclo = 6;
    uint32_t espera_max_tx_ms = 2000;      // espera aleatoria antes de transmitir (dos sensores que despiertan juntos)
    uint8_t  reintentos_criticos = 3;      // tramas con cable cortado o geófono rojo: con prueba de entrega
    uint32_t espera_prueba_ms = 8000;      // tiempo máximo para la prueba de entrega del gateway (2 saltos en SF10)
    uint8_t  reserva_seq = 16;             // el seq se reserva de a 16 en la flash (docs/TRAMA.md §4)
    uint32_t hora_vieja_s = 48 * 3600;     // sin confirmar con GPS por más de esto: FLAG_HORA_VIEJA

    std::string app = "edgeiot";
    std::string hash_gateway_hex;          // destino edgeiot.telemetria del gateway (fijado; vacío = TOFU)
    uint8_t clave_nodo[16] = {0};          // clave HMAC propia del nodo
};

}  // namespace edge
