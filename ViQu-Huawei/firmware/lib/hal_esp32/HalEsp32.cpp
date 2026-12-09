#ifdef ARDUINO

#include "HalEsp32.h"

#include <Adafruit_ADS1X15.h>
#include <Arduino.h>
#include <DallasTemperature.h>
#include <OneWire.h>
#include <Preferences.h>
#include <RV-3028-C7.h>          // constiko/RV-3028_C7-Arduino_Library (el RTC de la powerTimer)
#include <TinyGPSPlus.h>
#include <Wire.h>
#include <XPowersLib.h>
#include <driver/rtc_io.h>
#include <esp_random.h>
#include <esp_sleep.h>
#include <sys/time.h>

#include <algorithm>
#include <math.h>

#include "../sensores/Sensores.h"

namespace edge {

static Adafruit_ADS1115 ads;
static bool ads_ok = false;
static RV3028 rtc;
static bool rtc_ok = false;
static Preferences nvs;
static const char* NVS_ESPACIO = "edgeiot";

// Pulsos del pluviómetro mientras el MCU está en deep sleep (modo rápido). Con la powerTimer cortando la energía
// cada pulso despierta al nodo por EXT_INT y se cuenta al arrancar (ver iniciar()).
RTC_DATA_ATTR static volatile uint32_t rtc_pulsos = 0;
static volatile uint32_t ultimo_pulso_ms = 0;
static uint32_t ultima_sync_gps = 0;
static const uint32_t GPS_REINTENTO_S = 6 * 3600;   // tras un intento fallido

// --- PMU (AXP2101 en el Supreme, AXP192 en el v1.x) ------------------------
#if defined(BOARD_TBEAM_SUPREME)
static XPowersAXP2101 pmu;   // clase explícita: el alias XPowersPMU exige definir el chip antes del include
#define PMU_SDA 42
#define PMU_SCL 41
#define GPS_RX 9
#define GPS_TX 8
#else
static XPowersAXP192 pmu;
#define PMU_SDA 21
#define PMU_SCL 22
#define GPS_RX 34
#define GPS_TX 12
#endif

static void IRAM_ATTR isr_pluviometro() {
    uint32_t t = millis();
    if (t - ultimo_pulso_ms > 50) {   // antirrebote del interruptor reed
        rtc_pulsos++;
        ultimo_pulso_ms = t;
    }
}

HalEsp32::HalEsp32(const PinesSensores& p) : _p(p) {}

// Marca TF (bit 3 del registro de estado 0x0E) del RV-3028-C7: 1 = venció la cuenta regresiva, -1 = sin RTC.
static int leer_marca_temporizador() {
    Wire.beginTransmission(RV3028_ADDR);
    Wire.write(RV3028_STATUS);
    if (Wire.endTransmission(false) != 0) return -1;
    if (Wire.requestFrom((uint8_t)RV3028_ADDR, (uint8_t)1) != 1) return -1;
    return (Wire.read() >> STATUS_TF) & 1;
}

bool HalEsp32::iniciar() {
    // Lo primero: que la powerTimer no corte la energía mientras el nodo trabaja
    pinMode(_p.pt_apagar, OUTPUT);
    digitalWrite(_p.pt_apagar, LOW);

#if defined(BOARD_TBEAM_SUPREME)
    if (!pmu.begin(Wire, AXP2101_SLAVE_ADDRESS, PMU_SDA, PMU_SCL)) return false;
    pmu.setALDO3Voltage(3300); pmu.enableALDO3();   // alimentación del transceptor LoRa
    pmu.enableBattVoltageMeasure();
#else
    if (!pmu.begin(Wire, AXP192_SLAVE_ADDRESS, PMU_SDA, PMU_SCL)) return false;
    pmu.setLDO2Voltage(3300); pmu.enableLDO2();     // alimentación del transceptor LoRa
    pmu.enableBattVoltageMeasure();
#endif

    // RTC RV-3028-C7 de la powerTimer (mismo bus I2C que la PMU, dirección 0x52). Su registro de estado guarda la marca
    // de la cuenta regresiva (TF), que dice si este arranque lo produjo el temporizador. rtc.begin() de la v2.1.0
    // borra ese registro, así que la marca se lee antes, directo por I2C.
    int marca_tf = leer_marca_temporizador();
    rtc_ok = rtc.begin(Wire);
    esp_sleep_wakeup_cause_t c = esp_sleep_get_wakeup_cause();
    if (c == ESP_SLEEP_WAKEUP_EXT0) _causa = DESPERTAR_LLUVIA;                    // modo rápido: pulso del balancín
    else if (c == ESP_SLEEP_WAKEUP_TIMER) _causa = DESPERTAR_CICLO;               // modo rápido: temporizador
    else if (marca_tf == 1) _causa = DESPERTAR_CICLO;                             // powerTimer: temporizador del RTC
    else _causa = DESPERTAR_EXTERNO;                                              // powerTimer: EXT_INT o botón
    if (rtc_ok) {
        rtc.clearInterrupts();               // sin esto la salida INT seguiría activa y la retención no se soltaría
        uint32_t u = rtc.getUNIX();          // el RTC conserva la hora con el nodo desconectado
        if (u > 1700000000) { timeval tv = {(time_t)u, 0}; settimeofday(&tv, nullptr); }
    }

    pinMode(_p.trig, OUTPUT);
    pinMode(_p.echo, INPUT);
    pinMode(_p.trip, INPUT_PULLUP);
    // pluviómetro activo en ALTO: el reed une la línea siempre alimentada de la powerTimer con EXT_INT (por diodo) y
    // con este GPIO (por 10 kΩ), así un pulso despierta al nodo apagado y también se cuenta en deep sleep
    rtc_gpio_deinit((gpio_num_t)_p.pluvio);
    pinMode(_p.pluvio, INPUT_PULLDOWN);
    attachInterrupt(digitalPinToInterrupt(_p.pluvio), isr_pluviometro, RISING);
    if (_causa == DESPERTAR_LLUVIA) rtc_pulsos++;                                  // el pulso que despertó al ESP32
    // Despertó por EXT_INT sin el cable cortado: fue un pulso del pluviómetro (o el botón de la powerTimer)
    if (_causa == DESPERTAR_EXTERNO && digitalRead(_p.trip) == LOW) rtc_pulsos++;

    Serial2.begin(115200, SERIAL_8N1, _p.radar_rx, _p.radar_tx);               // HLK-LD2413 (manual §5)
    ads_ok = ads.begin(0x48, &Wire);                                             // geófono (A0–A1) y humedad (A2)
    if (ads_ok) ads.setDataRate(RATE_ADS1115_860SPS);
    return true;
}

bool HalEsp32::tiene_vibracion() { return TIENE_VIBRACION && ads_ok; }

uint32_t HalEsp32::aleatorio(uint32_t maximo) { return maximo ? esp_random() % maximo : 0; }

// --- Nivel -----------------------------------------------------------------
float HalEsp32::distancia_radar_mm(bool& ok) {
    // El radar se alimenta con el nodo: tras encender, su salida tarda ~2,4 s en estabilizarse (manual §9.4).
    // Se descartan los reportes de ese lapso y se toma la mediana de los siguientes.
    ld2413::Parser p;
    float v[16];
    int n = 0;
    uint32_t t0 = millis(), fin = t0 + _p.radar_estabilizar_ms + _p.radar_ventana_ms;
    while (millis() < fin) {
        while (Serial2.available()) {
            if (p.alimentar((uint8_t)Serial2.read()) && millis() - t0 >= _p.radar_estabilizar_ms && n < 16) {
                float mm = p.distancia_mm();
                if (mm > 0) v[n++] = mm;       // 0 = umbral sin calibrar (manual §9.5): no es una distancia
            }
        }
        delay(5);
    }
    ok = n >= 3;
    return ok ? mediana(v, n) : -1;
}

float HalEsp32::temperatura_c(bool& ok) {
    OneWire bus(_p.onewire);
    DallasTemperature ds(&bus);
    ds.begin();
    ds.setResolution(10);                       // 0,25 °C en 188 ms (12 bits tardaría 750 ms)
    ds.requestTemperatures();
    float c = ds.getTempCByIndex(0);
    ok = c != DEVICE_DISCONNECTED_C && c > -40 && c < 85;
    return ok ? c : 20.0f;
}

float HalEsp32::distancia_jsn_cm(float temp_c, bool& ok) {
    float lecturas[5];
    int n = 0;
    for (int i = 0; i < 5; i++) {
        digitalWrite(_p.trig, LOW); delayMicroseconds(5);
        digitalWrite(_p.trig, HIGH); delayMicroseconds(20);
        digitalWrite(_p.trig, LOW);
        unsigned long us = pulseIn(_p.echo, HIGH, 30000);
        if (us > 0) lecturas[n++] = distancia_eco_cm(us, temp_c);
        delay(60);
    }
    ok = n >= 3;
    return ok ? mediana(lecturas, n) : -1;
}

MedicionNivel HalEsp32::medir_nivel() {
    MedicionNivel m;
    bool ok = false;
    float mm = distancia_radar_mm(ok);
    if (ok) {
        m.ok = true;
        m.distancia_cm = (uint16_t)lroundf(mm / 10.0f);
        return m;
    }
    // Respaldo: JSN-SR04T con la velocidad del sonido corregida por el DS18B20 (Kupper et al., 2026)
    bool t_ok = false;
    float t = temperatura_c(t_ok);
    float cm = distancia_jsn_cm(t, ok);
    m.respaldo = true;
    m.sin_temp = !t_ok;
    if (ok) { m.ok = true; m.distancia_cm = (uint16_t)lroundf(cm); }
    return m;
}

bool HalEsp32::configurar_radar(uint16_t min_mm, uint16_t max_mm, uint16_t periodo_ms) {
    nvs.begin(NVS_ESPACIO, false);
    uint32_t firma = ((uint32_t)min_mm << 16) ^ max_mm ^ ((uint32_t)periodo_ms << 4);
    bool hecho = nvs.getUInt("radar_cfg", 0) == firma;
    if (!hecho) {
        uint8_t c[16];
        size_t n;
        n = ld2413::comando_u16(ld2413::CMD_HABILITAR_CONFIG, 0x0001, c, sizeof(c)); Serial2.write(c, n); delay(100);
        n = ld2413::comando_u16(ld2413::CMD_DISTANCIA_MIN, min_mm, c, sizeof(c));    Serial2.write(c, n); delay(100);
        n = ld2413::comando_u16(ld2413::CMD_DISTANCIA_MAX, max_mm, c, sizeof(c));    Serial2.write(c, n); delay(100);
        n = ld2413::comando_u16(ld2413::CMD_PERIODO, periodo_ms, c, sizeof(c));      Serial2.write(c, n); delay(100);
        n = ld2413::comando(ld2413::CMD_TERMINAR_CONFIG, nullptr, 0, c, sizeof(c));  Serial2.write(c, n); delay(100);
        nvs.putUInt("radar_cfg", firma);       // los ACK no se verifican: se confirma con la primera lectura válida
    }
    nvs.end();
    return !hecho;
}

// --- Otros sensores --------------------------------------------------------
float HalEsp32::lluvia_mm_desde_ultima_lectura() {
    noInterrupts();
    uint32_t p = rtc_pulsos;
    rtc_pulsos = 0;
    interrupts();
    return p * 0.2f;
}

float HalEsp32::humedad_suelo_pct() {
    if (!ads_ok) return -1;
    ads.setGain(GAIN_ONE);                       // ±4,096 V: la salida del SEN0193 va de ~1,2 a ~2,8 V
    float suma = 0;
    for (int i = 0; i < 8; i++) suma += ads.computeVolts(ads.readADC_SingleEnded(2));
    return humedad_pct(suma / 8.0f, _p.hum_v_seco, _p.hum_v_saturado);
}

// RMS de una ventana tras quitar la deriva con un pasa altos de primer orden.
static float rms_ventana(uint32_t ms, float fc_hz) {
    ads.setGain(GAIN_SIXTEEN);
    const float dt = 1.0f / 860.0f;
    const float a = 1.0f / (1.0f + 2.0f * (float)M_PI * fc_hz * dt);
    float x_prev = 0, y = 0, suma2 = 0;
    uint32_t n = 0, fin = millis() + ms;
    bool primero = true;
    while (millis() < fin) {
        float v = ads.computeVolts(ads.readADC_Differential_0_1());
        if (primero) { x_prev = v; primero = false; continue; }
        y = a * (y + v - x_prev);
        x_prev = v;
        if (n > 40) suma2 += y * y;              // descarta el transitorio inicial del filtro
        n++;
    }
    return n > 41 ? sqrtf(suma2 / (n - 41)) : -1;
}

Vibracion HalEsp32::medir_vibracion() {
    Vibracion v;
    if (!tiene_vibracion()) return v;
    float g = rms_ventana(1000, 5.0f);           // banda > 5 Hz
    if (g >= 0) v.vib_um_s = g / _p.geofono_v_m_s * 1e6f;
    return v;
}

uint16_t HalEsp32::bateria_mv() { return (uint16_t)pmu.getBattVoltage(); }
bool HalEsp32::cable_ruptura_cortado() { return digitalRead(_p.trip) == HIGH; }

// --- Reloj -----------------------------------------------------------------
bool HalEsp32::hora_valida() { return time(nullptr) > 1700000000; }

uint32_t HalEsp32::edad_hora_s() {
    if (!ultima_sync_gps) {
        nvs.begin(NVS_ESPACIO, true);
        ultima_sync_gps = nvs.getUInt("sync_gps", 0);
        nvs.end();
    }
    if (!hora_valida()) return 0;                       // sin hora ya va FLAG_SIN_HORA
    return ultima_sync_gps ? ahora() - ultima_sync_gps : UINT32_MAX;
}
uint32_t HalEsp32::ahora() { return (uint32_t)time(nullptr); }

bool HalEsp32::sincronizar_hora_gps(uint32_t timeout_s) {
    if (hora_valida() && ultima_sync_gps && ahora() - ultima_sync_gps < 86400) return true;
    nvs.begin(NVS_ESPACIO, true);
    ultima_sync_gps = nvs.getUInt("sync_gps", 0);
    nvs.end();
    if (hora_valida() && ahora() - ultima_sync_gps < 86400) return true;
    nvs.begin(NVS_ESPACIO, true);
    uint32_t ultimo_intento = nvs.getUInt("intento_gps", 0);
    nvs.end();
    if (hora_valida() && ultimo_intento && ahora() - ultimo_intento < GPS_REINTENTO_S) return false;
    if (hora_valida()) { nvs.begin(NVS_ESPACIO, false); nvs.putUInt("intento_gps", ahora()); nvs.end(); }
#if defined(BOARD_TBEAM_SUPREME)
    // GNSS del T-Beam Supreme alimentado por ALDO4 de la AXP2101 (VERIFICAR en el esquema de LilyGO, banco TRL 4).
    // Antes no se encendía y el GPS nunca daba la hora. Se apaga al terminar para no gastar ~25 mA.
    pmu.setALDO4Voltage(3300); pmu.enableALDO4();
#endif
    TinyGPSPlus gps;
    Serial1.begin(9600, SERIAL_8N1, GPS_RX, GPS_TX);
    uint32_t fin = millis() + timeout_s * 1000;
    while (millis() < fin) {
        while (Serial1.available()) gps.encode(Serial1.read());
        if (gps.date.isValid() && gps.time.isValid() && gps.date.year() > 2024 && gps.time.age() < 1500) {
            struct tm t = {};
            t.tm_year = gps.date.year() - 1900; t.tm_mon = gps.date.month() - 1; t.tm_mday = gps.date.day();
            t.tm_hour = gps.time.hour(); t.tm_min = gps.time.minute(); t.tm_sec = gps.time.second();
            setenv("TZ", "UTC0", 1); tzset();
            timeval tv = {mktime(&t), 0};
            settimeofday(&tv, nullptr);
            if (rtc_ok) rtc.setUNIX((uint32_t)tv.tv_sec);    // el RTC de la powerTimer guarda la hora entre ciclos
            ultima_sync_gps = (uint32_t)tv.tv_sec;
            nvs.begin(NVS_ESPACIO, false); nvs.putUInt("sync_gps", ultima_sync_gps); nvs.end();
            Serial1.end();
#if defined(BOARD_TBEAM_SUPREME)
            pmu.disableALDO4();
#endif
            return true;
        }
        delay(10);
    }
    Serial1.end();
#if defined(BOARD_TBEAM_SUPREME)
    pmu.disableALDO4();
#endif
    return false;
}

// --- Energía ---------------------------------------------------------------
void HalEsp32::dormir_s(uint32_t s) {
    // Modo rápido: el MCU queda alimentado en deep sleep y el pluviómetro lo despierta para contar cada pulso.
    esp_sleep_enable_timer_wakeup((uint64_t)s * 1000000ULL);
    rtc_gpio_pulldown_en((gpio_num_t)_p.pluvio);
    esp_sleep_enable_ext0_wakeup((gpio_num_t)_p.pluvio, 1);          // pulso del balancín = nivel alto
    Serial.flush();
    esp_deep_sleep_start();   // no retorna: el próximo ciclo empieza en setup()
}

void HalEsp32::apagar_s(uint32_t s) {
#if TIENE_POWERTIMER
    if (rtc_ok) {
        // Cuenta regresiva del RV-3028: a 1 Hz hasta 4095 s; más larga, en minutos (frecuencia 60000 = 1/60 Hz)
        if (s <= 4095) rtc.setTimer(false, 1, (uint16_t)std::max<uint32_t>(s, 1), true, true);
        else rtc.setTimer(false, 60000, (uint16_t)std::min<uint32_t>(s / 60, 4095), true, true);
        Serial.flush();
        digitalWrite(_p.pt_apagar, HIGH);        // la powerTimer corta la energía: aquí termina el ciclo
        delay(200);
        digitalWrite(_p.pt_apagar, LOW);         // si sigue con energía (sin powerTimer o por USB): deep sleep
        log("powerTimer no cortó la energía: se usa deep sleep");
    }
#endif
    dormir_s(s);
}

// --- Persistencia (NVS: sobrevive al corte de energía) ----------------------
bool HalEsp32::cargar_estado(EstadoPersistente& e) {
    nvs.begin(NVS_ESPACIO, true);
    size_t n = nvs.getBytes("estado", &e, sizeof(e));
    nvs.end();
    return n == sizeof(e) && e.magia == MAGIA_ESTADO;
}

void HalEsp32::guardar_estado(const EstadoPersistente& e) {
    nvs.begin(NVS_ESPACIO, false);
    nvs.putBytes("estado", &e, sizeof(e));     // NVS reparte el desgaste entre páginas de la partición
    nvs.end();
}

uint32_t HalEsp32::cargar_reserva_seq() {
    nvs.begin(NVS_ESPACIO, true);
    uint32_t v = nvs.getUInt("reserva_seq", 0);
    nvs.end();
    return v;
}

void HalEsp32::guardar_reserva_seq(uint32_t v) {
    nvs.begin(NVS_ESPACIO, false);
    nvs.putUInt("reserva_seq", v);
    nvs.end();
}

void HalEsp32::log(const char* texto) { Serial.println(texto); }

}  // namespace edge

#endif
