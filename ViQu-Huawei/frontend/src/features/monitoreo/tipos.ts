// Tipos de /api/v1/monitoreo/* (central/red_equipos.py). No están en el contrato OpenAPI porque son vistas internas
// de solo lectura para Analista y Tesista, igual que /tesista/*.
import { useQuery } from "@tanstack/react-query";
import { useFuente } from "@/app/datos";

export type Salud = "ok" | "aviso" | "falla" | "inactivo";
export const COLOR_SALUD: Record<Salud, string> = {
  ok: "var(--verde)", aviso: "var(--amarillo)", falla: "var(--rojo)", inactivo: "var(--gris)",
};
export const TEXTO_SALUD: Record<Salud, string> = { ok: "En orden", aviso: "Revisar", falla: "Falla", inactivo: "Sin corrida" };

export interface Pieza { funcion: string; componente: string; precio_clp: number; vida_anios: number; fuente: string }
export type Piezas = Record<"sensor" | "repetidor" | "gateway", Pieza[]>;

export interface Real { nivel_cm: number; lluvia_mm_h: number; humedad_pct: number; vib_um_s: number; temp_c: number | null }
export interface NodoVivo {
  id: number; nombre: string; rol: "sensor" | "relay"; apagado: boolean; soc: number | null; seq: number | null;
  modo_rapido: boolean; estado_gateway: string | null; cable_cortado: boolean; falla_radar: boolean; real: Real | null;
  ultimo: { t: string | null; seq: number; bateria_mv: number | null; entregado: boolean | null; rssi_dbm: number | null; flags: number } | null;
  config: { altura_sensor_cm: number | null; quebrada: string | null; posicion: string | null; km_cauce: number | null;
    cota_m: number | null; lat: number | null; lon: number | null; ilustrativo: boolean; ruta: string[] };
}
export interface Medida { ts: string; crudo: number | null; kalman: number | null; lluvia_mm: number | null; humedad_pct: number | null; atipico: boolean }
export interface Vivo {
  activa: boolean; sana: boolean; caidos: string[]; modo: string | null; situacion: string | null;
  terreno: { suelo: string; isoterma: string; cauce: string; fallas: string[] } | null; terreno_texto: string | null;
  factor: number | null; pausa: boolean; progreso: number | null; inicio: string | null; fin: string | null;
  t_virtual: string | null; aluviones: string[]; info: Record<string, unknown> | null;
  nodos: NodoVivo[];
  gateway: { recibidos?: number; rechazados?: number; duplicados?: number; tramas_enviadas?: number;
    perdidas_en_el_aire?: number; alertas?: number; ultima_alerta?: { cambio?: string; mensaje?: string } | null } | null;
  enlace: { sin_enlace?: boolean; sin_satelite?: boolean; camino?: string; pendientes?: number; entregados?: number;
    satelite?: { mensajes?: number; bytes?: number; ultimo?: { tipo: string; bytes: number; t: number } | null } } | null;
  central: { ciclo?: number; ultimo?: number; error?: string | null; tiempos_s?: Record<string, number>; bronze_vivo?: number; vivo?: boolean };
  medido: Record<string, Medida[]>;
  umbrales: { amarillo_cm: number; rojo_cm: number };
  fase: { id: string; nombre?: string; texto?: string };
  piezas: Piezas;
}

export interface Radio { rssi: number | null; snr: number | null; saltos: number | null; pdr: number | null;
  bateria_mv: number | null; tramas: number | null; lat_p50_s: number | null; ultima: string | null }
export interface EquipoTopo { id: number; nombre: string; rol: "sensor" | "relay"; via: number[]; via_respaldo: number[] | null;
  quebrada: string | null; cliente: string; ilustrativo: boolean; cota_m: number | null; radio: Radio | null }
export interface PuntoPerfil { km: number; terreno_m: number; linea_m: number; fresnel_inf_m: number }
export interface Enlace { a: number; b: number; nombre: string; d_km: number; perdida_db: number; margen_db: number | null;
  despeje_fresnel: number | null; linea_de_vista: boolean; usado: boolean; perfil: PuntoPerfil[] | null }
export interface Topologia {
  fase: { id: string; nombre?: string; texto?: string }; equipos: EquipoTopo[]; enlaces: Enlace[];
  pila: { equipo: string; aplicacion: string; reticulum: string; interfaz: string; energia: string }[];
  radio: { frecuencia_mhz: number; ancho_banda_khz: number; sf: number; cr: number; potencia_dbm: number;
    ganancia_antena_dbi: number; pire_dbm: number; pire_max_dbm: number; margen_min_db: number };
  gateway: { nombre: string };
}

export interface Campo { campo: string; offset: number; largo: number; hex: string; crudo: number; valor: string;
  unidad: string; descripcion: string; color: string }
export interface Desglose { node_id: number; registrado: boolean; nombre: string | null; hex: string; campos: Campo[];
  flags: { bit: number; mascara: string; nombre: string }[]; reservados: boolean; mac_ok: boolean | null;
  aire: { reticulum_b: number; via_repetidor_b: number } }
export interface TramaReciente { node_id: number; seq: number; rx: string; flags: string; rssi_dbm: number | null; hex: string }

export interface Etapa { id: string; nombre: string; archivo: string; que: string; salud: Salud; metricas: string[] }
export interface Camino {
  activa: boolean; hora: string; etapas: Etapa[]; central_error: string | null;
  indicadores: { nombre: string; valor: string; meta: string; salud: Salud }[];
  recorrido: { node_id: number; seq: number; pasos: { etapa: string; ts: string | null; detalle: string; reloj: string;
    desde_medicion_s: number | null }[] } | null;
}

/** Consulta a /monitoreo/<ruta>, repetida cada `cada` ms (0 = una vez). */
export function useMonitoreo<T>(ruta: string, cada = 0, activo = true) {
  const fuente = useFuente();
  return useQuery({
    queryKey: ["monitoreo", ruta], queryFn: () => fuente.monitoreo(ruta) as Promise<T>, enabled: activo,
    refetchInterval: cada || false, staleTime: cada ? 0 : 60_000, placeholderData: (p) => p,
  });
}

export const nn = (id: number) => (id === 0 ? "Gateway" : id < 0 ? "Central" : `N${String(id).padStart(2, "0")}`);
export const corto = (nombre: string) => (nombre.split(" (")[0] ?? "").split(" · ")[0] ?? "";
