// Cliente del servidor Medallón (/api/v1). No transforma datos: los entrega tal como vienen del contrato.
import type { FuenteDatos } from "../fuente";
import type { Beneficio, CatalogoGestion, ConfigGestion, ResultadoGestion } from "@/types/gestion";
import { abrirStream } from "../sse/stream";
import type {
  AlertaOperativa, Calidad, Capas, Contexto, Estado, Evento, FilaAuditoria, FuenteExternaAPI, LineaActa, Perfil,
  Protocolo, Quebrada, Serie, Sesion, Transporte, Trazabilidad,
} from "@/types/dominio";

/** ¿Hay token de sesión en esta ventana? (el rol se recuerda entre aperturas; el token no) */
export function hayToken(): boolean {
  try {
    return !!sessionStorage.getItem("viqu.token");
  } catch {
    return false;
  }
}

export class ErrorApi extends Error {
  constructor(public estado: number, mensaje: string) {
    super(mensaje);
  }
}

export class ApiFuente implements FuenteDatos {
  readonly tipo = "api" as const;
  private token: string | null = null;

  constructor(private base = "./api/v1") {
    try {
      this.token = sessionStorage.getItem("viqu.token");
    } catch {
      this.token = null;
    }
  }

  private async pedir<T>(ruta: string, init?: RequestInit): Promise<T> {
    const r = await fetch(`${this.base}${ruta}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(this.token ? { Authorization: `Bearer ${this.token}` } : {}),
        ...(init?.headers ?? {}),
      },
    });
    if (!r.ok) {
      let msg = r.statusText;
      try {
        msg = (await r.json()).detail ?? msg;
      } catch {
        /* sin cuerpo */
      }
      if (r.status === 401 && !ruta.startsWith("/sesion")) {
        // sesión vencida, revocada o ausente: se borra y se vuelve a la portada (nunca queda en «Inicia sesión»)
        this.token = null;
        try {
          sessionStorage.removeItem("viqu.token");
        } catch {
          /* sin almacenamiento */
        }
        window.dispatchEvent(new CustomEvent("viqu:sesion-vencida", { detail: msg }));
      }
      throw new ErrorApi(r.status, msg);
    }
    return r.json() as Promise<T>;
  }

  contexto = () => this.pedir<Contexto>("/contexto");
  quebradas = () => this.pedir<Quebrada[]>("/quebradas");
  capas = (qid: string) => this.pedir<Capas>(`/quebradas/${encodeURIComponent(qid)}/capas`);
  perfil = (qid: string) => this.pedir<Perfil>(`/quebradas/${encodeURIComponent(qid)}/perfil`);
  estado = () => this.pedir<Estado>("/estado");
  series = (ids: number[], horas: number, variables: string[]) =>
    this.pedir<Serie[]>(`/series?estaciones=${ids.join(",")}&horas=${horas}&variables=${variables.join(",")}`);
  alertas = (limite = 100) => this.pedir<AlertaOperativa[]>(`/alertas?limite=${limite}`);
  protocolo = () => this.pedir<Protocolo>("/protocolo");
  registrarActa = (accion: string, nota: string) =>
    this.pedir<LineaActa>("/protocolo/acta", { method: "POST", body: JSON.stringify({ accion, nota }) });
  eventos = () => this.pedir<Evento[]>("/eventos");
  fuentes = () => this.pedir<FuenteExternaAPI[]>("/fuentes");
  transporte = () => this.pedir<Transporte>("/transporte");
  calidad = () => this.pedir<Calidad>("/calidad");
  auditoria = (nodeId: number | null, horas: number) =>
    this.pedir<FilaAuditoria[]>(`/auditoria?horas=${horas}${nodeId == null ? "" : `&node_id=${nodeId}`}`);
  trazabilidad = (nodeId: number, seq: number) => this.pedir<Trazabilidad>(`/trazabilidad?node_id=${nodeId}&seq=${seq}`);

  async sesion(datos: { rol?: string; nombre?: string; usuario?: string; clave?: string }) {
    const s = await this.pedir<Sesion>("/sesion", { method: "POST", body: JSON.stringify(datos) });
    this.token = s.token;
    try {
      sessionStorage.setItem("viqu.token", s.token);
    } catch {
      /* navegador sin almacenamiento: la sesión dura lo que la pestaña */
    }
    return s;
  }

  async salir() {
    try {
      await this.pedir("/sesion/salir", { method: "POST" });
    } catch {
      /* sin conexión: igual se borra la sesión local */
    }
    this.token = null;
    try {
      sessionStorage.removeItem("viqu.token");
    } catch {
      /* sin almacenamiento */
    }
  }
  catalogo = () => this.pedir<{ consultado: string; fuentes: import("../fuente").FuenteCatalogo[] }>("/catalogo");
  gestionCatalogo = () => this.pedir<CatalogoGestion>("/gestion/catalogo");
  gestionCalcular = (cfg: ConfigGestion) =>
    this.pedir<ResultadoGestion>("/gestion/calcular", { method: "POST", body: JSON.stringify(cfg) });
  gestionBeneficio = (cfg: ConfigGestion, franja_m: number, pesos: Record<string, number>) =>
    this.pedir<Beneficio>("/gestion/beneficio", { method: "POST", body: JSON.stringify({ config: cfg, franja_m, pesos }) });
  gestionEscenarios = () => this.pedir<{ nombre: string; config: ConfigGestion }[]>("/gestion/escenarios");
  gestionGuardar = (nombre: string, cfg: ConfigGestion) =>
    this.pedir<{ nombre: string }>("/gestion/escenarios", { method: "POST", body: JSON.stringify({ nombre, config: cfg }) });
  simulacionControl = (accion: string, factor?: number) =>
    this.pedir<unknown>("/sistema/simulacion", { method: "POST", body: JSON.stringify({ accion, factor }) });
  tesista = (parte: "simulacion" | "medallon" | "visualizacion") => this.pedir<unknown>(`/tesista/${parte}`);
  monitoreo = (ruta: string) => this.pedir<unknown>(`/monitoreo/${ruta}`);
  borde = () => this.pedir<import("@/types/borde").EstadoGateway>("/borde");
  bordePerfiles = () => this.pedir<{ activo: string; perfiles: import("@/types/borde").PerfilSitio[] }>("/borde/perfiles");
  accesos = () => this.pedir<Awaited<ReturnType<FuenteDatos["accesos"]>>>("/accesos?limite=300");

  suscribir(alEstado: (e: Estado) => void, alConexion: (c: "conectado" | "reconectando" | "sin_conexion") => void,
            alError?: (mensaje: string | null) => void) {
    return abrirStream(`${this.base}/stream`, alEstado, alConexion, () => this.estado(), alError);
  }
}
