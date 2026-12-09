// HAL del T-Beam (ESP32-S3 + SX1262): radar HLK-LD2413, JSN-SR04T + DS18B20 de respaldo, pluviómetro, cable de
// ruptura, geófono SM-24 y humedad SEN0193 por un ADS1115, y la placa powerTimer (RV-3028-C7 + corte de energía).
// Conexiones y materiales: docs/HARDWARE.md. Los pines son una propuesta: verificar con el esquemático de la revisión
// exacta de la placa antes de cablear y ajustar con build_flags.
#pragma once

#ifdef ARDUINO

#include "../hal/Hal.h"

namespace edge {

#if defined(BOARD_TBEAM_SUPREME)
#define DEF_TRIG 14        // JSN-SR04T TRIG
#define DEF_ECHO 15        // JSN-SR04T ECHO (por divisor 5 V → 3,3 V si el módulo va a 5 V)
#define DEF_PLUVIO 16      // pluviómetro (reed activo en alto, docs/HARDWARE.md); GPIO RTC: despierta del deep sleep
#define DEF_TRIP 21        // cable de ruptura (lazo cerrado a GND; abierto = cortado = alto); también va a EXT_INT
// Ocupados en el Supreme: radio SX1262 (1, 4, 5, 10–13), PMU I2C (41, 42), GPS (8, 9). No usar.
#define DEF_RADAR_RX 2     // ← OT1 (UART_TX) del HLK-LD2413
#define DEF_RADAR_TX 3     // → RX del HLK-LD2413
#define DEF_ONEWIRE 38     // DS18B20 (pull-up de 4,7 kΩ a 3,3 V)
#define DEF_PT_APAGAR 39   // → PWR_OFF de la powerTimer (alto = cortar). Confirmar el pin en el netlist (LATCHRST)
#else
// Ocupados en el v1.x: radio (5, 18, 19, 23, 26, 27, 32, 33), PMU I2C (21, 22), GPS (12, 34).
#define DEF_TRIG 14
#define DEF_ECHO 13
#define DEF_PLUVIO 15
#define DEF_TRIP 25
#define DEF_RADAR_RX 35    // solo entrada: sirve para RX
#define DEF_RADAR_TX 4
#define DEF_ONEWIRE 0
#define DEF_PT_APAGAR 2    // pin de arranque: la powerTimer lo deja en bajo (no apagar) mientras el ESP32 parte
#endif
#ifndef PIN_JSN_TRIG
#define PIN_JSN_TRIG DEF_TRIG
#endif
#ifndef PIN_JSN_ECHO
#define PIN_JSN_ECHO DEF_ECHO
#endif
#ifndef PIN_PLUVIOMETRO
#define PIN_PLUVIOMETRO DEF_PLUVIO
#endif
#ifndef PIN_TRIP_WIRE
#define PIN_TRIP_WIRE DEF_TRIP
#endif
#ifndef PIN_RADAR_RX
#define PIN_RADAR_RX DEF_RADAR_RX
#endif
#ifndef PIN_RADAR_TX
#define PIN_RADAR_TX DEF_RADAR_TX
#endif
#ifndef PIN_ONEWIRE
#define PIN_ONEWIRE DEF_ONEWIRE
#endif
#ifndef PIN_PT_APAGAR
#define PIN_PT_APAGAR DEF_PT_APAGAR
#endif
#ifndef TIENE_VIBRACION
#define TIENE_VIBRACION 1        // geófono SM-24 en el ADS1115
#endif
#ifndef TIENE_POWERTIMER
#define TIENE_POWERTIMER 1       // sensores: 1; repetidor: 0 (escucha siempre)
#endif

struct PinesSensores {
    int trig = PIN_JSN_TRIG, echo = PIN_JSN_ECHO, pluvio = PIN_PLUVIOMETRO, trip = PIN_TRIP_WIRE;
    int radar_rx = PIN_RADAR_RX, radar_tx = PIN_RADAR_TX, onewire = PIN_ONEWIRE, pt_apagar = PIN_PT_APAGAR;
    // SEN0193 en el canal A2 del ADS1115: tensión en suelo seco y saturado, calibrada en el sitio (docs/HARDWARE.md)
    float hum_v_seco = 2.80f, hum_v_saturado = 1.20f;
    // geófono SM-24: 28,8 V/(m/s) nominal, diferencial A0–A1 del ADS1115 (±0,256 V, 7,8 µV/LSB ≈ 0,27 µm/s por cuenta)
    float geofono_v_m_s = 28.8f;
    // radar: lecturas durante 3 s tras encender (respuesta de 2,4 s con reporte cada 160 ms, manual §9.4)
    uint32_t radar_estabilizar_ms = 2500, radar_ventana_ms = 1000;
};

class HalEsp32 : public Hal {
public:
    explicit HalEsp32(const PinesSensores& p = PinesSensores());
    bool iniciar() override;
    uint32_t ahora() override;
    bool hora_valida() override;
    uint32_t edad_hora_s() override;
    CausaDespertar causa_despertar() override { return _causa; }
    MedicionNivel medir_nivel() override;
    float lluvia_mm_desde_ultima_lectura() override;
    float humedad_suelo_pct() override;
    uint16_t bateria_mv() override;
    bool cable_ruptura_cortado() override;
    bool tiene_vibracion() override;
    Vibracion medir_vibracion() override;
    void dormir_s(uint32_t s) override;
    void apagar_s(uint32_t s) override;
    uint32_t aleatorio(uint32_t maximo) override;
    bool cargar_estado(EstadoPersistente& e) override;
    void guardar_estado(const EstadoPersistente& e) override;
    uint32_t cargar_reserva_seq() override;
    void guardar_reserva_seq(uint32_t valor) override;
    void log(const char* texto) override;

    // Configura el radar una vez (distancia mínima/máxima y período de reporte) y lo marca en NVS.
    bool configurar_radar(uint16_t min_mm, uint16_t max_mm, uint16_t periodo_ms);
    // Sincroniza el RTC con el GPS: primer arranque y luego cada 24 h. Si un intento falla, no reintenta hasta
    // pasadas 6 h (un nodo bajo techo o en un cajón no queda 90 s despierto en cada ciclo). El GPS se enciende solo
    // durante el intento.
    bool sincronizar_hora_gps(uint32_t timeout_s = 90);

private:
    float temperatura_c(bool& ok);
    float distancia_radar_mm(bool& ok);
    float distancia_jsn_cm(float temp_c, bool& ok);
    PinesSensores _p;
    CausaDespertar _causa = DESPERTAR_CICLO;
};

}  // namespace edge

#endif
