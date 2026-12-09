// Beneficio: costo por habitante protegido y por activo crítico expuesto (Censo 2024 del INE y OpenStreetMap).
// La franja de afectación y los pesos de los activos son editables; el cálculo lo hace el servidor.
import { useQuery } from "@tanstack/react-query";
import type { EChartsOption } from "echarts";
import { useMemo, useState } from "react";
import { useFuente } from "@/app/datos";
import { Metrica, Tarjeta, Vacio, cx } from "@/components/base";
import { Grafico, alfa, baseEje, color, tooltipBase } from "@/components/Grafico";
import type { ConfigGestion } from "@/types/gestion";
import { clp } from "./VistaGestion";

const NOMBRE_CLASE: Record<string, string> = {
  educacion: "Educación", salud: "Salud", agua: "Obras de agua", energia: "Energía", industria: "Industria",
  puente: "Puentes", ruta: "Rutas", vado: "Vados",
};
const HS = [1, 3, 5, 10];

export function Beneficio({ cfg }: { cfg: ConfigGestion }) {
  const fuente = useFuente();
  const [franja, setFranja] = useState(300);
  const [h, setH] = useState(10);
  const [pesos, setPesos] = useState<Record<string, number> | null>(null);
  const { data: b, error, isFetching } = useQuery({
    queryKey: ["gestion", "beneficio", franja, JSON.stringify(pesos), JSON.stringify(cfg)],
    queryFn: () => fuente.gestionBeneficio(cfg, franja, pesos ?? {}),
    placeholderData: (p) => p,
  });
  const pesosAct = pesos ?? b?.pesos ?? {};

  const opcion = useMemo<EChartsOption | null>(() => {
    if (!b) return null;
    const eje = baseEje();
    const qs = b.quebradas.filter((q) => q.incluida);
    return {
      grid: { left: 70, right: 16, top: 30, bottom: 50 },
      legend: { top: 0, textStyle: { color: color("texto-2"), fontSize: 11 } },
      tooltip: { ...tooltipBase(), trigger: "axis", valueFormatter: (v) => `${clp(Number(v))} por habitante al año` },
      xAxis: { type: "category", data: qs.map((q) => q.quebrada.replace("Quebrada ", "Q. ")), ...eje, axisLabel: { ...eje.axisLabel, rotate: 0 } },
      yAxis: { type: "log", ...eje, name: "CLP/hab/año", axisLabel: { ...eje.axisLabel, formatter: (v: number) => v.toLocaleString("es-CL") } },
      series: HS.map((x, i) => ({ type: "bar", name: `${x} año${x > 1 ? "s" : ""}`,
        data: qs.map((q) => (q[`clp_hab_anio_${x}`] as number | null) ?? null),
        itemStyle: { color: alfa(["acento", "acento-2", "demo", "verde"][i]!, 0.9) } })),
    } as EChartsOption;
  }, [b]);

  if (error) return <Vacio titulo="Beneficio no disponible" texto={(error as Error).message} />;
  if (!b) return <Vacio titulo="Calculando beneficio…" />;
  const res = b.resumen[h];
  return (
    <div className="grid grid-cols-12 gap-3 content-start auto-rows-max">
      <div className="col-span-12 flex items-center gap-2 flex-wrap">
        <span className="etiqueta">Franja de afectación</span>
        {b.franjas_disponibles.map((f) => (
          <button key={f} onClick={() => setFranja(f)}
            className={cx("px-3 min-h-11 rounded-lg border text-sm cursor-pointer", franja === f ? "border-acento bg-sup3 font-semibold" : "border-borde hover:bg-sup2")}>
            {f < 1000 ? `${f} m` : `${f / 1000} km`}
          </button>
        ))}
        <span className="etiqueta ml-4">Horizonte</span>
        {HS.map((x) => (
          <button key={x} onClick={() => setH(x)}
            className={cx("px-3 min-h-11 rounded-lg border text-sm cursor-pointer", h === x ? "border-acento bg-sup3 font-semibold" : "border-borde hover:bg-sup2")}>
            {x} año{x > 1 ? "s" : ""}
          </button>
        ))}
        {isFetching && <span className="text-xs text-tx3 latido">recalculando…</span>}
      </div>
      {res && (
        <div className="col-span-12 grid grid-cols-2 md:grid-cols-5 gap-3">
          <div className="panel p-3"><Metrica etiqueta="Habitantes protegidos" valor={res.poblacion} pista="Censo 2024 (INE) dentro de la franja, quebradas con cauce trazado" /></div>
          <div className="panel p-3"><Metrica etiqueta="Costo anual medio" valor={res.costo_anual / 1e6} unidad="M CLP" /></div>
          <div className="panel p-3"><Metrica etiqueta="Por habitante al año" valor={res.clp_hab_anio} unidad="CLP" tono="var(--acento)" /></div>
          <div className="panel p-3"><Metrica etiqueta="Puntos de activos críticos" valor={res.puntos} pista="Suma ponderada de activos a ≤ 1 km del cauce" /></div>
          <div className="panel p-3"><Metrica etiqueta="Por punto de activo al año" valor={res.clp_punto_anio} unidad="CLP" tono="var(--acento)" /></div>
        </div>
      )}
      <div className="col-span-12 xl:col-span-8">
        <Tarjeta titulo={`Por quebrada · franja ${franja < 1000 ? `${franja} m` : `${franja / 1000} km`} · horizonte ${h} año${h > 1 ? "s" : ""}`}
          pie={b.nota}>
          <div className="overflow-auto">
            <table className="w-full text-sm">
              <thead className="text-xs text-tx3"><tr>
                <th className="text-left font-normal py-1">Quebrada</th><th className="text-left font-normal">Comuna</th>
                <th className="text-right font-normal">Fase</th><th className="text-right font-normal">Habitantes (urb./rural)</th>
                <th className="text-right font-normal">En la cuenca</th><th className="text-right font-normal">Activos (pts)</th>
                <th className="text-right font-normal">Costo anual</th><th className="text-right font-normal">CLP/hab/año</th>
                <th className="text-right font-normal">CLP/pto/año</th></tr></thead>
              <tbody className="num">
                {b.quebradas.map((q) => (
                  <tr key={q.id} className={cx("border-t border-borde", !q.incluida && "opacity-50")}>
                    <td className="py-1.5 font-sans font-semibold">{q.quebrada}</td><td className="font-sans">{q.comuna}</td>
                    <td className="text-right">{q.fase}</td>
                    <td className="text-right">{q.poblacion_franja.toLocaleString("es-CL")} <span className="text-tx3 text-xs">({q.poblacion_urbana}/{q.poblacion_rural})</span></td>
                    <td className="text-right">{q.poblacion_cuenca?.toLocaleString("es-CL") ?? "—"}</td>
                    <td className="text-right">{q.puntos_activos}</td>
                    <td className="text-right">{clp(q[`costo_anual_${h}`] as number | null)}</td>
                    <td className="text-right text-acento">{clp(q[`clp_hab_anio_${h}`] as number | null)}</td>
                    <td className="text-right">{clp(q[`clp_punto_anio_${h}`] as number | null)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Tarjeta>
        <div className="mt-3"><Tarjeta titulo="Costo por habitante protegido y por horizonte (escala logarítmica)">{opcion && <Grafico opcion={opcion} alto={280} />}</Tarjeta></div>
      </div>
      <div className="col-span-12 xl:col-span-4 flex flex-col gap-3">
        <Tarjeta titulo="Pesos de los activos críticos" pie="Edita los pesos según la prioridad de la institución; el índice se recalcula en el servidor.">
          <div className="grid grid-cols-2 gap-2">
            {Object.entries(pesosAct).map(([k, v]) => (
              <label key={k} className="flex items-center justify-between gap-2 text-sm bg-sup2 rounded-md px-2 py-1 border border-borde">
                <span>{NOMBRE_CLASE[k] ?? k}</span>
                <input type="number" min={0} max={20} step={1} value={v}
                  onChange={(e) => setPesos({ ...pesosAct, [k]: Number(e.target.value) })}
                  className="w-14 bg-sup3 border border-borde rounded px-1 h-8 text-right num" />
              </label>
            ))}
          </div>
        </Tarjeta>
        <Tarjeta titulo="Activos críticos por quebrada (≤ 1 km del cauce)">
          {b.quebradas.map((q) => (
            <div key={q.id} className="text-xs mb-2">
              <div className="font-semibold text-sm">{q.quebrada}</div>
              <div className="flex flex-wrap gap-1 mt-1">
                {Object.entries(q.activos).filter(([, n]) => n > 0).map(([k, n]) => (
                  <span key={k} className="px-2 py-0.5 rounded bg-sup3">{NOMBRE_CLASE[k] ?? k} · {n}</span>
                ))}
              </div>
            </div>
          ))}
        </Tarjeta>
        <Tarjeta titulo="Método y fuentes">
          <p className="text-xs text-tx2">{b.metodo}</p>
          <ul className="text-xs text-tx3 list-disc pl-4 mt-2 space-y-1">{b.fuentes.map((f) => <li key={f}>{f}</li>)}</ul>
          <p className="text-xs text-tx3 mt-2">Población de la región en la cartografía censal: {b.poblacion_region_censo?.toLocaleString("es-CL")} (el total oficial publicado es 832.864; la diferencia son personas sin manzana o entidad georreferenciada).</p>
        </Tarjeta>
      </div>
    </div>
  );
}
