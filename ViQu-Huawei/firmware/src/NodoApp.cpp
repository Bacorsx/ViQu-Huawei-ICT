#include "NodoApp.h"

#include <microStore/FileSystem.h>
#include <microStore/Adapters/UniversalFileSystem.h>

#include <algorithm>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>

namespace edge {

static const char* ARCHIVO_IDENTIDAD = "identidad_nodo";
static NodoApp* g_app = nullptr;
static RNS::Bytes g_hash_tofu;

// Si no se fijó el hash del gateway, se acepta el primer anuncio de
// edgeiot.telemetria (confianza en el primer uso). En terreno conviene fijarlo.
class AnuncioGateway : public RNS::AnnounceHandler {
public:
    AnuncioGateway() : RNS::AnnounceHandler("edgeiot.telemetria") {}
    void received_announce(const RNS::Bytes& destino, const RNS::Identity& id, const RNS::Bytes& app_data) override {
        if (g_hash_tofu.size() == 0) g_hash_tofu = destino;
    }
};
static RNS::HAnnounceHandler g_anuncios(new AnuncioGateway());

NodoApp::NodoApp(Hal& hal, RNS::Interface& interfaz, const ConfigNodo& cfg)
    : _hal(hal), _interfaz(interfaz), _cfg(cfg) {
    snprintf(_etiqueta, sizeof(_etiqueta), "N%02u", (unsigned)cfg.node_id);
    _intervalo = cfg.intervalo_normal_s;
    g_app = this;
}

void NodoApp::logf(const char* fmt, ...) {
    char cuerpo[200];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(cuerpo, sizeof(cuerpo), fmt, ap);
    va_end(ap);
    char linea[240];
    snprintf(linea, sizeof(linea), "[%s t=%lu] %s", _etiqueta, (unsigned long)_hal.ahora(), cuerpo);
    _hal.log(linea);
}

bool NodoApp::iniciar() {
    _reserva = _hal.cargar_reserva_seq();
    if (!_hal.cargar_estado(_e) || _e.magia != MAGIA_ESTADO) {
        // arranque en frío (o estado corrupto): el seq sigue desde la reserva, que nunca se usó
        _e = EstadoPersistente();
        _e.magia = MAGIA_ESTADO;
        _e.seq = _reserva;
        logf("ARRANQUE EN FRIO seq desde la reserva %lu", (unsigned long)_reserva);
    }
    if (_e.seq > _reserva) _reserva = _e.seq;

    // Almacenamiento para rutas, identidades conocidas y la identidad propia
    microStore::FileSystem fs{microStore::Adapters::UniversalFileSystem()};
    fs.init();
    RNS::Utilities::OS::register_filesystem(fs);

    // Interfaz de radio (LoRa real o virtual) registrada en el transporte
    _interfaz.mode(RNS::Type::Interface::MODE_FULL);
    RNS::Transport::register_interface(_interfaz);
    if (!_interfaz.start()) {
        logf("ERROR no se pudo iniciar la interfaz de radio");
        return false;
    }

    _rns = RNS::Reticulum();
    _rns.transport_enabled(_cfg.rol == ROL_REPETIDOR);    // el repetidor enruta tráfico ajeno
    _rns.start();
    RNS::Transport::register_announce_handler(g_anuncios);

    // Identidad propia persistente (su hash identifica al nodo en la malla)
    _identidad = RNS::Identity::from_file(ARCHIVO_IDENTIDAD);
    if (!_identidad) {
        _identidad = RNS::Identity();
        _identidad.to_file(ARCHIVO_IDENTIDAD);
    }
    _dest_local = RNS::Destination(_identidad, RNS::Type::Destination::IN, RNS::Type::Destination::SINGLE,
                                   _cfg.app.c_str(), _cfg.rol == ROL_SENSOR ? "nodo.sensor" : "nodo.repetidor");

    if (!_cfg.hash_gateway_hex.empty()) {
        _hash_gateway.assignHex(_cfg.hash_gateway_hex.c_str());
    }
    logf("INICIO rol=%s destino_propio=%s gateway=%s",
         _cfg.rol == ROL_SENSOR ? "sensor" : "repetidor", _dest_local.hash().toHex().c_str(),
         _hash_gateway.size() ? _hash_gateway.toHex().c_str() : "(TOFU)");
    return true;
}

void NodoApp::bombear(uint32_t ms) {
    double fin = RNS::Utilities::OS::time() + ms / 1000.0;
    do {
        _rns.loop();
        RNS::Utilities::OS::sleep(0.005);
    } while (RNS::Utilities::OS::time() < fin);
}

void NodoApp::persistir() {
    _hal.guardar_estado(_e);
    RNS::Transport::persist_data();
}

bool NodoApp::destino_gateway_listo() {
    if (_hash_gateway.size() == 0) {
        if (g_hash_tofu.size() == 0) return false;
        _hash_gateway = g_hash_tofu;
        logf("TOFU gateway=%s (fijarlo en la configuración)", _hash_gateway.toHex().c_str());
    }
    if (_dest_gateway) return true;
    RNS::Identity id = RNS::Identity::recall(_hash_gateway);
    if (!id) return false;
    RNS::Destination d(id, RNS::Type::Destination::OUT, RNS::Type::Destination::SINGLE, _cfg.app.c_str(), "telemetria");
    if (d.hash() != _hash_gateway) {
        logf("ERROR el hash del gateway no corresponde a edgeiot.telemetria");
        return false;
    }
    _dest_gateway = d;
    return true;
}

bool NodoApp::asegurar_ruta(uint32_t timeout_ms) {
    if (_hash_gateway.size() && RNS::Transport::has_path(_hash_gateway) && destino_gateway_listo()) return true;
    if (_hash_gateway.size()) {
        RNS::Transport::request_path(_hash_gateway);
        logf("RUTA solicitada");
    }
    double fin = RNS::Utilities::OS::time() + timeout_ms / 1000.0;
    while (RNS::Utilities::OS::time() < fin) {
        _rns.loop();
        if (_hash_gateway.size() == 0) destino_gateway_listo();
        if (_hash_gateway.size() && RNS::Transport::has_path(_hash_gateway) && destino_gateway_listo()) {
            logf("RUTA ok saltos=%u", (unsigned)RNS::Transport::hops_to(_hash_gateway));
            return true;
        }
        RNS::Utilities::OS::sleep(0.01);
    }
    return false;
}

uint32_t NodoApp::nuevo_seq() {
    uint32_t s = _e.seq++;
    if (_e.seq >= _reserva) {                         // se acabó el bloque reservado: reservar el siguiente
        _reserva = _e.seq + _cfg.reserva_seq;
        _hal.guardar_reserva_seq(_reserva);
    }
    return s;
}

static bool es_critica(const uint8_t* trama) {
    uint16_t f = (uint16_t(trama[18]) << 8) | trama[19];
    return f & (FLAG_TRIP_WIRE | FLAG_VIB_ROJO);
}

bool NodoApp::enviar_con_prueba(const uint8_t* trama) {
    // El gateway devuelve prueba de entrega solo para las tramas críticas (PROVE_APP en gateway/rns_gateway.py)
    for (uint8_t intento = 0; intento < _cfg.reintentos_criticos; intento++) {
        if (intento) bombear(500 + _hal.aleatorio(_cfg.espera_max_tx_ms));
        RNS::Packet p(_dest_gateway, RNS::Bytes(trama, LARGO_MENSAJE));
        RNS::PacketReceipt r = p.receipt_send();
        double fin = RNS::Utilities::OS::time() + _cfg.espera_prueba_ms / 1000.0;
        while (r && r.status() == RNS::Type::PacketReceipt::SENT && RNS::Utilities::OS::time() < fin) {
            _rns.loop();
            RNS::Utilities::OS::sleep(0.01);
        }
        if (r && r.status() == RNS::Type::PacketReceipt::DELIVERED) {
            logf("ENTREGADA seq=%lu intento=%u", (unsigned long)seq_de(trama), (unsigned)(intento + 1));
            return true;
        }
        logf("SIN_PRUEBA seq=%lu intento=%u", (unsigned long)seq_de(trama), (unsigned)(intento + 1));
    }
    return false;
}

void NodoApp::encolar(const Lectura& l) {
    uint8_t msg[LARGO_MENSAJE];
    codificar(l, _cfg.clave_nodo, msg);
    if (_e.n_pend == EstadoPersistente::MAX_PEND) {      // búfer lleno: se descarta la más antigua
        memmove(_e.pendientes[0], _e.pendientes[1], (EstadoPersistente::MAX_PEND - 1) * LARGO_MENSAJE);
        _e.n_pend--;
        logf("BUFER lleno, se descarta la lectura más antigua");
    }
    memcpy(_e.pendientes[_e.n_pend++], msg, LARGO_MENSAJE);
}

void NodoApp::enviar_pendientes() {
    if (_e.n_pend == 0) return;
    if (!asegurar_ruta(_cfg.espera_ruta_ms)) {
        logf("SIN_RUTA pendientes=%u", (unsigned)_e.n_pend);
        return;
    }
    bombear(_hal.aleatorio(_cfg.espera_max_tx_ms));   // espera aleatoria: evita que dos nodos choquen en el aire
    uint8_t n = std::min<uint8_t>(_e.n_pend, _cfg.max_envios_por_ciclo);
    for (uint8_t i = 0; i < n; i++) {
        if (es_critica(_e.pendientes[i])) {
            enviar_con_prueba(_e.pendientes[i]);      // si no llega la prueba igual sale de la cola: el gateway la deduplica
        } else {
            RNS::Packet(_dest_gateway, RNS::Bytes(_e.pendientes[i], LARGO_MENSAJE)).send();
        }
        uint32_t seq = seq_de(_e.pendientes[i]);
        logf("TX seq=%lu saltos=%u pendientes=%u", (unsigned long)seq,
             (unsigned)RNS::Transport::hops_to(_hash_gateway), (unsigned)(_e.n_pend - i - 1));
        bombear(40);
    }
    memmove(_e.pendientes[0], _e.pendientes[n], (_e.n_pend - n) * LARGO_MENSAJE);
    _e.n_pend -= n;
}

void NodoApp::anunciar_si_corresponde(uint32_t ahora) {
    if (_e.ultimo_anuncio != 0 && ahora - _e.ultimo_anuncio < _cfg.anuncio_cada_s) return;
    char app_data[24];
    snprintf(app_data, sizeof(app_data), "%s|%s", _etiqueta, _cfg.rol == ROL_SENSOR ? "sensor" : "repetidor");
    _dest_local.announce(RNS::bytesFromString(app_data));
    _e.ultimo_anuncio = ahora;
    logf("ANUNCIO %s", _dest_local.hash().toHex().c_str());
}

void NodoApp::ciclo_sensor() {
    uint32_t t = _hal.ahora();
    _e.ciclos++;

    Lectura l;
    l.node_id = _cfg.node_id;
    l.seq = nuevo_seq();
    l.timestamp = t;
    if (_e.reinicio_pendiente) { l.flags |= FLAG_REINICIO; _e.reinicio_pendiente = false; }
    if (_hal.causa_despertar() == DESPERTAR_EXTERNO) l.flags |= FLAG_DESPERTAR_EXT;

    // Nivel: radar HLK-LD2413; sin eco, JSN-SR04T compensado por el DS18B20 (docs/TRAMA.md §5)
    MedicionNivel mn = _hal.medir_nivel();
    bool ok = mn.ok;
    uint16_t dist = mn.distancia_cm;
    l.distancia_cm = ok ? dist : SIN_ECO;
    if (!ok) l.flags |= FLAG_FALLA_NIVEL;
    if (ok && mn.respaldo) l.flags |= FLAG_NIVEL_RESPALDO;
    if (ok && mn.respaldo && mn.sin_temp) l.flags |= FLAG_SIN_TEMP;
    l.lluvia_mm = _hal.lluvia_mm_desde_ultima_lectura();
    if (l.lluvia_mm > 6553.0f) l.flags |= FLAG_LLUVIA_SATURADA;
    if (l.lluvia_mm >= _cfg.lluvia_rapido_mm) _e.rapido_hasta = t + _cfg.duracion_rapido_s;   // la lluvia acelera
    l.humedad_pct = _hal.humedad_suelo_pct();
    l.bateria_mv = _hal.bateria_mv();
    if (l.bateria_mv < _cfg.bateria_baja_mv) l.flags |= FLAG_BATERIA_BAJA;
    if (_hal.cable_ruptura_cortado()) l.flags |= FLAG_TRIP_WIRE;
    if (!_hal.hora_valida()) l.flags |= FLAG_SIN_HORA;
    else if (_hal.edad_hora_s() > _cfg.hora_vieja_s) l.flags |= FLAG_HORA_VIEJA;

    // Transmisión adaptativa: mediana de las 3 últimas lecturas frente a la anterior,
    // para no reaccionar al ruido ni a ecos espurios del ultrasónico.
    if (ok) {
        if (_e.n_ventana > 3) _e.n_ventana = 3;   // estado RTC corrupto: no leer fuera de la ventana
        if (_e.n_ventana < 3) _e.ventana[_e.n_ventana++] = dist;
        else { _e.ventana[0] = _e.ventana[1]; _e.ventana[1] = _e.ventana[2]; _e.ventana[2] = dist; }
        // mediana de 1 a 3 valores (con 2, el mayor, igual que v[n/2] con la lista ordenada)
        const uint16_t* w = _e.ventana;
        float med = _e.n_ventana == 1 ? w[0]
                  : _e.n_ventana == 2 ? std::max(w[0], w[1])
                  : std::max(std::min(w[0], w[1]), std::min(std::max(w[0], w[1]), w[2]));
        if (_e.mediana_prev >= 0 && (med - _e.mediana_prev > _cfg.umbral_adaptativo_cm ||
                                     _e.mediana_prev - med > _cfg.umbral_adaptativo_cm)) {
            _e.rapido_hasta = t + _cfg.duracion_rapido_s;
        }
        _e.mediana_prev = med;
    }
    // Geófono: la velocidad RMS de la ventana se compara con los umbrales y viaja como dos flags.
    // Sobre el umbral amarillo el nodo pasa además a modo rápido (anticipación sísmica del flujo).
    float vib = -1;
    if (_hal.tiene_vibracion()) {
        vib = _hal.medir_vibracion().vib_um_s;
        if (vib >= _cfg.vib_amarillo_um_s) {
            l.flags |= FLAG_VIB_AMARILLO;
            _e.rapido_hasta = t + _cfg.duracion_rapido_s;
        }
        if (vib >= _cfg.vib_rojo_um_s) l.flags |= FLAG_VIB_ROJO;
    }
    // el corte del cable acelera solo al detectarse: el cable queda cortado hasta que lo reponen y, si no, el nodo
    // quedaría en modo rápido hasta agotar la batería
    bool trip = l.flags & FLAG_TRIP_WIRE;
    if (trip && !_e.trip_previo) _e.rapido_hasta = t + _cfg.duracion_rapido_s;
    _e.trip_previo = trip;

    _rapido = t < _e.rapido_hasta;
    if (_rapido) l.flags |= FLAG_MODO_RAPIDO;
    _intervalo = _rapido ? _cfg.intervalo_rapido_s : _cfg.intervalo_normal_s;

    encolar(l);
    logf("MEDICION seq=%lu dist=%u lluvia=%.1f hum=%.1f vib=%.1f bat=%u flags=0x%04x",
         (unsigned long)l.seq, (unsigned)l.distancia_cm, l.lluvia_mm, l.humedad_pct, vib,
         (unsigned)l.bateria_mv, (unsigned)l.flags);

    _rns.loop();
    anunciar_si_corresponde(t);
    enviar_pendientes();
    bombear(_cfg.ventana_tx_ms);
    persistir();
}

void NodoApp::servicio_repetidor() {
    _rns.loop();
    uint32_t t = _hal.ahora();
    anunciar_si_corresponde(t);
    if (_ultimo_latido == 0 || t - _ultimo_latido >= _cfg.latido_repetidor_s) {
        _ultimo_latido = t;
        Lectura l;
        l.flags = FLAG_REPETIDOR;
        l.node_id = _cfg.node_id;
        l.seq = nuevo_seq();
        l.timestamp = t;
        if (_e.reinicio_pendiente) { l.flags |= FLAG_REINICIO; _e.reinicio_pendiente = false; }
        l.bateria_mv = _hal.bateria_mv();
        if (l.bateria_mv < _cfg.bateria_baja_mv) l.flags |= FLAG_BATERIA_BAJA;
        if (!_hal.hora_valida()) l.flags |= FLAG_SIN_HORA;
        else if (_hal.edad_hora_s() > _cfg.hora_vieja_s) l.flags |= FLAG_HORA_VIEJA;
        encolar(l);
        enviar_pendientes();
        persistir();
    }
}

}  // namespace edge
