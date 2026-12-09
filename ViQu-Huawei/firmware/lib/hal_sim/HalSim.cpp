#include "HalSim.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <sstream>
#include <thread>

namespace edge {

static const double CAPACIDAD_MAH = 6000.0;      // LiFePO4 32650 de 6 Ah (3,2 V nominal)
static const double PANEL_MA = 420.0;            // panel 6 W con regulador MPPT, pleno sol
static const double APAGADO_MA = 0.00005;        // powerTimer: ~50 nA con el nodo desconectado
static const double DEEP_SLEEP_MA = 0.6;         // T-Beam en deep sleep (PMU y periféricos), modo rápido
static const double EFICIENCIA_CARGA = 0.75;

static double reloj_real() {
    using namespace std::chrono;
    return duration<double>(system_clock::now().time_since_epoch()).count();
}

HalSim::HalSim(const ParamsSim& p) : _p(p), _rng(p.semilla) {}

bool HalSim::iniciar() {
    if (_p.es_repetidor && _p.escenario_csv.empty()) return true;
    std::ifstream f(_p.escenario_csv);
    if (!f) {
        log("ERROR no se encontró el escenario");
        return false;
    }
    std::string linea;
    std::getline(f, linea);   // cabecera: epoch,nivel_cm,lluvia_mm_h,humedad_pct,temp_c,sol,vib_um_s,infra_mpa
    while (std::getline(f, linea)) {
        std::stringstream ss(linea);
        std::string c;
        double v[8] = {0, 0, 0, 0, 0, 0, -1, -1};   // escenarios antiguos no traen vibración
        for (int i = 0; i < 8 && std::getline(ss, c, ','); i++) v[i] = std::atof(c.c_str());
        if (_filas.empty()) _t_inicio_csv = (uint32_t)v[0];
        _filas.push_back({(float)v[1], (float)v[2], (float)v[3], (float)v[4], (float)v[5], (float)v[6], (float)v[7]});
    }
    return !_filas.empty();
}

double HalSim::tiempo_virtual() const { return _p.t0_virtual + (reloj_real() - _p.t0_real) * _p.factor; }
uint32_t HalSim::ahora() { return (uint32_t)tiempo_virtual(); }

const HalSim::Fila& HalSim::fila(double t) {
    static Fila vacia{0, 0, 12, 15, 0, -1, -1};
    if (_filas.empty()) return vacia;
    long i = (long)((t - _t_inicio_csv) / 60.0);
    if (i < 0) i = 0;
    if (i >= (long)_filas.size()) i = (long)_filas.size() - 1;
    return _filas[(size_t)i];
}

MedicionNivel HalSim::medir_nivel() {
    // Radar HLK-LD2413: ±3 mm (manual §9.3); pierde el eco rara vez, algo más con flujo turbulento o espuma.
    // Respaldo JSN-SR04T: ruido ±1,2 cm, ecos espurios, más fallas con flujo de detritos (dispersión acústica,
    // diagnóstico p. 6) y deriva térmica si el DS18B20 falla (se compensa con 20 °C).
    const Fila& f = fila(tiempo_virtual());
    float altura = _p.altura_sensor_cm;
    float real = altura - f.nivel;
    bool crecida = f.nivel > 80.0f;
    MedicionNivel m;
    contabilizar_despierto(3.0f);                                    // el radar se estabiliza ~2,4 s tras encender
    if (_unif(_rng) >= (crecida ? 0.02f : 0.003f)) {
        float d = real + 0.3f * _gauss(_rng);
        if (d < 15) d = 15;                                          // zona ciega del radar (0,15 m)
        m.distancia_cm = (uint16_t)std::lround(d);
        m.ok = true;
        return m;
    }
    m.respaldo = true;
    m.sin_temp = _unif(_rng) < 0.01f;
    float t_usada = m.sin_temp ? 20.0f : f.temp + 0.5f * _gauss(_rng);   // DS18B20: ±0,5 °C
    float d = real * (331.3f + 0.606f * f.temp) / (331.3f + 0.606f * t_usada) + 1.2f * _gauss(_rng);
    float r = _unif(_rng);
    if (r < (crecida ? 0.15f : 0.004f)) return m;                    // el JSN tampoco tiene eco
    if (r < (crecida ? 0.20f : 0.014f)) d = 25.0f + _unif(_rng) * (altura * 0.8f - 25.0f);   // eco espurio
    if (d < 20) d = 20;                                              // zona ciega del JSN
    m.distancia_cm = (uint16_t)std::lround(d);
    m.ok = true;
    return m;
}

float HalSim::lluvia_mm_desde_ultima_lectura() {
    // Integra la intensidad minuto a minuto y la cuantiza en pulsos de 0,2 mm
    double t = tiempo_virtual();
    if (_t_lluvia < 0) _t_lluvia = t;
    for (double s = _t_lluvia; s < t; s += 60.0) {
        double paso = std::min(60.0, t - s);
        _balde_mm += fila(s).lluvia_mm_h * paso / 3600.0;
    }
    _t_lluvia = t;
    uint32_t nuevos = (uint32_t)(_balde_mm / 0.2);
    _balde_mm -= nuevos * 0.2;
    _pulsos += nuevos;
    float mm = _pulsos * 0.2f;
    _pulsos = 0;
    return mm;
}

float HalSim::humedad_suelo_pct() { return std::max(0.0f, fila(tiempo_virtual()).humedad + 0.4f * _gauss(_rng)); }

bool HalSim::cable_ruptura_cortado() {
    if (_p.tiene_trip && fila(tiempo_virtual()).nivel > _p.nivel_trip_cm) _trip = true;
    return _trip;
}

Vibracion HalSim::medir_vibracion() {
    // Ventana de 2 s: el RMS medido varía ~15 % en torno al del escenario (ruido de
    // estimación de una ventana corta); el muestreo consume energía como estar despierto.
    const Fila& f = fila(tiempo_virtual());
    Vibracion v;
    if (f.vib >= 0) v.vib_um_s = f.vib * std::exp(0.15f * _gauss(_rng));
    contabilizar_despierto(2.0f);
    return v;
}

void HalSim::actualizar_energia() {
    double t = tiempo_virtual();
    if (_t_energia < 0) _t_energia = t;
    // consumo base: nodo desconectado por la powerTimer, deep sleep (modo rápido) o recepción continua del repetidor
    double base_ma = _p.es_repetidor ? 22.0 : (_apagado ? APAGADO_MA : DEEP_SLEEP_MA);
    for (double s = _t_energia; s < t; s += 60.0) {
        double paso_h = std::min(60.0, t - s) / 3600.0;
        _carga_mah += (PANEL_MA * fila(s).sol * EFICIENCIA_CARGA - base_ma) * paso_h;
        if (_carga_mah > CAPACIDAD_MAH) _carga_mah = CAPACIDAD_MAH;
        if (_carga_mah < 0) _carga_mah = 0;
    }
    _t_energia = t;
}

uint16_t HalSim::bateria_mv() {
    actualizar_energia();
    // curva típica de una celda LiFePO4: meseta de ~3,2–3,3 V, caída rápida bajo el 10 % y sobre el 95 %
    double soc = _carga_mah / CAPACIDAD_MAH;
    double mv = 2800 + 400 * std::pow(soc, 0.25) + 150 * std::pow(soc, 12);
    return (uint16_t)std::min(3600.0, mv);
}

void HalSim::contabilizar_tx(size_t, float tiempo_aire_s) { _carga_mah -= 120.0 * tiempo_aire_s / 3600.0; }
void HalSim::contabilizar_despierto(float s) { _carga_mah -= 90.0 * s / 3600.0; }

void HalSim::apagar_s(uint32_t s) {
    actualizar_energia();
    _apagado = true;
    double fin = reloj_real() + s / _p.factor;
    while (reloj_real() < fin) std::this_thread::sleep_for(std::chrono::milliseconds(5));
}

uint32_t HalSim::aleatorio(uint32_t maximo) {
    return maximo ? std::uniform_int_distribution<uint32_t>(0, maximo - 1)(_rng) : 0;
}

uint32_t HalSim::cargar_reserva_seq() {
    uint32_t v = 0;
    FILE* f = fopen(_p.archivo_reserva.c_str(), "rb");
    if (!f) return 0;
    if (fread(&v, sizeof(v), 1, f) != 1) v = 0;
    fclose(f);
    return v;
}

void HalSim::guardar_reserva_seq(uint32_t v) {
    FILE* f = fopen(_p.archivo_reserva.c_str(), "wb");
    if (!f) return;
    fwrite(&v, sizeof(v), 1, f);
    fclose(f);
}

void HalSim::dormir_s(uint32_t s) {
    actualizar_energia();
    _apagado = false;
    double fin = reloj_real() + s / _p.factor;
    while (reloj_real() < fin) std::this_thread::sleep_for(std::chrono::milliseconds(5));
}

bool HalSim::cargar_estado(EstadoPersistente& e) {
    FILE* f = fopen(_p.archivo_estado.c_str(), "rb");
    if (!f) return false;
    bool ok = fread(&e, sizeof(e), 1, f) == 1;
    fclose(f);
    return ok;
}

void HalSim::guardar_estado(const EstadoPersistente& e) {
    FILE* f = fopen(_p.archivo_estado.c_str(), "wb");
    if (!f) return;
    fwrite(&e, sizeof(e), 1, f);
    fclose(f);
}

void HalSim::log(const char* texto) {
    std::printf("%s\n", texto);
    std::fflush(stdout);
}

}  // namespace edge
