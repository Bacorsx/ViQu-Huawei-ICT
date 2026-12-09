// Punto de entrada en el T-Beam (Arduino / PlatformIO).
//
// Nodo sensor: cada arranque es un ciclo. setup() mide, envía por Reticulum y se apaga:
//  * en seco, la powerTimer corta la energía de todo el nodo (~50 nA) y su RTC la devuelve al cumplirse el
//    intervalo; un pulso del pluviómetro o el corte del cable la devuelven antes (EXT_INT);
//  * en modo rápido (nivel subiendo, lluvia, vibración o cable cortado), deep sleep con el MCU alimentado: los pulsos
//    del pluviómetro lo despiertan, se cuentan y vuelve a dormir hasta la próxima medición.
// Repetidor: queda despierto con la radio en recepción y enruta el tráfico (sin powerTimer).
#ifdef ARDUINO

#include <Arduino.h>
#include <esp_sleep.h>

#include <algorithm>

#include "NodoApp.h"
#include "../lib/hal_esp32/HalEsp32.h"
#include "../lib/radio_lora/LoRaRadioInterface.h"

#ifndef NODE_ID
#define NODE_ID 1
#endif
#ifndef ES_REPETIDOR
#define ES_REPETIDOR 0
#endif
#ifndef ALTURA_SENSOR_CM
#define ALTURA_SENSOR_CM 300
#endif
#ifndef HASH_GATEWAY
#define HASH_GATEWAY ""                  // hash de edgeiot.telemetria del gateway (fijarlo en terreno)
#endif
#ifndef CLAVE_NODO
#define CLAVE_NODO "00000000000000000000000000000000"   // generar con gateway/aprovisionar.py
#endif
#ifndef LORA_SF
#define LORA_SF 10
#endif

using namespace edge;

RTC_DATA_ATTR static uint32_t proxima_medicion = 0;

static HalEsp32 hal;
static LoRaRadioInterface* radio = nullptr;
static RNS::Interface* interfaz = nullptr;
static NodoApp* app = nullptr;
static ConfigNodo cfg;

static void configurar() {
    cfg.node_id = NODE_ID;
    cfg.rol = ES_REPETIDOR ? ROL_REPETIDOR : ROL_SENSOR;
    cfg.altura_sensor_cm = ALTURA_SENSOR_CM;
    // Variante de la maqueta (env sensor_maqueta; docs/PROTOTIPO_Y_MAQUETA.md): intervalos de segundos, no minutos
#ifdef INTERVALO_NORMAL_S
    cfg.intervalo_normal_s = INTERVALO_NORMAL_S;
#endif
#ifdef INTERVALO_RAPIDO_S
    cfg.intervalo_rapido_s = INTERVALO_RAPIDO_S;
#endif
#ifdef DURACION_RAPIDO_S
    cfg.duracion_rapido_s = DURACION_RAPIDO_S;
#endif
#ifdef UMBRAL_ADAPTATIVO_CM
    cfg.umbral_adaptativo_cm = UMBRAL_ADAPTATIVO_CM;
#endif
    cfg.hash_gateway_hex = HASH_GATEWAY;
    const char* hex = CLAVE_NODO;
    for (int i = 0; i < 16; i++) {
        char b[3] = {hex[2 * i], hex[2 * i + 1], 0};
        cfg.clave_nodo[i] = (uint8_t)strtol(b, nullptr, 16);
    }
}

void setup() {
    Serial.begin(115200);
    configurar();
    hal.iniciar();

    if (cfg.rol == ROL_SENSOR && hal.causa_despertar() == DESPERTAR_LLUVIA) {
        // modo rápido: el pulso ya se contó en iniciar(); si falta para la medición, vuelve a dormir
        uint32_t t = hal.ahora();
        if (hal.hora_valida() && t + 3 < proxima_medicion) hal.dormir_s(proxima_medicion - t);   // no retorna
    }
    hal.sincronizar_hora_gps(cfg.rol == ROL_REPETIDOR ? 180 : 90);
    if (cfg.rol == ROL_SENSOR) {
        // una sola vez (queda en NVS): alcance del radar hasta el lecho más un margen, reporte cada 160 ms
        uint32_t max_mm = std::min<uint32_t>(10500, (uint32_t)cfg.altura_sensor_cm * 10 + 300);
        hal.configurar_radar(150, (uint16_t)max_mm, 160);
    }

    ParamsRadio pr;
    pr.sf = LORA_SF;
    radio = new LoRaRadioInterface(pr);
    interfaz = new RNS::Interface(radio);
    radio->envoltura(interfaz);
    app = new NodoApp(hal, *interfaz, cfg);
    if (!app->iniciar()) {
        hal.log("ERROR al iniciar; reintento en 60 s");
        hal.dormir_s(60);
    }

    if (cfg.rol == ROL_SENSOR) {
        app->ciclo_sensor();
        proxima_medicion = hal.ahora() + app->intervalo_siguiente_s();
        radio->dormir_transceptor();
        uint32_t ocupado_s = millis() / 1000;
        uint32_t intervalo = app->intervalo_siguiente_s();
        uint32_t espera = intervalo > ocupado_s ? intervalo - ocupado_s : 1;
        if (app->modo_rapido()) hal.dormir_s(espera);   // no retorna
        else hal.apagar_s(espera);                       // no retorna (corte de la powerTimer)
    }
}

void loop() {
    // Solo el repetidor llega aquí
    app->servicio_repetidor();
    delay(2);
}

#endif
