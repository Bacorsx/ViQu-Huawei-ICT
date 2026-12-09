// Fuente de datos única del visualizador. Hay dos implementaciones con EXACTAMENTE el mismo contrato:
//   ApiFuente  → el servidor Medallón (local o nube) por REST + SSE (modo operativo o simulación del servidor)
//   MockFuente → fixtures grabadas del mismo contrato (modo demo/feria, sin servidor)
// Se elige una sola vez al arrancar: nunca se mezclan datos reales con simulados.
import type { Beneficio, CatalogoGestion, ConfigGestion, ResultadoGestion } from "@/types/gestion";
import type { EstadoGateway, PerfilSitio } from "@/types/borde";
import type {
  AlertaOperativa, Calidad, Capas, Contexto, Estado, Evento, FilaAuditoria, FuenteExternaAPI, LineaActa, Perfil,
  Protocolo, Quebrada, Serie, Sesion, Transporte, Trazabilidad,
} from "@/types/dominio";

export type EstadoConexion = "conectado" | "reconectando" | "sin_conexion";

export interface FuenteCatalogo {
  id: string; nombre: string; institucion: string; pais: string; ambito: "chile" | "internacional"; tipo: string;
  variables: string; cobertura: string; acceso: string; licencia: string; url: string; uso_viqu: string;
  integracion: "en_vivo" | "descarga" | "catalogo"; nota?: string; estado_vivo?: string; detalle_vivo?: string;
}

export interface FuenteDatos {
  readonly tipo: "api" | "demo";
  contexto(): Promise<Contexto>;
  quebradas(): Promise<Quebrada[]>;
  capas(qid: string): Promise<Capas>;
  perfil(qid: string): Promise<Perfil>;
  estado(): Promise<Estado>;
  series(ids: number[], horas: number, variables: string[]): Promise<Serie[]>;
  alertas(limite?: number): Promise<AlertaOperativa[]>;
  protocolo(): Promise<Protocolo>;
  registrarActa(accion: string, nota: string): Promise<LineaActa>;
  eventos(): Promise<Evento[]>;
  fuentes(): Promise<FuenteExternaAPI[]>;
  transporte(): Promise<Transporte>;
  calidad(): Promise<Calidad>;
  auditoria(nodeId: number | null, horas: number): Promise<FilaAuditoria[]>;
  trazabilidad(nodeId: number, seq: number): Promise<Trazabilidad>;
  sesion(datos: { rol?: string; nombre?: string; usuario?: string; clave?: string }): Promise<Sesion>;
  salir(): Promise<void>;
  simulacionControl(accion: string, factor?: number): Promise<unknown>;
  tesista(parte: "simulacion" | "medallon" | "visualizacion"): Promise<unknown>;
  /** Monitoreo y análisis (red y equipos): vivo, topologia, tramas, decodificar?hex=, documento/trama|hardware, camino. */
  monitoreo(ruta: string): Promise<unknown>;
  /** Pantalla del gateway: semáforo, pronóstico y explicación del borde (GET /borde), y perfiles del modelo. */
  borde(): Promise<EstadoGateway>;
  bordePerfiles(): Promise<{ activo: string; perfiles: PerfilSitio[] }>;
  gestionCatalogo(): Promise<CatalogoGestion>;
  gestionCalcular(cfg: ConfigGestion): Promise<ResultadoGestion>;
  gestionBeneficio(cfg: ConfigGestion, franja_m: number, pesos: Record<string, number>): Promise<Beneficio>;
  gestionEscenarios(): Promise<{ nombre: string; config: ConfigGestion }[]>;
  gestionGuardar(nombre: string, cfg: ConfigGestion): Promise<{ nombre: string }>;
  catalogo(): Promise<{ consultado: string; fuentes: FuenteCatalogo[] }>;
  accesos(): Promise<{ integro: boolean; filas: { ts: string; ip: string; local: boolean; metodo: string; ruta: string; estado: number; quien: string; motivo: string }[] }>;
  /** Estado en vivo. Devuelve la función para cancelar la suscripción. */
  suscribir(alEstado: (e: Estado) => void, alConexion: (c: EstadoConexion) => void,
            alError?: (mensaje: string | null) => void): () => void;
}
