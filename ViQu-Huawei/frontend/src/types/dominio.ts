// Tipos del dominio ViQu. TODOS vienen del contrato del servidor (api.gen.ts ← central/contrato.py):
// aquí solo se les da el nombre del documento maestro. No se definen tipos de datos a mano.
import type { components } from "./api.gen";

type S = components["schemas"];

export type Contexto = S["Contexto"];
export type Ambito = S["Ambito"];
export type Quebrada = S["Quebrada"];
export type Tramo = S["Tramo"];
export type Estacion = S["Estacion"];
export type PuntoImpacto = S["PuntoImpacto"];
export type Perfil = S["Perfil"];
export type Estado = S["Estado"];
export type EstadoQuebrada = S["EstadoQuebrada"];
export type LecturaTelemetria = S["LecturaTelemetria"];
export type TransporteEnlace = S["TransporteEnlace"];
export type Prevision = S["Prevision"];
export type Eta = S["Eta"];
export type Serie = S["Serie"];
export type AlertaOperativa = S["AlertaOperativa"];
export type Protocolo = S["Protocolo"];
export type LineaActa = S["LineaActa"];
export type Evento = S["Evento"];
export type FuenteExternaAPI = S["FuenteExternaAPI"];
export type Transporte = S["Transporte"];
export type Calidad = S["Calidad"];
export type FilaAuditoria = S["FilaAuditoria"];
export type CapaMedallonRef = S["CapaMedallonRef"];
export type Trazabilidad = S["Trazabilidad"];
export type Sesion = S["Sesion"];
export type Severidad = LecturaTelemetria["severidad"];
export type Rol = Sesion["rol"];

/** Capas GeoJSON del mapa (/api/v1/quebradas/{id}/capas). El servidor no tipa el GeoJSON en OpenAPI. */
export interface Capas {
  quebrada_id: string;
  caja: [number, number, number, number];
  huella: string;
  capas: Record<
    "cuencas" | "subcuencas" | "cauce" | "tramos" | "bajadas" | "rio" | "estaciones" | "enlaces" | "ceaza" | "impacto",
    GeoJSON.FeatureCollection
  >;
  sombra: { url: string; limites: [number, number, number, number] } | null;
  fuentes: string[];
  advertencia: string | null;
}
