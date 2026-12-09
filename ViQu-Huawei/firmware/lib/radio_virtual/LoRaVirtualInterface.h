// Interfaz LoRa virtual para la simulación en PC.
//
// Reemplaza a LoRaRadioInterface (RadioLib + SX1262/SX1276) y entrega cada
// paquete Reticulum al "medio LoRa virtual" (simulacion/medio_lora.py), que
// calcula el tiempo en el aire, las pérdidas por trayecto, las colisiones y
// el half-duplex, y lo entrega a los radios vecinos con su RSSI y SNR.
//
// Protocolo con el medio (UDP):
//   nodo  -> medio: 'H' id                 registro
//                   'T' id paquete         transmitir
//                   'S' id 0|1             radio dormida | escuchando
//   medio -> nodo : 'R' rssi(f32) snr(f32) paquete
#pragma once

#include <microReticulum/Interface.h>
#include <microReticulum/Bytes.h>

#include <netinet/in.h>
#include <functional>
#include <string>

class LoRaVirtualInterface : public RNS::InterfaceImpl {
public:
    LoRaVirtualInterface(uint8_t radio_id, const std::string& host_medio, int puerto_medio,
                         int sf = 10, float bw_khz = 125.0f, int cr = 5);
    virtual ~LoRaVirtualInterface();

    virtual bool start();
    virtual void stop();
    virtual void loop();
    virtual std::string toString() const { return "LoRaVirtual[" + std::to_string(_radio_id) + "]"; }

    // Equivalente a poner el SX1262 en sleep durante el deep sleep del ESP32.
    void radio_activa(bool activa);

    // La envoltura RNS::Interface expone los setters de RSSI/SNR que Transport copia al paquete
    void envoltura(RNS::Interface* i) { _envoltura = i; }

    // Para la contabilidad de energía de la HAL simulada
    std::function<void(size_t, float)> al_transmitir;

    static float tiempo_aire_s(size_t bytes, int sf, float bw_khz, int cr);

protected:
    virtual bool send_outgoing(const RNS::Bytes& data);

private:
    void enviar_control(char tipo, const uint8_t* datos, size_t n);
    uint8_t _radio_id;
    std::string _host;
    int _puerto;
    int _sf, _cr;
    float _bw;
    int _socket = -1;
    sockaddr_in _medio{};
    RNS::Bytes _buffer;
    bool _activa = true;
    RNS::Interface* _envoltura = nullptr;
};
