// Trama de telemetría del nodo (24 B, big-endian), transportada como datos de un paquete Reticulum.
//
//   off  largo  campo         unidad / codificación
//    0     2    node_id       entero sin signo
//    2     4    seq           contador monotónico (anti-repetición; persiste entre reinicios)
//    6     4    timestamp     segundos UNIX (UTC) del RTC
//   10     2    bateria       mV
//   12     2    distancia     cm del sensor al agua; 0xFFFF = sin eco
//   14     2    lluvia        décimas de mm caídas desde la lectura anterior
//   16     2    humedad       décimas de % (humedad volumétrica del suelo); 0xFFFF = sin sensor
//   18     2    flags         ver Flags
//   20     4    mac           HMAC-SHA256(K_nodo, bytes 0..19) truncado a 4 B
//
// Es la trama del informe (§3.1: Node_ID | Timestamp | Batería | Distancia | Lluvia | Humedad | Flags | CRC) con el
// contador anti-repetición que exige el diagnóstico y un MAC por nodo en lugar del CRC (LoRa ya trae CRC en la capa
// física y Reticulum el suyo; el MAC además autentica al emisor). Diccionario completo: docs/TRAMA.md.
// La especificación de referencia en Python es comun/telemetria.py y debe coincidir byte a byte.
#pragma once

#include <stddef.h>
#include <stdint.h>

namespace edge {

static const size_t   LARGO_CUERPO = 20;
static const size_t   LARGO_MAC = 4;
static const size_t   LARGO_MENSAJE = LARGO_CUERPO + LARGO_MAC;   // 24 B
static const uint16_t SIN_ECO = 0xFFFF;
static const uint16_t SIN_DATO = 0xFFFF;

enum Flags : uint16_t {
    FLAG_BATERIA_BAJA     = 1 << 0,
    FLAG_FALLA_NIVEL      = 1 << 1,    // ni el radar ni el JSN-SR04T dieron una distancia válida
    FLAG_TRIP_WIRE        = 1 << 2,    // cable de ruptura cortado (flujo de detritos)
    FLAG_MODO_RAPIDO      = 1 << 3,    // transmisión adaptativa activa
    FLAG_LLUVIA_SATURADA  = 1 << 4,    // la lluvia del intervalo no cabe en 16 bits
    FLAG_SIN_HORA         = 1 << 5,    // RTC sin sincronizar: el gateway usa la hora de llegada
    FLAG_VIB_AMARILLO     = 1 << 6,    // geófono sobre el umbral amarillo (velocidad RMS)
    FLAG_VIB_ROJO         = 1 << 7,    // geófono sobre el umbral rojo
    FLAG_NIVEL_RESPALDO   = 1 << 8,    // radar sin eco: la distancia es del JSN-SR04T compensado por temperatura
    FLAG_SIN_TEMP         = 1 << 9,    // DS18B20 sin lectura: el JSN-SR04T se compensó con 20 °C
    FLAG_REINICIO         = 1 << 10,   // primera trama tras un arranque en frío (el seq saltó hacia adelante)
    FLAG_DESPERTAR_EXT    = 1 << 11,   // despertó fuera de su ciclo (EXT_INT de la powerTimer: cable o botón)
    FLAG_REPETIDOR        = 1 << 12,   // latido de un repetidor: los campos de sensores no aplican
    FLAG_HORA_VIEJA       = 1 << 13,   // hora del RTC sin confirmar con GPS hace más de 48 h (puede haber derivado)
    // bits 14–15 reservados (deben ir en 0)
};

struct Lectura {
    uint16_t node_id = 0;
    uint32_t seq = 0;
    uint32_t timestamp = 0;
    uint16_t bateria_mv = 0;
    uint16_t distancia_cm = SIN_ECO;
    float    lluvia_mm = 0;
    float    humedad_pct = -1;     // < 0: sin sensor o sin lectura
    uint16_t flags = 0;
};

// Deriva la clave del nodo a partir de la clave maestra (solo en aprovisionamiento;
// el nodo guarda únicamente su clave derivada, nunca la maestra).
void derivar_clave_nodo(const uint8_t maestra[16], uint16_t node_id, uint8_t clave_nodo[16]);

// Arma la trama completa (cuerpo + MAC). Devuelve el largo (24).
size_t codificar(const Lectura& l, const uint8_t clave_nodo[16], uint8_t salida[LARGO_MENSAJE]);

// Verifica el MAC y decodifica (pruebas del firmware; el gateway lo hace en Python).
bool decodificar(const uint8_t* msg, size_t n, const uint8_t clave_nodo[16], Lectura& l);

// seq de una trama ya armada (para el registro del nodo sin decodificar).
uint32_t seq_de(const uint8_t* msg);

}  // namespace edge
