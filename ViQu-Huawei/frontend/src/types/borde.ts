// Pantalla del gateway (rama ViQu-Huawei): lo que decide y pronostica el borde (gateway/estado_borde.py → GET /borde)
// y los perfiles de sitio del modelo de borde (comun/perfiles.py → GET /borde/perfiles).
import type { Severidad } from "./dominio";

export interface HorizonteBorde {
  horizonte_min: number; etiqueta: string; segundos_sitio: number; nivel_pred_cm: number; umbral_cm: number;
  rojo: boolean; tendencia: boolean;
}

export interface ExplicacionBorde {
  horizonte_min: number; base_cm: number; aportes_cm: Record<string, number>; texto: string; metodo: string; ms: number;
}

export interface PronosticoBorde {
  rojo: boolean; horizonte_min: number | null; etiqueta: string | null; horizontes: HorizonteBorde[];
  backend: string; ms: number; perfil: string; calibrado: boolean; explicacion: ExplicacionBorde | null; hora?: string;
  error?: string;
}

export interface SensorBorde {
  node_id: number; codigo: string; nombre: string; estado: Severidad; confirmado: boolean; sin_senal: boolean;
  t_ult: number | null; nivel_cm: number | null; subida_cm: number | null; lluvia_1h_mm: number | null;
  vib_nivel: number | null; prob_flujo_regional: number | null; motivos: string[];
  /** P del umbral regional con la banda de isotermas posibles [baja, alta]; null con menos de 10 mm (día + anterior). */
  prob_flujo_rango?: [number, number] | null;
  isoterma_m?: number | null; isoterma_origen?: OrigenIsoterma | null;
  pronostico: PronosticoBorde | null;
}

/** De dónde sacó el gateway la isoterma del umbral regional (comun/isoterma.IsotermaOperativa). */
export type OrigenIsoterma = "pronostico" | "conservadora" | "fija";

export interface IsotermaBorde {
  cota_m: number; origen: OrigenIsoterma; rango_m: [number, number]; detalle: string;
  fuente: string | null; recibido: number | null; horas: number;
}

export interface EstadoGateway {
  disponible: boolean; aviso?: string; t?: number; edad_s?: number; vigente?: boolean; peor?: Severidad;
  perfil?: { id: string; nombre: string; tipo: string; region: string; escala_tiempo: number; escala_nivel: number;
             rojo_cm: number; amarillo_cm: number; calibrado: boolean };
  modelo?: { backend: string | null; motor: string | null; disponible: boolean };
  sensores?: SensorBorde[];
  isoterma?: IsotermaBorde | null;
  maqueta?: { tramo: string; t_s: number; nivel_real_cm?: number };
}

export interface PerfilSitio {
  id: string; nombre: string; tipo: string; region: string; escala_tiempo: number; escala_nivel: number;
  escala_lluvia: number; rojo_cm: number; descripcion: string; activo: boolean; calibrado: boolean;
  calibracion: null | {
    fecha: string; fuente: string; adoptada?: boolean; modos?: Record<string, string>;
    validacion?: {
      sin_calibrar: ValidacionPerfil; calibrado: ValidacionPerfil;
      guion?: { sin_calibrar: { anticipacion_s: number | null }; calibrado: { anticipacion_s: number | null } };
    };
  };
}

export interface ValidacionPerfil {
  crecidas: number; crecidas_anticipadas: number; anticipacion_mediana_s: number | null;
  sesiones_sin_rojo: number; falsas_alarmas: number;
  por_horizonte: Record<string, { etiqueta: string; precision: number | null; deteccion: number | null; CSI: number | null }>;
}
