// Modo demo/feria: reproduce escenarios grabados con el MISMO contrato del servidor (herramientas/grabar_contrato.py
// → public/demo/*.json). No hay lógica de negocio aquí: cada cuadro es un /estado real que calculó el servidor.
import type { EstadoConexion, FuenteDatos } from "../fuente";
import type {
  AlertaOperativa, Capas, Contexto, Estado, FuenteExternaAPI, Perfil, Protocolo, Quebrada, Serie, Severidad,
  Transporte,
} from "@/types/dominio";

interface Comun {
  contexto: Contexto;
  quebradas: Quebrada[];
  capas: Capas;
  perfil: Perfil;
  fuentes: FuenteExternaAPI[];
  transporte: Transporte;
  pasos: Record<Severidad, string[]>;
  acciones: Record<Severidad, string>;
  senapred: Record<Severidad, string>;
}

export interface EscenarioDemo {
  clave: string;
  nombre: string;
  texto: string;
  origen: string;
  inicio: string;
  fin: string;
  cuadros: Estado[];
  series: Serie[];
  alertas: AlertaOperativa[];
}

export interface IndiceDemo {
  clave: string;
  nombre: string;
  texto: string;
}

const json = async <T,>(ruta: string): Promise<T> => {
  const r = await fetch(ruta);
  if (!r.ok) throw new Error(`No se pudo cargar ${ruta}`);
  return r.json() as Promise<T>;
};

/** Reloj de reproducción compartido por la vista Demo (play/pausa/velocidad) y la fuente. */
export class RelojDemo {
  indice = 0;
  total = 1;
  pausa = false;
  cuadrosPorSegundo = 5; // 145 cuadros de 5 min (12 h) ≈ 30 s
  private oyentes = new Set<() => void>();
  escuchar(f: () => void) {
    this.oyentes.add(f);
    return () => this.oyentes.delete(f);
  }
  avisar() {
    this.oyentes.forEach((f) => f());
  }
  ir(i: number) {
    this.indice = Math.max(0, Math.min(this.total - 1, i));
    this.avisar();
  }
}

export class MockFuente implements FuenteDatos {
  readonly tipo = "demo" as const;
  readonly reloj = new RelojDemo();
  private comunP: Promise<Comun>;
  private esc: EscenarioDemo | null = null;
  private escP: Promise<EscenarioDemo> | null = null;
  private acta: { ts: string; accion: string; estado: string; usuario: string; rol: string; nota: string }[] = [];

  constructor(private base = "./demo", clave = "catastrofico") {
    this.comunP = json<Comun>(`${base}/comun.json`);
    this.cargar(clave);
  }

  indice = () => json<IndiceDemo[]>(`${this.base}/indice.json`);

  cargar(clave: string) {
    this.escP = json<EscenarioDemo>(`${this.base}/${clave}.json`).then((e) => {
      this.esc = e;
      this.reloj.total = e.cuadros.length;
      this.reloj.ir(0);
      return e;
    });
    return this.escP;
  }

  escenario = () => this.escP!;
  private cuadro(): Estado {
    return this.esc!.cuadros[this.reloj.indice]!;
  }
  private ahora = () => new Date(this.cuadro().hora_servidor).getTime();

  async contexto(): Promise<Contexto> {
    const c = await this.comunP;
    await this.escP;
    return { ...c.contexto, modo: "demo", hora_servidor: this.cuadro().hora_servidor, hora_dato: this.cuadro().hora_dato };
  }
  quebradas = async () => (await this.comunP).quebradas;
  capas = async () => (await this.comunP).capas;
  async perfil(): Promise<Perfil> {
    const c = await this.comunP;
    await this.escP;
    // frente: la estación activa más aguas abajo (lo calculó el servidor al grabar el perfil; aquí solo se elige el
    // cuadro). Sin estación activa no hay frente.
    const est = this.cuadro().estaciones.filter((l) => ["AMARILLO", "ROJO", "ROJO_SC"].includes(l.severidad));
    const km = est
      .map((l) => c.perfil.estaciones.find((e) => e.id === l.node_id)?.km_desembocadura)
      .filter((x): x is number => x != null);
    return { ...c.perfil, frente_km: km.length ? Math.min(...km) : null };
  }
  async estado() {
    await this.escP;
    return this.cuadro();
  }
  async series(ids: number[], horas: number): Promise<Serie[]> {
    const e = await this.escP!;
    const fin = this.ahora();
    const ini = fin - horas * 3600_000;
    return e.series
      .filter((s) => ids.includes(s.node_id))
      .map((s) => {
        const idx = s.ts.map((t, i) => [new Date(t).getTime(), i] as const).filter(([t]) => t > ini && t <= fin);
        return {
          ...s,
          ts: idx.map(([, i]) => s.ts[i]!),
          variables: Object.fromEntries(Object.entries(s.variables).map(([k, v]) => [k, idx.map(([, i]) => v[i] ?? null)])),
        };
      });
  }
  async alertas() {
    const e = await this.escP!;
    return e.alertas.filter((a) => new Date(a.ts).getTime() <= this.ahora()).reverse();
  }
  async protocolo(): Promise<Protocolo> {
    const c = await this.comunP;
    const peor = (await this.estado()).peor;
    return { severidad: peor, senapred: c.senapred[peor], accion: c.acciones[peor], pasos: c.pasos[peor],
             acta: this.acta, acta_integra: true };
  }
  async registrarActa(accion: string, nota: string) {
    const l = { ts: new Date(this.ahora()).toISOString(), accion, estado: (await this.estado()).peor,
                usuario: "Demo", rol: "cogrid", nota };
    this.acta.push(l);
    return l;
  }
  eventos = async () => [];
  fuentes = async () => (await this.comunP).fuentes;
  transporte = async () => (await this.comunP).transporte;
  calidad = async () => ({ brechas: [], flags: {}, cuarentena: {}, atipicos_24h: 0, lecturas_invalidas_24h: 0 });
  auditoria = async () => [];
  trazabilidad = async (): Promise<never> => {
    throw new Error("La trazabilidad Bronce → Plata → Oro necesita el servidor (no está en la demo).");
  };
  sesion = async (d: { rol?: string; nombre?: string }) => ({
    token: "demo", nombre: d.nombre || "Visitante", rol: (d.rol ?? "jefatura") as "jefatura", prototipo: true,
  });

  salir = async () => {};
  private sinServidor = async (): Promise<never> => {
    throw new Error("Gestión necesita el servidor de ViQu (no está en la demo de feria).");
  };
  gestionCatalogo = this.sinServidor;
  simulacionControl = this.sinServidor;
  tesista = this.sinServidor;
  gestionCalcular = this.sinServidor;
  gestionBeneficio = this.sinServidor;
  gestionEscenarios = this.sinServidor;
  gestionGuardar = this.sinServidor;
  monitoreo = async (): Promise<never> => {
    throw new Error("La simulación en vivo y el monitoreo de la red necesitan el servidor de ViQu (no están en la demo de feria).");
  };
  catalogo = async () => ({ consultado: "", fuentes: [] });
  accesos = async () => ({ integro: true, filas: [] });
  borde = async () => ({
    disponible: false,
    aviso: "La pantalla del gateway muestra el borde en vivo: necesita el servidor de ViQu (no está en la demo de feria).",
  });
  bordePerfiles = async () => ({ activo: "quebrada", perfiles: [] });

  suscribir(alEstado: (e: Estado) => void, alConexion: (c: EstadoConexion) => void) {
    alConexion("conectado");
    let ultimo = -1;
    const emitir = () => {
      if (this.esc && this.reloj.indice !== ultimo) {
        ultimo = this.reloj.indice;
        alEstado(this.cuadro());
      }
    };
    const quitar = this.reloj.escuchar(emitir);
    let t = performance.now();
    let id = 0;
    const paso = (ahora: number) => {
      if (!this.reloj.pausa && this.esc && ahora - t >= 1000 / this.reloj.cuadrosPorSegundo) {
        t = ahora;
        this.reloj.ir(this.reloj.indice + 1 >= this.reloj.total ? 0 : this.reloj.indice + 1);
      }
      id = requestAnimationFrame(paso);
    };
    id = requestAnimationFrame(paso);
    this.escP?.then(emitir);
    return () => {
      quitar();
      cancelAnimationFrame(id);
    };
  }
}
