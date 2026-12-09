// Interfaz LoRa real para el T-Beam (RadioLib), compatible con RNode.
//
// Basada en examples/common/lora_interface de microReticulum, con:
//  * placas T-Beam Supreme (ESP32-S3 + SX1262) y T-Beam v1.x (SX1262 o SX1276);
//  * parámetros de radio configurables (los mismos que usa el medio virtual);
//  * RSSI/SNR de cada paquete entregados a Reticulum;
//  * escucha antes de transmitir (CAD) para reducir colisiones;
//  * sleep del transceptor para el deep sleep del ESP32.
// El encabezado de 1 byte y la división en dos tramas siguen el formato de
// RNode, por lo que el gateway puede usar un T-Beam con firmware RNode.
#pragma once

#ifdef ARDUINO

#include <microReticulum/Interface.h>
#include <microReticulum/Bytes.h>
#include <RadioLib.h>
#include <SPI.h>

struct ParamsRadio {
    float frecuencia_mhz = 915.0;   // banda ISM; verificar canal y potencia permitidos por SUBTEL
    float ancho_banda_khz = 125.0;
    int   sf = 10;
    int   cr = 5;
    int   potencia_dbm = 17;
};

class LoRaRadioInterface : public RNS::InterfaceImpl {
public:
    explicit LoRaRadioInterface(const ParamsRadio& p);
    virtual ~LoRaRadioInterface();
    virtual bool start();
    virtual void stop();
    virtual void loop();
    virtual std::string toString() const { return "LoRaRadio[SF" + std::to_string(_p.sf) + "]"; }

    void envoltura(RNS::Interface* i) { _envoltura = i; }
    void dormir_transceptor();

    static constexpr uint8_t HEADER_SPLIT = 0x08;
    static constexpr uint8_t HEADER_SEQ_MASK = 0x07;
    static constexpr uint8_t SEQ_UNSET = 0xFF;
    static constexpr int LORA_MAX_PAYLOAD = 254;

protected:
    virtual bool send_outgoing(const RNS::Bytes& data);

private:
    bool transmitir_trama(const uint8_t* buf, size_t n);
    ParamsRadio _p;
    PhysicalLayer* _radio = nullptr;
    Module* _modulo = nullptr;
    RNS::Interface* _envoltura = nullptr;
    RNS::Bytes _buffer;
    uint8_t _rx_seq = SEQ_UNSET;
    uint8_t _tx_seq = 0;
};

#endif
