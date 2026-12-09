// Capa de abstracción de hardware (HAL) del nodo.
//
// NodoApp (la lógica del nodo) solo conoce esta interfaz. En el T-Beam se usa HalEsp32 (radar, JSN-SR04T, DS18B20,
// ADS1115 con geófono y humedad, pluviómetro, cable de ruptura y powerTimer); en el PC se usa HalSim, que entrega datos
// de un escenario hidrológico con el modelo de error de cada sensor y un reloj virtual acelerado.
#pragma once

#include <stddef.h>
#include <stdint.h>

namespace edge {

// Estado que sobrevive entre ciclos. Con la powerTimer el MCU se apaga del todo, así que HalEsp32 lo guarda en NVS
// (flash) al final de cada ciclo; en el PC va a un archivo.
struct EstadoPersistente {
    uint32_t magia = 0;               // MAGIA_ESTADO cuando es válido
    uint32_t seq = 0;                 // contador de tramas (anti-repetición, docs/TRAMA.md §4)
    uint16_t ventana[3] = {0, 0, 0};  // últimas distancias válidas (mediana en el nodo)
    uint8_t  n_ventana = 0;
    float    mediana_prev = -1;
    uint32_t rapido_hasta = 0;        // epoch hasta el que se mantiene el modo rápido
    uint32_t ultimo_anuncio = 0;
    uint32_t ciclos = 0;
    bool     reinicio_pendiente = true;  // la primera trama tras un arranque en frío lleva FLAG_REINICIO
    bool     trip_previo = false;        // el cable ya estaba cortado en el ciclo anterior (queda así hasta reponerlo)
    // búfer de tramas sin enviar (sin ruta al gateway): almacenar y reenviar
    static const uint8_t MAX_PEND = 24;
    uint8_t  pendientes[MAX_PEND][24];   // LARGO_MENSAJE de la trama de 24 B
    uint8_t  n_pend = 0;
};
static const uint32_t MAGIA_ESTADO = 0xED6E10F6;   // cambia con el formato del estado

// Resultado de una medición de nivel: radar como principal, JSN-SR04T compensado como respaldo.
struct MedicionNivel {
    uint16_t distancia_cm = 0xFFFF;
    bool ok = false;           // hay distancia
    bool respaldo = false;     // la dio el JSN-SR04T (radar sin eco) → FLAG_NIVEL_RESPALDO
    bool sin_temp = false;     // el JSN se compensó con 20 °C (DS18B20 sin lectura) → FLAG_SIN_TEMP
};

// Resumen de una ventana de medición del geófono SM-24.
struct Vibracion {
    float vib_um_s = -1;     // velocidad del suelo RMS en 5–100 Hz; < 0 = sin lectura
};

// Por qué arrancó el ciclo actual.
enum CausaDespertar : uint8_t {
    DESPERTAR_CICLO = 0,       // temporizador (RTC de la powerTimer o deep sleep)
    DESPERTAR_EXTERNO = 1,     // EXT_INT de la powerTimer: cable de ruptura, pulso del pluviómetro o botón
    DESPERTAR_LLUVIA = 2,      // pulso del pluviómetro con el MCU en deep sleep (modo rápido)
};

class Hal {
public:
    virtual ~Hal() {}
    virtual bool iniciar() = 0;

    // Reloj UTC (s). hora_valida() = false si aún no se sincronizó (RTC sin hora, GPS sin fijar).
    virtual uint32_t ahora() = 0;
    virtual bool hora_valida() { return true; }
    // Segundos desde la última vez que la hora se confirmó con el GPS (0 = recién, o sin GPS en esta placa).
    virtual uint32_t edad_hora_s() { return 0; }
    virtual CausaDespertar causa_despertar() { return DESPERTAR_CICLO; }

    // Sensores
    virtual MedicionNivel medir_nivel() = 0;                    // radar → JSN-SR04T compensado
    virtual float    lluvia_mm_desde_ultima_lectura() = 0;      // pulsos del balancín × 0,2 mm
    virtual float    humedad_suelo_pct() = 0;                   // < 0 = sin sensor
    virtual uint16_t bateria_mv() = 0;
    virtual bool     cable_ruptura_cortado() = 0;
    virtual bool      tiene_vibracion() { return false; }
    virtual Vibracion medir_vibracion() { return Vibracion(); }

    // Energía y ciclo de vida
    // dormir_s: el MCU queda alimentado (deep sleep; cuenta pulsos del pluviómetro). Se usa en modo rápido.
    virtual void dormir_s(uint32_t segundos) = 0;
    // apagar_s: corta la alimentación del nodo con la powerTimer y la devuelve el RTC (o EXT_INT). Sin powerTimer,
    // equivale a dormir_s. No retorna en el T-Beam.
    virtual void apagar_s(uint32_t segundos) { dormir_s(segundos); }
    virtual void contabilizar_tx(size_t bytes_aire, float tiempo_aire_s) {}
    virtual void contabilizar_despierto(float segundos) {}
    virtual uint32_t aleatorio(uint32_t maximo) = 0;           // 0 … maximo-1 (espera antes de transmitir)

    // Persistencia entre ciclos
    virtual bool cargar_estado(EstadoPersistente& e) = 0;
    virtual void guardar_estado(const EstadoPersistente& e) = 0;
    // Reserva del seq: valor que nunca se usó. Sobrevive aunque se pierda el estado (docs/TRAMA.md §4).
    virtual uint32_t cargar_reserva_seq() = 0;
    virtual void guardar_reserva_seq(uint32_t valor) = 0;

    // Registro de eventos (Serial o stdout)
    virtual void log(const char* texto) = 0;
};

}  // namespace edge
