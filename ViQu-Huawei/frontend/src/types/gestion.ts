// Tipos de Gestión (costos, beneficio y calculadora). Reflejan las respuestas de central/gestion.py, que el servidor
// entrega como JSON libre (sin modelo Pydantic porque la configuración es editable por el usuario).

export interface Parte {
  funcion: string; componente: string; clp: number; vida_anios: number; cantidad: number; fuente: string; agregada: boolean;
}
export interface FilaInventario {
  id: string; quebrada: string; comuna: string; fase: number; quebradas: number; sensores: number; repetidores: number;
  gateways: number; tipo_gateway: string; instalacion_sensor: number; instalacion_repetidor: number;
  instalacion_gateway: number; por_definir?: boolean;
}
export interface Operacion {
  visitas_quebrada_anio: number; costo_visita: number; conectividad_mes_gateway: number; servidor_mes: number;
  energia_anio_gateway: number; personal_mes: number; reserva_danos_pct: number; aluviones_quebrada_anio: number;
}
export interface ConfigGestion {
  bom: Record<string, Parte[]>; inventario: FilaInventario[]; operacion: Operacion; fases: number[];
}
export interface CatalogoGestion {
  config: ConfigGestion; equipos: Record<string, string>; categorias: Record<string, string>; horizontes: number[];
  fases: Record<string, { nombre: string; alcance: string; nota: string }>;
  operacion_por_fase: Record<string, Operacion>;
  cotizacion: { fecha: string; dolar: number; importacion: number };
  topes: { equipo: string; costo: number; tope: number }[];
}
export type FilaAnual = Record<string, number> & { anio: number; total: number; acumulado: number };
export interface FilaDesglose {
  id?: string; quebrada?: string; comuna?: string | number; fase?: number; quebradas: number; sensores: number;
  inversion: number; [k: `total_${number}`]: number;
}
export interface ResultadoGestion {
  anual: FilaAnual[]; horizontes: Record<string, number>; costo_equipo: Record<string, number>; inversion: number;
  operacion_anual: number; por_quebrada: FilaDesglose[]; por_comuna: FilaDesglose[]; por_fase: FilaDesglose[];
  totales: { quebradas: number; sensores: number };
}
export interface FilaBeneficio {
  id: string; quebrada: string; comuna: string; fase: number; poblacion_franja: number; poblacion_urbana: number;
  poblacion_rural: number; poblacion_cuenca: number | null; activos: Record<string, number>; puntos_activos: number;
  incluida: boolean; [k: string]: unknown;
}
export interface Beneficio {
  franja_m: number; franjas_disponibles: number[]; pesos: Record<string, number>; quebradas: FilaBeneficio[];
  resumen: Record<string, { costo_anual: number; poblacion: number; puntos: number; clp_hab_anio: number | null; clp_punto_anio: number | null }>;
  metodo: string; fuentes: string[]; poblacion_region_censo: number; nota: string;
  activos_detalle: Record<string, { clase: string; nombre: string; km: number; distancia_m: number; fuente: string }[]>;
}
