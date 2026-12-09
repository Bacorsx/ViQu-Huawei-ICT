// Lógica del nodo, idéntica en el T-Beam y en la simulación en PC.
#pragma once

#include <microReticulum.h>

#include "ConfigNodo.h"
#include "../lib/hal/Hal.h"
#include "../lib/telemetria/Telemetria.h"

namespace edge {

class NodoApp {
public:
    NodoApp(Hal& hal, RNS::Interface& interfaz, const ConfigNodo& cfg);

    // Inicia almacenamiento, Reticulum, identidad y destinos. Una vez por arranque.
    bool iniciar();

    // Nodo sensor: un ciclo completo de despertar → medir → enviar.
    // Después el llamador duerme intervalo_siguiente_s() (deep sleep en el ESP32).
    void ciclo_sensor();
    uint32_t intervalo_siguiente_s() const { return _intervalo; }
    // En modo rápido el nodo no corta la energía (deep sleep con el pluviómetro contando); en seco, powerTimer.
    bool modo_rapido() const { return _rapido; }

    // Repetidor: llamar continuamente; reenvía tráfico (transporte Reticulum) y envía latidos.
    void servicio_repetidor();

    // Ejecuta el bucle de Reticulum durante `ms` milisegundos reales.
    void bombear(uint32_t ms);

    // Antes de dormir: guarda rutas e identidades conocidas.
    void persistir();

private:
    bool destino_gateway_listo();
    bool asegurar_ruta(uint32_t timeout_ms);
    uint32_t nuevo_seq();
    void encolar(const Lectura& l);
    void enviar_pendientes();
    bool enviar_con_prueba(const uint8_t* trama);
    void anunciar_si_corresponde(uint32_t ahora);
    void logf(const char* fmt, ...);

    Hal& _hal;
    RNS::Interface& _interfaz;
    ConfigNodo _cfg;
    EstadoPersistente _e;
    uint32_t _intervalo = 300;
    uint32_t _ultimo_latido = 0;
    uint32_t _reserva = 0;          // primer seq no reservado en la flash
    bool _rapido = false;

    RNS::Reticulum _rns{RNS::Type::NONE};
    RNS::Identity _identidad{RNS::Type::NONE};
    RNS::Destination _dest_local{RNS::Type::NONE};
    RNS::Destination _dest_gateway{RNS::Type::NONE};
    RNS::Bytes _hash_gateway;
    char _etiqueta[8] = "N00";
};

}  // namespace edge
