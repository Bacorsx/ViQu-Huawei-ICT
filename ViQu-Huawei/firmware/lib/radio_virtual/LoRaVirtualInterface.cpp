#include "LoRaVirtualInterface.h"

#include <microReticulum/Log.h>

#include <arpa/inet.h>
#include <netdb.h>
#include <sys/socket.h>
#include <unistd.h>
#include <cmath>
#include <cstring>

using namespace RNS;

LoRaVirtualInterface::LoRaVirtualInterface(uint8_t radio_id, const std::string& host, int puerto, int sf, float bw_khz, int cr)
    : InterfaceImpl("LoRaVirtual"), _radio_id(radio_id), _host(host), _puerto(puerto), _sf(sf), _cr(cr), _bw(bw_khz) {
    _IN = true;
    _OUT = true;
    // misma fórmula de tasa que RNodeInterface / LoRaInterface
    _bitrate = (uint32_t)((double)_sf * ((4.0 / _cr) / (std::pow(2, _sf) / _bw)) * 1000.0);
    _HW_MTU = 508;
}

LoRaVirtualInterface::~LoRaVirtualInterface() { stop(); }

float LoRaVirtualInterface::tiempo_aire_s(size_t bytes, int sf, float bw_khz, int cr) {
    // Semtech AN1200.13; un byte extra de cabecera estilo RNode
    double ts = std::pow(2.0, sf) / (bw_khz * 1000.0);
    int de = (sf >= 11 && bw_khz <= 125.0f) ? 1 : 0;
    double n = 8 + std::max(std::ceil((8.0 * (bytes + 1) - 4.0 * sf + 28 + 16) / (4.0 * (sf - 2 * de))) * cr, 0.0);
    return (float)((8 + 4.25) * ts + n * ts);
}

bool LoRaVirtualInterface::start() {
    _socket = socket(AF_INET, SOCK_DGRAM, 0);
    if (_socket < 0) return false;
    sockaddr_in local{};
    local.sin_family = AF_INET;
    local.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    local.sin_port = 0;   // puerto efímero; el medio lo aprende del registro
    if (bind(_socket, (sockaddr*)&local, sizeof(local)) < 0) return false;
    _medio.sin_family = AF_INET;
    _medio.sin_port = htons(_puerto);
    if (inet_aton(_host.c_str(), &_medio.sin_addr) == 0) {
        hostent* h = gethostbyname(_host.c_str());
        if (!h) return false;
        memcpy(&_medio.sin_addr, h->h_addr_list[0], sizeof(in_addr));
    }
    enviar_control('H', nullptr, 0);
    _online = true;
    return true;
}

void LoRaVirtualInterface::stop() {
    if (_socket >= 0) close(_socket);
    _socket = -1;
    _online = false;
}

void LoRaVirtualInterface::enviar_control(char tipo, const uint8_t* datos, size_t n) {
    uint8_t buf[600];
    buf[0] = (uint8_t)tipo;
    buf[1] = _radio_id;
    if (n) memcpy(buf + 2, datos, n);
    sendto(_socket, buf, n + 2, 0, (sockaddr*)&_medio, sizeof(_medio));
}

void LoRaVirtualInterface::radio_activa(bool activa) {
    _activa = activa;
    uint8_t v = activa ? 1 : 0;
    enviar_control('S', &v, 1);
    if (activa) {   // lo que llegó mientras dormía no se escuchó: se descarta
        uint8_t tmp[600];
        while (recv(_socket, tmp, sizeof(tmp), MSG_DONTWAIT) > 0) {}
    }
}

void LoRaVirtualInterface::loop() {
    if (!_online || !_activa) return;
    uint8_t buf[600];
    while (true) {
        ssize_t n = recv(_socket, buf, sizeof(buf), MSG_DONTWAIT);
        if (n <= 9 || buf[0] != 'R') break;
        uint32_t r, s;
        memcpy(&r, buf + 1, 4);
        memcpy(&s, buf + 5, 4);
        r = ntohl(r);
        s = ntohl(s);
        float rssi, snr;
        memcpy(&rssi, &r, 4);
        memcpy(&snr, &s, 4);
        if (_envoltura) {
            _envoltura->r_stat_rssi(rssi);
            _envoltura->r_stat_snr(snr);
        }
        _buffer.assign(buf + 9, (size_t)n - 9);
        InterfaceImpl::handle_incoming(_buffer);
    }
}

bool LoRaVirtualInterface::send_outgoing(const Bytes& data) {
    if (_online && _activa) {
        enviar_control('T', data.data(), data.size());
        if (al_transmitir) al_transmitir(data.size() + 1, tiempo_aire_s(data.size(), _sf, _bw, _cr));
    }
    InterfaceImpl::handle_outgoing(data);
    return true;
}
