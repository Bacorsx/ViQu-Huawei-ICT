// Estado de la interfaz (no de los datos): rol, ámbito, selección, capas visibles y cursor de tiempo.
// Los datos viven en TanStack Query (vienen del servidor); aquí solo lo que el usuario eligió.
import { create } from "zustand";
import type { Rol } from "@/types/dominio";
import type { EstadoConexion } from "@/services/fuente";

export type CapaMapa =
  | "relieve" | "pendiente" | "cuencas" | "subcuencas" | "cauce" | "bajadas" | "rio" | "estaciones" | "enlaces"
  | "ceaza" | "impacto";

const leer = <T,>(clave: string, defecto: T): T => {
  try {
    const v = localStorage.getItem(`viqu.${clave}`);
    return v ? (JSON.parse(v) as T) : defecto;
  } catch {
    return defecto;
  }
};
const guardar = (clave: string, v: unknown) => {
  try {
    localStorage.setItem(`viqu.${clave}`, JSON.stringify(v));
  } catch {
    /* sin almacenamiento */
  }
};

interface UI {
  rol: Rol | null;
  nombre: string;
  quebrada: string;
  estacion: number | null;
  capas: Record<CapaMapa, boolean>;
  tema: "oscuro" | "claro";
  conexion: EstadoConexion;
  resaltarKm: number | null;
  errorServidor: string | null;
  fijarErrorServidor: (m: string | null) => void;
  fijarRol: (rol: Rol | null, nombre?: string) => void;
  elegirQuebrada: (id: string) => void;
  elegirEstacion: (id: number | null) => void;
  alternarCapa: (c: CapaMapa) => void;
  fijarTema: (t: "oscuro" | "claro") => void;
  fijarConexion: (c: EstadoConexion) => void;
  fijarResaltarKm: (km: number | null) => void;
}

const CAPAS_INICIALES: Record<CapaMapa, boolean> = {
  relieve: true, pendiente: false, cuencas: true, subcuencas: false, cauce: true, bajadas: true, rio: true,
  estaciones: true, enlaces: false, ceaza: false, impacto: true,
};

export const useUI = create<UI>((set) => ({
  rol: leer<Rol | null>("rol", null),
  nombre: leer("nombre", ""),
  quebrada: leer("quebrada", "santa-gracia"),
  estacion: null,
  capas: { ...CAPAS_INICIALES, ...leer("capas", {}) },
  tema: leer("tema", "oscuro"),
  conexion: "reconectando",
  resaltarKm: null,
  errorServidor: null,
  fijarErrorServidor: (errorServidor) => set({ errorServidor }),
  fijarRol: (rol, nombre = "") => {
    guardar("rol", rol);
    guardar("nombre", nombre);
    set({ rol, nombre });
  },
  elegirQuebrada: (quebrada) => {
    guardar("quebrada", quebrada);
    set({ quebrada, estacion: null });
  },
  elegirEstacion: (estacion) => set({ estacion }),
  alternarCapa: (c) =>
    set((s) => {
      const capas = { ...s.capas, [c]: !s.capas[c] };
      guardar("capas", capas);
      return { capas };
    }),
  fijarTema: (tema) => {
    guardar("tema", tema);
    document.documentElement.dataset.theme = tema === "claro" ? "light" : "dark";
    set({ tema });
  },
  fijarConexion: (conexion) => set({ conexion }),
  fijarResaltarKm: (resaltarKm) => set({ resaltarKm }),
}));
