// Pruebas de lib/sensores en el PC: parser y comandos del HLK-LD2413 (ejemplos del manual V1.0 de Hi-Link),
// compensación térmica del JSN-SR04T, calibración del SEN0193 y mediana.
#include "sensores/Sensores.h"

#include <cmath>
#include <cstdio>
#include <cstring>

static int fallas = 0;
#define VERIFICAR(c) do { if (!(c)) { std::printf("FALLA %s:%d %s\n", __FILE__, __LINE__, #c); fallas++; } } while (0)

int main() {
    using namespace edge;
    // Ejemplo del manual (§5.3): distancia FD 3B FE 44 → 2033,87 mm. Con basura antes y un reporte cortado en medio.
    const uint8_t flujo[] = {0x00, 0xF4, 0x13, 0xF4, 0xF3, 0xF2, 0xF1, 0x04, 0x00, 0xFD, 0x3B, 0xFE, 0x44,
                             0xF8, 0xF7, 0xF6, 0xF5,
                             0xF4, 0xF3, 0xF2, 0xF1, 0x00, 0x04, 0x00, 0x00, 0x7A, 0x44, 0xF8, 0xF7, 0xF6, 0xF5,  // 1000 mm, largo 00 04
                             0xF4, 0xF3, 0xF2, 0xF1, 0x04, 0x00, 0x00, 0x00, 0x7A, 0x44, 0x00, 0x00, 0x00, 0x00}; // cola mala
    ld2413::Parser p;
    float vistos[4]; int n = 0;
    for (uint8_t b : flujo) if (p.alimentar(b)) vistos[n++] = p.distancia_mm();
    VERIFICAR(n == 2);
    VERIFICAR(std::fabs(vistos[0] - 2033.87f) < 0.01f);
    VERIFICAR(vistos[1] == 1000.0f);
    VERIFICAR(p.descartados() == 1);

    // Comandos del manual (§5.2): habilitar configuración, distancia mínima de 200 mm, período de 500 ms
    uint8_t c[16];
    const uint8_t hab[] = {0xFD, 0xFC, 0xFB, 0xFA, 0x04, 0x00, 0xFF, 0x00, 0x01, 0x00, 0x04, 0x03, 0x02, 0x01};
    VERIFICAR(ld2413::comando_u16(ld2413::CMD_HABILITAR_CONFIG, 0x0001, c, sizeof(c)) == sizeof(hab) && !memcmp(c, hab, sizeof(hab)));
    const uint8_t dmin[] = {0xFD, 0xFC, 0xFB, 0xFA, 0x04, 0x00, 0x74, 0x00, 0xC8, 0x00, 0x04, 0x03, 0x02, 0x01};
    VERIFICAR(ld2413::comando_u16(ld2413::CMD_DISTANCIA_MIN, 200, c, sizeof(c)) == sizeof(dmin) && !memcmp(c, dmin, sizeof(dmin)));
    const uint8_t per[] = {0xFD, 0xFC, 0xFB, 0xFA, 0x04, 0x00, 0x71, 0x00, 0xF4, 0x01, 0x04, 0x03, 0x02, 0x01};
    VERIFICAR(ld2413::comando_u16(ld2413::CMD_PERIODO, 500, c, sizeof(c)) == sizeof(per) && !memcmp(c, per, sizeof(per)));
    const uint8_t fin[] = {0xFD, 0xFC, 0xFB, 0xFA, 0x02, 0x00, 0xFE, 0x00, 0x04, 0x03, 0x02, 0x01};
    VERIFICAR(ld2413::comando(ld2413::CMD_TERMINAR_CONFIG, nullptr, 0, c, sizeof(c)) == sizeof(fin) && !memcmp(c, fin, sizeof(fin)));
    VERIFICAR(ld2413::comando(ld2413::CMD_TERMINAR_CONFIG, nullptr, 0, c, 4) == 0);

    // JSN-SR04T: 17 400 µs a 20 °C ≈ 300 cm; a 35 °C la misma lectura es ~7,5 cm más larga
    VERIFICAR(std::fabs(distancia_eco_cm(17400, 20.0f) - 298.8f) < 0.2f);
    VERIFICAR(distancia_eco_cm(17400, 35.0f) - distancia_eco_cm(17400, 20.0f) > 7.0f);

    // SEN0193: lineal entre seco (2,8 V) y saturado (1,2 V), recortada a 0–100 %
    VERIFICAR(std::fabs(humedad_pct(2.0f, 2.8f, 1.2f) - 50.0f) < 0.01f);
    VERIFICAR(humedad_pct(3.0f, 2.8f, 1.2f) == 0.0f && humedad_pct(1.0f, 2.8f, 1.2f) == 100.0f);

    float m[5] = {5, 1, 9, 3, 7};
    VERIFICAR(mediana(m, 5) == 5.0f);
    float m2[4] = {4, 1, 3, 2};
    VERIFICAR(mediana(m2, 4) == 2.5f);

    std::printf(fallas ? "FALLA (%d)\n" : "OK\n", fallas);
    return fallas ? 1 : 0;
}
