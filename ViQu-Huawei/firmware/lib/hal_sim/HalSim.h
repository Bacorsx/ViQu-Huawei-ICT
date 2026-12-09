// HAL simulada: mismos métodos que HalEsp32, pero los sensores "leen" un
// escenario hidrológico (CSV por minuto generado por simulador/hidrologia.py)
// y aplican el modelo de error de cada sensor. El tiempo es virtual y acelerado.
#pragma once

#include "../hal/Hal.h"

#include <random>
#include <string>
#include <vector>

namespace edge {

struct ParamsSim {
    std::string escenario_csv;
    uint32_t t0_virtual = 0;     // epoch virtual en el instante t0_real
    double   t0_real = 0;        // segundos UNIX reales del arranque común
    double   factor = 60;        // segundos virtuales por segundo real
    uint16_t altura_sensor_cm = 300;
    float    nivel_trip_cm = 110; // nivel que corta el cable de ruptura (solo si el nodo lo tiene)
    bool     tiene_trip = false;
    bool     tiene_vibracion = false;  // geófono SM-24
    bool     es_repetidor = false;
    uint32_t semilla = 1;
    std::string archivo_estado = "estado_rtc.bin";
    std::string archivo_reserva = "reserva_seq.bin";   // NVS simulada: sobrevive aunque se borre el estado
};

class HalSim : public Hal {
public:
    explicit HalSim(const ParamsSim& p);
    bool iniciar() override;
    uint32_t ahora() override;
    MedicionNivel medir_nivel() override;
    float lluvia_mm_desde_ultima_lectura() override;
    float humedad_suelo_pct() override;
    uint16_t bateria_mv() override;
    bool cable_ruptura_cortado() override;
    bool tiene_vibracion() override { return _p.tiene_vibracion; }
    Vibracion medir_vibracion() override;
    void dormir_s(uint32_t s) override;
    void apagar_s(uint32_t s) override;
    uint32_t aleatorio(uint32_t maximo) override;
    uint32_t cargar_reserva_seq() override;
    void guardar_reserva_seq(uint32_t valor) override;
    void contabilizar_tx(size_t bytes, float tiempo_aire_s) override;
    void contabilizar_despierto(float s) override;
    bool cargar_estado(EstadoPersistente& e) override;
    void guardar_estado(const EstadoPersistente& e) override;
    void log(const char* texto) override;

    double tiempo_virtual() const;   // con fracción de segundo

private:
    struct Fila { float nivel, lluvia_mm_h, humedad, temp, sol, vib, infra; };
    const Fila& fila(double t);
    void actualizar_energia();

    ParamsSim _p;
    std::vector<Fila> _filas;
    uint32_t _t_inicio_csv = 0;
    std::mt19937 _rng;
    std::normal_distribution<float> _gauss{0.0f, 1.0f};
    std::uniform_real_distribution<float> _unif{0.0f, 1.0f};

    double _t_lluvia = -1;     // última integración del pluviómetro
    double _balde_mm = 0;
    uint32_t _pulsos = 0;
    bool _trip = false;

    double _t_energia = -1;
    double _carga_mah = 5100;  // LiFePO4 32650 de 6 Ah al ~85 %
    bool _apagado = false;     // última espera con la powerTimer (≈ 50 nA) o en deep sleep
};

}  // namespace edge
