#include "Sensores.h"

#include <string.h>

namespace edge {
namespace ld2413 {

static const uint8_t CAB_CMD[4] = {0xFD, 0xFC, 0xFB, 0xFA};
static const uint8_t COLA_CMD[4] = {0x04, 0x03, 0x02, 0x01};
static const uint8_t CAB_DATO[4] = {0xF4, 0xF3, 0xF2, 0xF1};
static const uint8_t COLA_DATO[4] = {0xF8, 0xF7, 0xF6, 0xF5};

size_t comando(uint16_t palabra, const uint8_t* valor, size_t n_valor, uint8_t* s, size_t cap) {
    size_t largo = 4 + 2 + 2 + n_valor + 4;
    if (cap < largo) return 0;
    memcpy(s, CAB_CMD, 4);
    uint16_t datos = (uint16_t)(2 + n_valor);
    s[4] = datos & 0xFF; s[5] = datos >> 8;               // little-endian
    s[6] = palabra & 0xFF; s[7] = palabra >> 8;
    if (n_valor) memcpy(s + 8, valor, n_valor);
    memcpy(s + 8 + n_valor, COLA_CMD, 4);
    return largo;
}

size_t comando_u16(uint16_t palabra, uint16_t valor, uint8_t* s, size_t cap) {
    uint8_t v[2] = {(uint8_t)(valor & 0xFF), (uint8_t)(valor >> 8)};
    return comando(palabra, v, 2, s, cap);
}

// Reporte: 4 cabecera + 2 largo + 4 distancia + 4 cola = 14 B
bool Parser::alimentar(uint8_t b) {
    if (_n < 4) {                                     // sincronizar con la cabecera
        if (b == CAB_DATO[_n]) { _buf[_n++] = b; return false; }
        _n = (b == CAB_DATO[0]) ? 1 : 0;
        if (_n) _buf[0] = b;
        return false;
    }
    _buf[_n++] = b;
    if (_n == 6) {
        // el manual define el largo en little-endian (04 00); su figura de ejemplo lo escribe 00 04: se aceptan ambos
        bool ok = (_buf[4] == 0x04 && _buf[5] == 0x00) || (_buf[4] == 0x00 && _buf[5] == 0x04);
        if (!ok) { _descartados++; _n = 0; }
        return false;
    }
    if (_n < 14) return false;
    _n = 0;
    if (memcmp(_buf + 10, COLA_DATO, 4) != 0) { _descartados++; return false; }
    uint32_t u = (uint32_t)_buf[6] | ((uint32_t)_buf[7] << 8) | ((uint32_t)_buf[8] << 16) | ((uint32_t)_buf[9] << 24);
    float mm;
    memcpy(&mm, &u, 4);                               // float32 IEEE-754 little-endian (ESP32 y x86 son little-endian)
    if (!(mm == mm) || mm < 0 || mm > ALCANCE_MAX_MM * 1.2f) { _descartados++; return false; }
    _mm = mm;
    return true;
}

}  // namespace ld2413

float velocidad_sonido_m_s(float temp_c) { return 331.3f + 0.606f * temp_c; }

float distancia_eco_cm(uint32_t eco_us, float temp_c) {
    return eco_us * velocidad_sonido_m_s(temp_c) / 20000.0f;   // µs·m/s → cm, ida y vuelta (÷2)
}

float humedad_pct(float volts, float v_seco, float v_saturado) {
    if (v_seco == v_saturado) return -1;
    float p = 100.0f * (v_seco - volts) / (v_seco - v_saturado);   // la tensión baja al humedecerse
    if (p < 0) p = 0;
    if (p > 100) p = 100;
    return p;
}

float mediana(float* v, int n) {
    for (int i = 1; i < n; i++) {                    // inserción: n ≤ 16
        float x = v[i];
        int j = i - 1;
        while (j >= 0 && v[j] > x) { v[j + 1] = v[j]; j--; }
        v[j + 1] = x;
    }
    return (n % 2) ? v[n / 2] : 0.5f * (v[n / 2 - 1] + v[n / 2]);
}

}  // namespace edge
