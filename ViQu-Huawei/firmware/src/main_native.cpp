// Punto de entrada en PC (simulación). Ejecuta el MISMO NodoApp que el T-Beam,
// con HalSim (sensores simulados, reloj acelerado) y LoRaVirtualInterface.
//
//   nodo_sim <carpeta_del_nodo>     (la carpeta contiene nodo.cfg y guarda su estado)
#ifndef ARDUINO

#include "NodoApp.h"
#include "../lib/hal_sim/HalSim.h"
#include "../lib/radio_virtual/LoRaVirtualInterface.h"

#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <map>
#include <string>
#include <unistd.h>

using namespace edge;

static volatile bool g_corriendo = true;
static void al_terminar(int) { g_corriendo = false; }

static std::map<std::string, std::string> leer_cfg(const std::string& ruta) {
    std::map<std::string, std::string> m;
    std::ifstream f(ruta);
    std::string l;
    while (std::getline(f, l)) {
        if (l.empty() || l[0] == '#') continue;
        auto p = l.find('=');
        if (p == std::string::npos) continue;
        auto k = l.substr(0, p), v = l.substr(p + 1);
        while (!k.empty() && k.back() == ' ') k.pop_back();
        while (!v.empty() && v.front() == ' ') v.erase(0, 1);
        m[k] = v;
    }
    return m;
}

static void hex_a_bytes(const std::string& hex, uint8_t* out, size_t n) {
    for (size_t i = 0; i < n && 2 * i + 1 < hex.size(); i++) out[i] = (uint8_t)std::strtol(hex.substr(2 * i, 2).c_str(), nullptr, 16);
}

int main(int argc, char** argv) {
    if (argc < 2) {
        std::fprintf(stderr, "uso: %s <carpeta_del_nodo>\n", argv[0]);
        return 2;
    }
    if (chdir(argv[1]) != 0) {   // cada nodo guarda su identidad, rutas y estado en su carpeta
        std::perror("chdir");
        return 2;
    }
    auto c = leer_cfg("nodo.cfg");
    auto get = [&](const char* k, const char* def) { return c.count(k) ? c[k] : std::string(def); };

    ConfigNodo cfg;
    cfg.node_id = (uint16_t)std::atoi(get("node_id", "1").c_str());
    cfg.rol = get("rol", "sensor") == "repetidor" ? ROL_REPETIDOR : ROL_SENSOR;
    cfg.altura_sensor_cm = (uint16_t)std::atoi(get("altura_sensor_cm", "300").c_str());
    cfg.intervalo_normal_s = std::atoi(get("intervalo_normal_s", "300").c_str());
    cfg.intervalo_rapido_s = std::atoi(get("intervalo_rapido_s", "60").c_str());
    cfg.hash_gateway_hex = get("hash_gateway", "");
    hex_a_bytes(get("clave_nodo", ""), cfg.clave_nodo, 16);

    ParamsSim p;
    p.escenario_csv = get("escenario", "");
    p.t0_virtual = (uint32_t)std::atoll(get("t0_virtual", "0").c_str());
    p.t0_real = std::atof(get("t0_real", "0").c_str());
    p.factor = std::atof(get("factor", "60").c_str());
    p.altura_sensor_cm = cfg.altura_sensor_cm;
    p.tiene_trip = get("tiene_trip", "0") == "1";
    p.nivel_trip_cm = (float)std::atof(get("nivel_trip_cm", "110").c_str());
    p.es_repetidor = cfg.rol == ROL_REPETIDOR;
    p.semilla = (uint32_t)std::atoi(get("semilla", "1").c_str()) * 7919u + cfg.node_id;
    p.tiene_vibracion = get("tiene_vibracion", "0") == "1";

    std::string medio = get("medio", "127.0.0.1:47000");
    int sf = std::atoi(get("sf", "10").c_str());
    RNS::loglevel((RNS::LogLevel)std::atoi(get("log_rns", "2").c_str()));

    std::srand(p.semilla);
    HalSim hal(p);
    if (!hal.iniciar()) return 1;

    auto* radio = new LoRaVirtualInterface((uint8_t)cfg.node_id, medio.substr(0, medio.find(':')),
                                           std::atoi(medio.substr(medio.find(':') + 1).c_str()), sf);
    radio->al_transmitir = [&hal](size_t b, float ta) { hal.contabilizar_tx(b, ta); };
    RNS::Interface interfaz(radio);
    radio->envoltura(&interfaz);

    NodoApp app(hal, interfaz, cfg);
    if (!app.iniciar()) return 1;

    std::signal(SIGINT, al_terminar);
    std::signal(SIGTERM, al_terminar);

    // espera el arranque común (todos los nodos y el gateway comparten el reloj virtual)
    while (g_corriendo && hal.tiempo_virtual() < p.t0_virtual) app.bombear(50);

    // Los equipos reales no arrancan sincronizados: primer ciclo con desfase aleatorio
    if (cfg.rol == ROL_SENSOR) hal.dormir_s((uint32_t)(std::rand() % cfg.intervalo_normal_s));

    if (cfg.rol == ROL_REPETIDOR) {
        while (g_corriendo) app.servicio_repetidor(), RNS::Utilities::OS::sleep(0.005);
    } else {
        while (g_corriendo) {
            radio->radio_activa(true);
            uint32_t inicio = hal.ahora();
            app.ciclo_sensor();
            hal.contabilizar_despierto(2.0f);   // arranque + medición del ESP32 real (~2 s)
            radio->radio_activa(false);         // SX1262 dormido; en seco la powerTimer corta todo el nodo
            uint32_t ocupado = hal.ahora() - inicio;
            uint32_t intervalo = app.intervalo_siguiente_s();
            uint32_t espera = intervalo > ocupado ? intervalo - ocupado : 1;
            if (g_corriendo) { if (app.modo_rapido()) hal.dormir_s(espera); else hal.apagar_s(espera); }
        }
    }
    app.persistir();
    return 0;
}

#endif
