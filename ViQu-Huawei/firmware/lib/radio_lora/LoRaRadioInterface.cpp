#ifdef ARDUINO

#include "LoRaRadioInterface.h"

#include <microReticulum/Cryptography/Random.h>
#include <microReticulum/Log.h>

using namespace RNS;

// Pines por placa (verificar contra el esquemático de la revisión exacta).
#if defined(BOARD_TBEAM_SUPREME)          // ESP32-S3 + SX1262, TCXO 1,8 V
#define R_SCK 12
#define R_MISO 13
#define R_MOSI 11
#define R_CS 10
#define R_RST 5
#define R_DIO1 1
#define R_BUSY 4
#define R_TCXO 1.8
#define R_SX1262 1
#elif defined(BOARD_TBEAM_V1_SX1262)      // ESP32 + SX1262
#define R_SCK 5
#define R_MISO 19
#define R_MOSI 27
#define R_CS 18
#define R_RST 23
#define R_DIO1 33
#define R_BUSY 32
#define R_TCXO 1.8
#define R_SX1262 1
#elif defined(BOARD_TBEAM_V1_SX1276)      // ESP32 + SX1276
#define R_SCK 5
#define R_MISO 19
#define R_MOSI 27
#define R_CS 18
#define R_RST 23
#define R_DIO0 26
#define R_DIO1 33
#else
#error "Definir BOARD_TBEAM_SUPREME, BOARD_TBEAM_V1_SX1262 o BOARD_TBEAM_V1_SX1276"
#endif

LoRaRadioInterface::LoRaRadioInterface(const ParamsRadio& p) : InterfaceImpl("LoRaRadio"), _p(p) {
    _IN = true;
    _OUT = true;
    _bitrate = (uint32_t)((double)_p.sf * ((4.0 / _p.cr) / (pow(2, _p.sf) / _p.ancho_banda_khz)) * 1000.0);
    _HW_MTU = 508;
}

LoRaRadioInterface::~LoRaRadioInterface() { stop(); }

bool LoRaRadioInterface::start() {
    _online = false;
    SPI.begin(R_SCK, R_MISO, R_MOSI);
#if defined(R_SX1262)
    _modulo = new Module(R_CS, R_DIO1, R_RST, R_BUSY, SPI);
    SX1262* chip = new SX1262(_modulo);
    _radio = chip;
    int estado = chip->begin(_p.frecuencia_mhz, _p.ancho_banda_khz, _p.sf, _p.cr,
                             RADIOLIB_SX126X_SYNC_WORD_PRIVATE, _p.potencia_dbm, 18, R_TCXO, false);
    if (estado == RADIOLIB_ERR_NONE) estado = chip->setDio2AsRfSwitch(true);
#else
    _modulo = new Module(R_CS, R_DIO0, R_RST, R_DIO1, SPI);
    SX1276* chip = new SX1276(_modulo);
    _radio = chip;
    int estado = chip->begin(_p.frecuencia_mhz, _p.ancho_banda_khz, _p.sf, _p.cr,
                             RADIOLIB_SX127X_SYNC_WORD, _p.potencia_dbm, 18, 0);
    if (estado == RADIOLIB_ERR_NONE) estado = chip->setCRC(true);   // RNode exige CRC
#endif
    if (estado != RADIOLIB_ERR_NONE) {
        ERRORF("LoRa: fallo al iniciar (código %d)", estado);
        return false;
    }
    _radio->startReceive();
    _online = true;
    return true;
}

void LoRaRadioInterface::stop() {
    if (_radio) _radio->standby();
    _online = false;
}

void LoRaRadioInterface::dormir_transceptor() {
    if (_radio) _radio->sleep();
    _online = false;
}

void LoRaRadioInterface::loop() {
    if (!_online || !_radio->checkIrq(RADIOLIB_IRQ_RX_DONE)) return;
    size_t n = _radio->getPacketLength();
    uint8_t buf[255];
    int estado = _radio->readData(buf, n);
    if (estado == RADIOLIB_ERR_NONE && n > 1) {
        if (_envoltura) {
            _envoltura->r_stat_rssi(_radio->getRSSI());
            _envoltura->r_stat_snr(_radio->getSNR());
        }
        uint8_t hdr = buf[0];
        uint8_t seq = hdr & HEADER_SEQ_MASK;
        if (hdr & HEADER_SPLIT) {
            if (_rx_seq == SEQ_UNSET || _rx_seq != seq) {
                _rx_seq = seq;
                _buffer.clear();
                _buffer.append(buf + 1, n - 1);
            } else {
                _buffer.append(buf + 1, n - 1);
                _rx_seq = SEQ_UNSET;
                InterfaceImpl::handle_incoming(_buffer);
            }
        } else {
            _rx_seq = SEQ_UNSET;
            _buffer.clear();
            _buffer.append(buf + 1, n - 1);
            InterfaceImpl::handle_incoming(_buffer);
        }
    }
    _radio->startReceive();
}

bool LoRaRadioInterface::transmitir_trama(const uint8_t* buf, size_t n) {
    // Escuchar antes de hablar: detección de actividad (CAD) con espera aleatoria
    for (int intento = 0; intento < 6; intento++) {
        if (_radio->scanChannel() != RADIOLIB_LORA_DETECTED) break;
        delay(40 + Cryptography::randomnum(200));
    }
    return _radio->transmit(buf, n) == RADIOLIB_ERR_NONE;
}

bool LoRaRadioInterface::send_outgoing(const Bytes& data) {
    bool ok = true;
    if (_online) {
        uint8_t tx[255];
        uint8_t azar = (uint8_t)Cryptography::randomnum(256) & 0xF0;
        if ((int)data.size() <= LORA_MAX_PAYLOAD) {
            tx[0] = azar;
            memcpy(tx + 1, data.data(), data.size());
            ok = transmitir_trama(tx, data.size() + 1);
        } else {
            uint8_t hdr = azar | HEADER_SPLIT | ((_tx_seq++) & HEADER_SEQ_MASK);
            tx[0] = hdr;
            memcpy(tx + 1, data.data(), LORA_MAX_PAYLOAD);
            ok = transmitir_trama(tx, LORA_MAX_PAYLOAD + 1);
            size_t resto = data.size() - LORA_MAX_PAYLOAD;
            tx[0] = hdr;
            memcpy(tx + 1, data.data() + LORA_MAX_PAYLOAD, resto);
            ok = transmitir_trama(tx, resto + 1) && ok;
        }
        _radio->startReceive();
    }
    InterfaceImpl::handle_outgoing(data);
    return ok;
}

#endif
