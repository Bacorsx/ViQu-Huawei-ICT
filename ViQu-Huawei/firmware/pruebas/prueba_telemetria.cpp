// Genera un mensaje con valores fijos y lo imprime en hex, para comparar con
// comun/telemetria.py (prueba de compatibilidad firmware ↔ gateway).
#include "telemetria/Telemetria.h"

#include <cstdio>

int main() {
    uint8_t maestra[16];
    for (int i = 0; i < 16; i++) maestra[i] = (uint8_t)i;
    uint8_t clave[16];
    edge::derivar_clave_nodo(maestra, 1, clave);

    edge::Lectura l;
    l.node_id = 1; l.seq = 42; l.timestamp = 1789732800; l.bateria_mv = 4012;
    l.distancia_cm = 224; l.lluvia_mm = 1.4f; l.humedad_pct = 31.5f;
    l.flags = edge::FLAG_MODO_RAPIDO | edge::FLAG_VIB_AMARILLO;
    uint8_t m[edge::LARGO_MENSAJE];
    edge::codificar(l, clave, m);
    for (size_t i = 0; i < 16; i++) std::printf("%02x", clave[i]);
    std::printf(" ");
    for (size_t i = 0; i < edge::LARGO_MENSAJE; i++) std::printf("%02x", m[i]);
    edge::Lectura r;
    std::printf(" %s\n", edge::decodificar(m, sizeof(m), clave, r) && r.seq == 42 ? "OK" : "FALLA");
    return 0;
}
