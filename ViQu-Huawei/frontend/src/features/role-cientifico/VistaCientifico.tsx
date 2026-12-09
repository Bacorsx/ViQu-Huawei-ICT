// Científico climatólogo / hidrólogo: hidrogramas y series sincronizadas (cursor compartido entre gráficos):
// nivel con umbrales y previsión, Δh/Δt, lluvia, saturación del suelo; aguas arriba vs. aguas abajo superpuestos para
// ver el desfase; isoterma 0 °C (modelo) y el perfil longitudinal de la quebrada.
import { useMemo, useState } from "react";
import type { EChartsOption, SeriesOption } from "echarts";
import { useEstado, useQuebrada, useSeries } from "@/app/datos";
import { Metrica, Tarjeta, Vacio, cx, formato } from "@/components/base";
import { Grafico, alfa, baseEje, color, tooltipBase } from "@/components/Grafico";
import { PerfilLongitudinal } from "@/map/PerfilLongitudinal";
import { Plegable } from "@/components/Plegable";
import { useUI } from "@/store/ui";
import type { Estacion, Serie } from "@/types/dominio";
import { TarjetaBorde } from "@/features/decision/TarjetaBorde";

const VENTANAS = [6, 24, 72, 168];
const VARS = ["nivel_cm", "tasa_cm_min", "lluvia_mm", "saturacion_pct"];
const GRUPO = "hidrogramas";
/** Minutos → «7,4 h» (el Tc de estas cuencas es de horas, no de minutos). */
const enHoras = (min: number | null | undefined) => (min == null ? "—" : `${formato(min / 60, 1)} h`);

export function VistaCientifico() {
  const { quebrada } = useUI();
  const { data: q } = useQuebrada(quebrada);
  const { data: e } = useEstado();
  const [horas, setHoras] = useState(24);
  const [extra, setExtra] = useState<{ tasa: boolean; sat: boolean }>({ tasa: false, sat: false });
  const sensores = useMemo(() => (q?.estaciones ?? []).filter((s) => s.rol === "sensor")
    .sort((a, b) => (b.km_desembocadura ?? 0) - (a.km_desembocadura ?? 0)), [q]);
  const { data: series, isFetching } = useSeries(sensores.map((s) => s.id), horas, VARS);

  if (!q) return <Vacio titulo="Cargando quebrada…" />;
  const paleta = [color("acento"), color("demo"), color("acento-2"), color("sim")];
  return (
    <div className="h-full overflow-auto p-3 grid grid-cols-12 gap-3 content-start auto-rows-max">
      <div className="col-span-12 flex items-center gap-3 flex-wrap">
        <div className="etiqueta">Ventana</div>
        {VENTANAS.map((h) => (
          <button key={h} onClick={() => setHoras(h)}
            className={cx("px-3 h-9 rounded-md text-sm cursor-pointer border", horas === h ? "bg-sup3 border-borde2 font-semibold" : "border-borde text-tx2 hover:bg-sup2")}>
            {h < 48 ? `${h} h` : `${h / 24} días`}
          </button>
        ))}
        {isFetching && <span className="text-xs text-tx3 latido">actualizando…</span>}
        <span className="etiqueta ml-3">Agregar</span>
        {([["tasa", "Δh/Δt"], ["sat", "Saturación"]] as const).map(([k, n]) => (
          <label key={k} className="flex items-center gap-1.5 text-sm cursor-pointer min-h-9">
            <input type="checkbox" checked={extra[k]} onChange={() => setExtra({ ...extra, [k]: !extra[k] })} className="w-4 h-4 accent-[var(--acento)]" />{n}
          </label>
        ))}
        <div className="ml-auto flex items-center gap-4 text-xs">
          {sensores.map((s, i) => (
            <span key={s.id} className="inline-flex items-center gap-1.5">
              <span className="w-3 h-1 rounded" style={{ background: paleta[i % 4] }} />
              <b>{s.codigo}</b> {s.posicion === "cabecera" ? "aguas arriba" : "aguas abajo"} · km {s.km_desembocadura}
              {s.tc_min != null && <span className="text-tx3" title="Tc por California/Kirpich; el rango es el de tres fórmulas (Kirpich, Giandotti, Témez)"> · Tc {enHoras(s.tc_min)}{s.tc_rango_min && ` (${enHoras(s.tc_rango_min[0])}–${enHoras(s.tc_rango_min[1])})`}</span>}
            </span>
          ))}
        </div>
      </div>

      <div className="col-span-12 xl:col-span-9 grid gap-3">
        <Panel titulo="Nivel (cm) · umbrales y previsión 15–120 min" series={series} sensores={sensores} variable="nivel_cm" paleta={paleta} alto={240} umbral prevision />
        <Panel titulo="Lluvia (mm cada 5 min)" series={series} sensores={sensores} variable="lluvia_mm" paleta={paleta} alto={150} barras />
        {extra.tasa && <Panel titulo="Tasa de ascenso Δh/Δt (cm/min)" series={series} sensores={sensores} variable="tasa_cm_min" paleta={paleta} alto={150} cero />}
        {extra.sat && <Panel titulo="Saturación del suelo (%)" series={series} sensores={sensores} variable="saturacion_pct" paleta={paleta} alto={150} />}
      </div>
      <div className="col-span-12 xl:col-span-3 grid gap-3 content-start">
        <TarjetaBorde />
        <Tarjeta titulo="Ahora">
          <div className="grid grid-cols-2 gap-3">
            <Metrica etiqueta="Isoterma 0 °C" valor={e?.isoterma_m} unidad="m" pista="Open-Meteo freezing_level_height: modelo, no medición" />
            <Metrica etiqueta="Tc cuenca" valor={q.tc_min != null ? q.tc_min / 60 : null} unidad="h"
                     pista={q.tc_rango_min ? `rango de 3 fórmulas: ${enHoras(q.tc_rango_min[0])}–${enHoras(q.tc_rango_min[1])} (Kirpich, Giandotti, Témez; ninguna calibrada aquí)` : undefined} />
            <Metrica etiqueta="Área" valor={q.area_km2} unidad="km²" />
            <Metrica etiqueta="Melton" valor={q.melton} pista={q.tipo_evento ?? undefined} />
          </div>
          <div className="text-xs text-tx3 mt-3">Tipo de evento esperado por la razón de Melton: <b className="text-tx2">{q.tipo_evento ?? "—"}</b>.</div>
        </Tarjeta>
        {e && sensores.map((s) => {
          const l = e.estaciones.find((x) => x.node_id === s.id);
          if (!l) return null;
          return (
            <Tarjeta key={s.id} titulo={`${s.codigo} · previsión del modelo`}>
              <table className="w-full text-sm num">
                <thead><tr className="text-tx3 text-xs"><th className="text-left font-normal">Horizonte</th><th className="text-right font-normal">Nivel</th><th className="text-right font-normal">Banda</th><th /></tr></thead>
                <tbody>
                  {l.prevision.length === 0 && <tr><td colSpan={4} className="text-tx3 text-xs py-2">Sin previsión para el dato actual.</td></tr>}
                  {l.prevision.map((p) => (
                    <tr key={p.horizonte_min} className="border-t border-borde">
                      <td className="py-1">{p.horizonte_min} min</td>
                      <td className="text-right">{formato(p.nivel_pred_cm, 0)} cm</td>
                      <td className="text-right text-tx3 text-xs">{formato(p.banda_inf_cm, 0)}–{formato(p.banda_sup_cm, 0)}</td>
                      <td className="text-right" style={{ color: p.alerta_roja ? "var(--rojo)" : "var(--verde)" }}>{p.alerta_roja ? "rojo" : "ok"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Tarjeta>
          );
        })}
      </div>
      <div className="col-span-12"><Plegable titulo="Perfil longitudinal · cabecera → descarga" clave="cient-perfil"><PerfilLongitudinal alto={260} /></Plegable></div>
    </div>
  );
}

function Panel({ titulo, series, sensores, variable, paleta, alto, umbral, prevision, barras, cero }: {
  titulo: string; series: Serie[] | undefined; sensores: Estacion[]; variable: string; paleta: string[]; alto: number;
  umbral?: boolean; prevision?: boolean; barras?: boolean; cero?: boolean;
}) {
  const { data: e } = useEstado();
  const tema = useUI((s) => s.tema);
  const opcion = useMemo<EChartsOption | null>(() => {
    if (!series?.length) return null;
    const eje = baseEje();
    const u = sensores[0]?.umbrales;
    const out: SeriesOption[] = series.map((s) => {
      const i = sensores.findIndex((x) => x.id === s.node_id);
      const c = paleta[Math.max(0, i) % paleta.length]!;
      const nombre = sensores[i]?.codigo ?? String(s.node_id);
      const datos = s.ts.map((t, j) => [t, s.variables[variable]?.[j] ?? null]);
      return barras
        ? { type: "bar", name: nombre, data: datos, itemStyle: { color: alfa(i === 0 ? "acento" : "demo", 0.75) }, barMaxWidth: 6 }
        : { type: "line", name: nombre, data: datos, showSymbol: false, connectNulls: false, lineStyle: { color: c, width: 1.8 }, itemStyle: { color: c } };
    });
    if (umbral && u) {
      out.push({ type: "line", name: "umbrales", data: [], markLine: { symbol: "none", silent: true,
        label: { color: color("texto-3"), fontSize: 10, formatter: (p: { value: number }) => `${p.value} cm` },
        data: [{ yAxis: u.amarillo_cm, lineStyle: { color: color("amarillo"), type: "dashed" } },
               { yAxis: u.rojo_cm, lineStyle: { color: color("rojo"), type: "dashed" } }] } } as SeriesOption);
    }
    if (prevision && e) {
      series.forEach((s) => {
        const l = e.estaciones.find((x) => x.node_id === s.node_id);
        const t0 = s.ts.at(-1);
        if (!l?.prevision.length || !t0) return;
        const base = new Date(t0).getTime();
        const i = sensores.findIndex((x) => x.id === s.node_id);
        out.push({ type: "line", name: `${sensores[i]?.codigo} previsto`, showSymbol: true, symbolSize: 5,
          data: [[t0, s.variables.nivel_cm?.at(-1) ?? null], ...l.prevision.map((p) => [new Date(base + p.horizonte_min * 60_000).toISOString(), p.nivel_pred_cm])],
          lineStyle: { type: "dashed", color: paleta[Math.max(0, i) % paleta.length], width: 1.5 },
          itemStyle: { color: paleta[Math.max(0, i) % paleta.length] } } as SeriesOption);
      });
    }
    return {
      grid: { left: 48, right: 16, top: 16, bottom: 22 },
      tooltip: { ...tooltipBase(), trigger: "axis" },
      xAxis: { type: "time", ...eje },
      yAxis: { type: "value", ...eje, scale: !barras, min: cero ? undefined : barras ? 0 : undefined },
      series: out,
    } as EChartsOption;
  }, [series, sensores, variable, paleta, umbral, prevision, barras, cero, e, tema]);
  return (
    <Tarjeta titulo={titulo}>
      {opcion ? <Grafico opcion={opcion} alto={alto} grupo={GRUPO} /> : <Vacio titulo="Sin datos en la ventana" />}
    </Tarjeta>
  );
}
