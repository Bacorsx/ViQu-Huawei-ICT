#include "Telemetria.h"

#include <SHA256.h>   // biblioteca Crypto (la misma que usa microReticulum)
#include <string.h>

namespace edge {

static void put16(uint8_t* p, uint16_t v) { p[0] = v >> 8; p[1] = v & 0xFF; }
static void put32(uint8_t* p, uint32_t v) { p[0] = v >> 24; p[1] = (v >> 16) & 0xFF; p[2] = (v >> 8) & 0xFF; p[3] = v & 0xFF; }
static uint16_t get16(const uint8_t* p) { return (uint16_t(p[0]) << 8) | p[1]; }
static uint32_t get32(const uint8_t* p) { return (uint32_t(p[0]) << 24) | (uint32_t(p[1]) << 16) | (uint32_t(p[2]) << 8) | p[3]; }

static void hmac_sha256(const uint8_t* clave, size_t nclave, const uint8_t* datos, size_t n, uint8_t salida[32]) {
    SHA256 h;
    h.resetHMAC(clave, nclave);
    h.update(datos, n);
    h.finalizeHMAC(clave, nclave, salida, 32);
}

void derivar_clave_nodo(const uint8_t maestra[16], uint16_t node_id, uint8_t clave_nodo[16]) {
    uint8_t info[14] = {'e', 'd', 'g', 'e', 'i', 'o', 't', '-', 'n', 'o', 'd', 'o', 0, 0};
    put16(info + 12, node_id);
    uint8_t out[32];
    hmac_sha256(maestra, 16, info, sizeof(info), out);
    memcpy(clave_nodo, out, 16);
}

// Redondeo al entero más cercano con tope; lo negativo queda en 0.
static uint16_t a_u16(float v, float escala, uint16_t tope) {
    float x = v * escala + 0.5f;
    if (x < 0) x = 0;
    if (x > tope) x = tope;
    return uint16_t(x);
}

size_t codificar(const Lectura& l, const uint8_t clave_nodo[16], uint8_t m[LARGO_MENSAJE]) {
    put16(m + 0, l.node_id);
    put32(m + 2, l.seq);
    put32(m + 6, l.timestamp);
    put16(m + 10, l.bateria_mv);
    put16(m + 12, l.distancia_cm);
    put16(m + 14, a_u16(l.lluvia_mm, 10.0f, 0xFFFE));
    put16(m + 16, l.humedad_pct < 0 ? SIN_DATO : a_u16(l.humedad_pct, 10.0f, 1000));
    put16(m + 18, l.flags);
    uint8_t mac[32];
    hmac_sha256(clave_nodo, 16, m, LARGO_CUERPO, mac);
    memcpy(m + LARGO_CUERPO, mac, LARGO_MAC);
    return LARGO_MENSAJE;
}

bool decodificar(const uint8_t* m, size_t n, const uint8_t clave_nodo[16], Lectura& l) {
    if (n != LARGO_MENSAJE) return false;
    uint8_t mac[32];
    hmac_sha256(clave_nodo, 16, m, LARGO_CUERPO, mac);
    uint8_t dif = 0;
    for (size_t i = 0; i < LARGO_MAC; i++) dif |= mac[i] ^ m[LARGO_CUERPO + i];   // tiempo constante
    if (dif) return false;
    l.node_id = get16(m + 0);
    l.seq = get32(m + 2);
    l.timestamp = get32(m + 6);
    l.bateria_mv = get16(m + 10);
    l.distancia_cm = get16(m + 12);
    l.lluvia_mm = get16(m + 14) / 10.0f;
    uint16_t h = get16(m + 16);
    l.humedad_pct = h == SIN_DATO ? -1 : h / 10.0f;
    l.flags = get16(m + 18);
    return true;
}

uint32_t seq_de(const uint8_t* m) { return get32(m + 2); }

}  // namespace edge
