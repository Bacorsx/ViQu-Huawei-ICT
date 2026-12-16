// Modelo de borde (rama ViQu-Huawei): el pronóstico que corre en el gateway (Orange Pi AIpro con Ascend, o CPU).
// Muestra motor, formatos exportados, latencia de inferencia y de explicación, la validación por eventos (con umbral
// sin fuga e IC 95 %) y los perfiles de sitio: el mismo modelo en la quebrada y en cada maqueta, con su calibración.
import { useQuery } from "@tanstack/react-query";
import { Cpu } from "lucide-react";
import { useBordePerfiles, useFuente } from "@/app/datos";
import { Tarjeta } from "@/components/base";
import type { PerfilSitio } from "@/types/borde";

interface MetricaH {
  precision: number; deteccion: number; CSI: number; MAE_cm: number;
  ic95?: { precision: [number, number]; deteccion: [number, number] };
  optimista?: { precision: number; deteccion: number };
}
interface EstadoBorde {
  existe: boolean; mindir: boolean; motor?: string; entrenado?: string; parametros?: number; validacion?: string;
  backend_configurado: string; mindspore_instalado: boolean; mindspore_lite_instalado: boolean;
  latencia_cpu_numpy_ms?: number; latencia_explicacion_cpu_ms?: number; metricas?: Record<string, MetricaH>;
  por_evento?: { crecidas: number; crecidas_anticipadas: number; anticipacion_mediana_min: number | null;
                 bloques_sin_rojo: number; bloques_con_falsa_alarma: number };
  perfil_activo?: string; aviso?: string; nota?: string;
  cifras?: { fuente: string; motor?: string; calculado?: string };
  modelo_publicado?: { validacion?: string; metricas?: Record<string, MetricaH>;
                       por_evento?: { crecidas: number; crecidas_anticipadas: number; anticipacion_mediana_min: number | null } } | null;
  comparacion_reglas?: Record<string, { series_con_aviso_previo: number; series_con_rojo: number;
                       mediana_min_antes: number | null; series_sin_rojo_con_falsa_alarma: number; series_sin_rojo: number }> | null;
}

const NOMBRE_METODO: Record<string, string> = {
  reglas_rojo: "Reglas solas (rojo)", reglas_amarillo_o_mas: "Reglas solas (amarillo o más)",
  pronostico: "Pronóstico (15–60 min)", reglas_rojo_mas_pronostico: "Reglas + pronóstico",
};

const pct = (x?: number | null) => (x == null || Number.isNaN(x) ? "—" : `${(100 * x).toFixed(0)} %`);
const ic = (v?: [number, number]) => (v && v[0] != null ? ` [${pct(v[0])}–${pct(v[1])}]` : "");

function Perfiles({ perfiles }: { perfiles: PerfilSitio[] }) {
  return (
    <div className="space-y-2">
      <div className="etiqueta">Perfiles de sitio (mismo modelo, otras escalas)</div>
      {perfiles.map((p) => {
        const v = p.calibracion?.validacion;
        const usado = p.calibrado ? v?.calibrado : v?.sin_calibrar;
        return (
          <div key={p.id} className="bg-sup2 rounded-md p-2 text-xs space-y-1">
            <div className="flex justify-between gap-2">
              <b>{p.nombre}{p.activo ? " · activo" : ""}</b>
              <span className="text-tx3">{p.region}</span>
            </div>
            <div className="text-tx3">
              15 min de la quebrada = {Math.round(900 * p.escala_tiempo)} s · rojo {p.rojo_cm} cm ·
              {p.calibracion
                ? p.calibrado ? " calibración adoptada" : " calibración evaluada y NO adoptada: usa solo la escala"
                : p.escala_tiempo === 1 ? " perfil base (el modelo se entrena aquí)" : " sin calibrar"}
            </div>
            {usado && (
              <div>
                Crecidas de prueba anticipadas: <b>{usado.crecidas_anticipadas}/{usado.crecidas}</b>
                {usado.anticipacion_mediana_s != null && <> (mediana {Math.round(usado.anticipacion_mediana_s)} s)</>} ·
                falsas alarmas en {usado.falsas_alarmas}/{usado.sesiones_sin_rojo} sesiones sin rojo
                {v?.guion && <> · guion de la demo: {v.guion[p.calibrado ? "calibrado" : "sin_calibrar"].anticipacion_s ?? "—"} s antes del rojo</>}
              </div>
            )}
            {p.calibracion?.fuente && <div className="text-tx3">{p.calibracion.fuente}</div>}
          </div>
        );
      })}
    </div>
  );
}

export function TarjetaBorde() {
  const fuente = useFuente();
  const { data: b, error } = useQuery({ queryKey: ["monitoreo", "borde"], queryFn: () => fuente.monitoreo("borde") as Promise<EstadoBorde>,
    staleTime: 60_000, retry: false });
  const { data: pf } = useBordePerfiles();
  return (
    <Tarjeta titulo="Pronóstico en el borde (Huawei · Ascend)">
      {error ? <div className="text-xs text-tx3">{(error as Error).message}</div> : !b ? <div className="text-xs text-tx3">Cargando…</div> : !b.existe ? (
        <div className="text-xs text-tx3">{b.aviso}</div>
      ) : (
        <div className="space-y-2 text-sm">
          <div className="flex items-center gap-2"><Cpu size={16} className="text-acento" /><b>{b.motor}</b></div>
          <div className="text-xs text-tx3">
            {b.parametros} parámetros · formatos: npz{b.mindir ? " + MindIR (Ascend)" : " (MindIR pendiente: entrenar con MindSpore)"} ·
            backend del gateway: {b.backend_configurado}
          </div>
          <div className="grid grid-cols-2 gap-2 text-xs">
            <div className="bg-sup2 rounded-md p-2"><div className="text-tx3">Inferencia (CPU, numpy)</div><b className="num text-base">{b.latencia_cpu_numpy_ms} ms</b></div>
            <div className="bg-sup2 rounded-md p-2"><div className="text-tx3">Explicación (grad. integrados)</div><b className="num text-base">{b.latencia_explicacion_cpu_ms} ms</b></div>
          </div>
          {b.cifras && (
            <div className="etiqueta">
              {`Cifras informadas: ${b.cifras.fuente}${b.cifras.motor ? ` · ${b.cifras.motor}` : ""}${b.cifras.calculado ? ` · ${b.cifras.calculado.slice(0, 10)}` : ""}`}
            </div>
          )}
          {b.metricas && (
            <table className="w-full text-xs num">
              <thead><tr className="text-tx3"><th className="text-left font-normal">Horizonte</th><th className="text-right font-normal">Precisión [IC 95 %]</th><th className="text-right font-normal">Detección [IC 95 %]</th><th className="text-right font-normal">CSI</th></tr></thead>
              <tbody>
                {Object.entries(b.metricas).map(([h, m]) => (
                  <tr key={h} title={m.optimista ? `Con el umbral elegido sobre las mismas predicciones (optimista): ${pct(m.optimista.precision)} / ${pct(m.optimista.deteccion)}` : undefined}>
                    <td>{h}</td><td className="text-right">{pct(m.precision)}{ic(m.ic95?.precision)}</td>
                    <td className="text-right">{pct(m.deteccion)}{ic(m.ic95?.deteccion)}</td><td className="text-right">{m.CSI?.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {b.por_evento && (
            <div className="text-xs">
              Por crecida: <b>{b.por_evento.crecidas_anticipadas}/{b.por_evento.crecidas}</b> anticipadas
              {b.por_evento.anticipacion_mediana_min != null && <> (mediana {b.por_evento.anticipacion_mediana_min} min)</>} ·
              falsas alarmas en {b.por_evento.bloques_con_falsa_alarma}/{b.por_evento.bloques_sin_rojo} bloques sin rojo
            </div>
          )}
          {b.comparacion_reglas && (
            <table className="w-full text-xs num">
              <thead><tr className="text-tx3"><th className="text-left font-normal">Misma ejecución, por crecida</th><th className="text-right font-normal">Aviso previo</th><th className="text-right font-normal">Mediana</th><th className="text-right font-normal">Falsas alarmas</th></tr></thead>
              <tbody>
                {Object.entries(b.comparacion_reglas).map(([k, c]) => (
                  <tr key={k}>
                    <td>{NOMBRE_METODO[k] ?? k}</td><td className="text-right">{c.series_con_aviso_previo}/{c.series_con_rojo}</td>
                    <td className="text-right">{c.mediana_min_antes != null ? `${c.mediana_min_antes} min` : "—"}</td>
                    <td className="text-right">{c.series_sin_rojo_con_falsa_alarma}/{c.series_sin_rojo}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <div className="text-[11px] text-tx3">{b.validacion}. Nivel simulado: mide cuánto aprende del simulador. {b.nota}</div>
          {b.modelo_publicado?.metricas?.["15min"] && (
            <div className="text-[11px] text-tx3">
              {`Otra medida (no es la informada): el modelo publicado, validación simple por bloques, da a 15 min precisión ${pct(b.modelo_publicado.metricas["15min"].precision)} y detección ${pct(b.modelo_publicado.metricas["15min"].deteccion)}${b.modelo_publicado.por_evento?.anticipacion_mediana_min != null ? `; mediana ${b.modelo_publicado.por_evento.anticipacion_mediana_min} min por crecida` : ""}.`}
            </div>
          )}
          {pf?.perfiles?.length ? <Perfiles perfiles={pf.perfiles} /> : null}
        </div>
      )}
    </Tarjeta>
  );
}
