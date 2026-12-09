// Funciones de los sensores sin dependencias de Arduino: las usan HalEsp32 (T-Beam) y HalSim (PC), y se prueban en
// el PC (firmware/pruebas/prueba_sensores.cpp). Hardware y conexiones: docs/HARDWARE.md.
#pragma once

#include <stddef.h>
#include <stdint.h>

namespace edge {

// --- Radar HLK-LD2413 (24 GHz FMCW), protocolo del manual de usuario V1.0 de Hi-Link (§5) --------------------------
// UART 115200 8N1, 3,3 V, little-endian.
//   Reporte de distancia:  F4 F3 F2 F1 | largo (2 B) = 4 | distancia (float32, mm) | F8 F7 F6 F5
//   Comando:               FD FC FB FA | largo (2 B) | palabra (2 B) [+ valor] | 04 03 02 01
//   ACK:                   FD FC FB FA | largo (2 B) | palabra | 0x0100 (2 B) | estado (2 B, 0 = éxito) [+ datos] | 04 03 02 01
// Alcance 0,15–10 m (10,5 m sobre agua abierta), ±3 mm, haz ±12°. Distancia 0 = sin calibrar el umbral (§9.5).
namespace ld2413 {
static const uint16_t CMD_VERSION = 0x0000;
static const uint16_t CMD_HABILITAR_CONFIG = 0x00FF;   // valor 0x0001; obligatorio antes de cualquier otro comando
static const uint16_t CMD_TERMINAR_CONFIG = 0x00FE;
static const uint16_t CMD_LEER_PERIODO = 0x0070;
static const uint16_t CMD_PERIODO = 0x0071;           // valor: ms (50–1000), por defecto 160
static const uint16_t CMD_ACTUALIZAR_UMBRAL = 0x0072; // calibración del ruido de fondo (con el radomo puesto)
static const uint16_t CMD_DISTANCIA_MIN = 0x0074;     // valor: mm (150–10500), por defecto 250
static const uint16_t CMD_DISTANCIA_MAX = 0x0075;     // valor: mm (150–10500), por defecto 7500
static const float    ALCANCE_MIN_MM = 150.0f;
static const float    ALCANCE_MAX_MM = 10500.0f;

// Arma una trama de comando. Devuelve el largo (12 + n_valor) o 0 si `salida` es chica.
size_t comando(uint16_t palabra, const uint8_t* valor, size_t n_valor, uint8_t* salida, size_t capacidad);
size_t comando_u16(uint16_t palabra, uint16_t valor, uint8_t* salida, size_t capacidad);

// Lee el flujo del UART byte a byte y reconoce los reportes de distancia (los ACK y el ruido se descartan).
class Parser {
public:
    // Devuelve true cuando completa un reporte válido; la distancia queda en distancia_mm().
    bool alimentar(uint8_t b);
    float distancia_mm() const { return _mm; }
    uint32_t descartados() const { return _descartados; }
    void reiniciar() { _n = 0; }
private:
    uint8_t _buf[14];
    size_t _n = 0;
    float _mm = -1;
    uint32_t _descartados = 0;
};
}  // namespace ld2413

// --- JSN-SR04T (ultrasónico de respaldo) con compensación térmica por DS18B20 ----------------------------------------
// v = 331,3 + 0,606·T m/s. Sin compensar, 15 °C de oscilación diaria mueven ~2,6 % la distancia (8 cm a 3 m).
float velocidad_sonido_m_s(float temp_c);
float distancia_eco_cm(uint32_t eco_us, float temp_c);   // ida y vuelta → distancia

// --- SEN0193 (humedad capacitiva) por el ADS1115 --------------------------------------------------------------------
// Calibración por sitio (diagnóstico p. 7, picoSMMS): tensión en suelo seco y en suelo saturado; lineal entre ambas.
float humedad_pct(float volts, float v_seco, float v_saturado);

// --- Utilidades -----------------------------------------------------------------------------------------------------
float mediana(float* v, int n);          // ordena v en el lugar; n ≥ 1

}  // namespace edge
