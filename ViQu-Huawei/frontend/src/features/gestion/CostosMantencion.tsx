// Costos y mantención: comparación por fase (barras apiladas por categoría y año), calendario de recambios por vida
// útil, lista de materiales con fuentes y topes del equipo.
import { useQuery } from "@tanstack/react-query";
import type { EChartsOption } from "echarts";
import { useMemo, useState } from "react";
import { useFuente } from "@/app/datos";
import { Metrica, Tarjeta, Vacio, cx } from "@/components/base";
import { Grafico, alfa, baseEje, color, tooltipBase } from "@/components/Grafico";
import type { CatalogoGestion, ConfigGestion } from "@/types/gestion";
import { clp, millones } from "./VistaGestion";

const PALETA = ["acento", "acento-2", "demo", "sim", "agua", "amarillo", "verde", "rojo-sc", "texto-3"];

export function CostosMantencion({ cat, cfg }: { cat: CatalogoGestion; cfg: ConfigGestion }) {
  const fuente = useFuente();
  const [fase, setFase] = useState(4);
  const cfgFase = useMemo(() => ({ ...cfg, fases: cfg.fases.filter((f) => f <= fase), operacion: cat.operacion_por_fase[fase] ?? cfg.operacion }), [cfg, fase, cat]);
  const { data: r } = useQuery({ queryKey: ["gestion", "costos", fase, JSON.stringify(cfg)], queryFn: () => fuente.gestionCalcular(cfgFase) });
  const { data: porFase } = useQuery({
    queryKey: ["gestion", "comparar", JSON.stringify(cfg)],
    queryFn: () => Promise.all([1, 2, 3, 4].map((f) => fuente.gestionCalcular({ ...cfg, fases: cfg.fases.filter((x) => x <= f), operacion: cat.operacion_por_fase[f] ?? cfg.operacion }))),
  });

  const opcionAnual = useMemo<EChartsOption | null>(() => {
    if (!r) return null;
    const eje = baseEje();
    const cats = Object.entries(cat.categorias);
    return {
      grid: { left: 64, right: 16, top: 40, bottom: 28 },
      legend: { top: 0, textStyle: { color: color("texto-2"), fontSize: 11 }, type: "scroll" },
      tooltip: { ...tooltipBase(), trigger: "axis", valueFormatter: (v) => clp(Number(v)) },
      xAxis: { type: "category", data: r.anual.map((a) => `Año ${a.anio}`), ...eje },
      yAxis: { type: "value", ...eje, axisLabel: { ...eje.axisLabel, formatter: (v: number) => `${(v / 1e6).toFixed(0)} M` } },
      series: cats.map(([k, n], i) => ({ type: "bar", stack: "t", name: n, data: r.anual.map((a) => a[k] ?? 0),
        itemStyle: { color: alfa(PALETA[i % PALETA.length]!, 0.85) } })),
    } as EChartsOption;
  }, [r, cat]);

  const opcionFases = useMemo<EChartsOption | null>(() => {
    if (!porFase) return null;
    const eje = baseEje();
    const hs = [1, 3, 5, 10];
    return {
      grid: { left: 64, right: 16, top: 30, bottom: 28 },
      legend: { top: 0, textStyle: { color: color("texto-2"), fontSize: 11 } },
      tooltip: { ...tooltipBase(), trigger: "axis", valueFormatter: (v) => millones(Number(v)) },
      xAxis: { type: "category", data: [1, 2, 3, 4].map((f) => `Fase ${f} · ${cat.fases[f]?.nombre ?? ""}`), ...eje },
      yAxis: { type: "value", ...eje, axisLabel: { ...eje.axisLabel, formatter: (v: number) => `${(v / 1e6).toFixed(0)} M` } },
      series: hs.map((h, i) => ({ type: "bar", name: `${h} año${h > 1 ? "s" : ""}`, data: porFase.map((x) => x.horizontes[h] ?? 0),
        itemStyle: { color: alfa(PALETA[i]!, 0.9) } })),
    } as EChartsOption;
  }, [porFase, cat]);

  return (
    <div className="grid grid-cols-12 gap-3 content-start auto-rows-max">
      <div className="col-span-12 flex items-center gap-2 flex-wrap">
        <span className="etiqueta">Hasta la fase</span>
        {[1, 2, 3, 4].map((f) => (
          <button key={f} onClick={() => setFase(f)} title={cat.fases[f]?.alcance}
            className={cx("px-3 min-h-11 rounded-lg border text-sm cursor-pointer", fase === f ? "border-acento bg-sup3 font-semibold" : "border-borde hover:bg-sup2")}>
            {f} · {cat.fases[f]?.nombre}
          </button>
        ))}
        <span className="text-xs text-tx3">{cat.fases[fase]?.nota}</span>
      </div>
      {r ? (
        <>
          <div className="col-span-12 grid grid-cols-2 md:grid-cols-6 gap-3">
            {[["Inversión inicial", r.inversion], ["Operación año 1", r.operacion_anual], ["Total 1 año", r.horizontes[1]],
              ["Total 3 años", r.horizontes[3]], ["Total 5 años", r.horizontes[5]], ["Total 10 años", r.horizontes[10]]].map(([n, v]) => (
              <div key={n as string} className="panel p-3"><Metrica etiqueta={n as string} valor={(v as number) / 1e6} unidad="M CLP" /></div>
            ))}
          </div>
          <div className="col-span-12 xl:col-span-7"><Tarjeta titulo={`Gasto año a año por categoría · fases 1–${fase}`}>{opcionAnual && <Grafico opcion={opcionAnual} alto={300} />}</Tarjeta></div>
          <div className="col-span-12 xl:col-span-5"><Tarjeta titulo="Costo total por fase y horizonte">{opcionFases ? <Grafico opcion={opcionFases} alto={300} /> : <Vacio titulo="Calculando…" />}</Tarjeta></div>
        </>
      ) : <div className="col-span-12"><Vacio titulo="Calculando…" /></div>}
      <div className="col-span-12 xl:col-span-7"><Recambios cfg={cfg} equipos={cat.equipos} /></div>
      <div className="col-span-12 xl:col-span-5">
        <Tarjeta titulo="Costo por equipo y topes del equipo de proyecto">
          {r && (
            <table className="w-full text-sm num">
              <tbody>
                {Object.entries(r.costo_equipo).map(([k, v]) => (
                  <tr key={k} className="border-t border-borde"><td className="py-1.5 font-sans">{cat.equipos[k]}</td><td className="text-right">{clp(v)}</td></tr>
                ))}
              </tbody>
            </table>
          )}
          <div className="etiqueta mt-4 mb-1">Topes</div>
          {cat.topes.map((t) => (
            <div key={t.equipo} className="flex justify-between text-sm py-1 border-t border-borde">
              <span>{t.equipo}</span>
              <span className="num" style={{ color: t.costo > t.tope ? "var(--rojo)" : "var(--verde)" }}>{clp(t.costo)} / {clp(t.tope)}</span>
            </div>
          ))}
        </Tarjeta>
      </div>
    </div>
  );
}

function Recambios({ cfg, equipos }: { cfg: ConfigGestion; equipos: Record<string, string> }) {
  const [eq, setEq] = useState("sensor");
  const partes = cfg.bom[eq] ?? [];
  const anios = Array.from({ length: 10 }, (_, i) => i + 1);
  return (
    <Tarjeta titulo="Calendario de recambios por vida útil (por equipo)"
      accion={
        <select value={eq} onChange={(e) => setEq(e.target.value)} className="bg-sup2 border border-borde rounded-md h-9 px-2 text-sm">
          {Object.entries(equipos).map(([k, n]) => <option key={k} value={k}>{n}</option>)}
        </select>
      }
      pie="● compra · ↻ recambio al inicio del año (vida útil de referencia a la intemperie; «referencia (a cotizar)» = supuesto).">
      <div className="overflow-auto max-h-96">
        <table className="w-full text-xs">
          <thead className="text-tx3 sticky top-0 bg-sup"><tr>
            <th className="text-left font-normal py-1">Parte</th><th className="text-right font-normal">CLP</th><th className="text-right font-normal">Vida</th>
            {anios.map((a) => <th key={a} className="font-normal w-7 text-center">{a}</th>)}
          </tr></thead>
          <tbody>
            {partes.map((p, i) => (
              <tr key={i} className="border-t border-borde">
                <td className="py-1 pr-2"><b>{p.funcion}</b> <span className="text-tx3">{p.componente}</span>
                  <div className="text-[10px] text-tx3">{p.fuente}</div></td>
                <td className="text-right num">{clp(p.clp * (p.cantidad || 1))}</td>
                <td className="text-right num">{p.vida_anios >= 99 ? "—" : `${p.vida_anios} a`}</td>
                {anios.map((a) => {
                  const v = p.vida_anios;
                  const s = a === 1 ? "●" : v < 99 && v > 0 && (a - 1) % v === 0 ? "↻" : "";
                  return <td key={a} className="text-center" style={{ color: s === "↻" ? "var(--amarillo)" : "var(--acento)" }}>{s}</td>;
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Tarjeta>
  );
}
