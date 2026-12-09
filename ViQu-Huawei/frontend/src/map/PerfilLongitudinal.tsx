// Perfil longitudinal de la quebrada (cota vs. km desde la desembocadura): estaciones, puntos de impacto y el frente
// estimado de la onda con su ETA. Pasar el cursor resalta el mismo km en el mapa.
import { useMemo } from "react";
import type { EChartsOption } from "echarts";
import { useEstado, usePerfil } from "@/app/datos";
import { Grafico, alfa, baseEje, color, tooltipBase } from "@/components/Grafico";
import { SEV, Vacio } from "@/components/base";
import { useUI } from "@/store/ui";

export function PerfilLongitudinal({ alto = 240 }: { alto?: number }) {
  const quebrada = useUI((s) => s.quebrada);
  const fijarResaltarKm = useUI((s) => s.fijarResaltarKm);
  const tema = useUI((s) => s.tema);
  const { data: p } = usePerfil(quebrada);
  const { data: e } = useEstado();

  const opcion = useMemo<EChartsOption | null>(() => {
    if (!p) return null;
    const sev = new Map(e?.estaciones.map((l) => [l.node_id, l]) ?? []);
    const imp = p.puntos_impacto.filter((x) => ["poblado", "vado", "puente", "infraestructura"].includes(x.tipo));
    const cota = (km: number) => {
      const m = p.muestras;
      const i = m.findIndex((x) => x.km >= km);
      return i <= 0 ? m[0]!.cota_m : m[i - 1]!.cota_m + ((km - m[i - 1]!.km) / (m[i]!.km - m[i - 1]!.km || 1)) * (m[i]!.cota_m - m[i - 1]!.cota_m);
    };
    const eje = baseEje();
    return {
      grid: { left: 52, right: 16, top: 24, bottom: 34 },
      tooltip: { ...tooltipBase(), trigger: "axis",
        formatter: (ps: unknown) => {
          const x = (ps as { data: [number, number] }[])[0]?.data;
          return x ? `km ${x[0].toFixed(1)} · ${Math.round(x[1])} m s.n.m.` : "";
        } },
      xAxis: { type: "value", name: "km desde la desembocadura", nameLocation: "middle", nameGap: 24, min: 0,
               max: Math.ceil(p.muestras.at(-1)!.km), ...eje },
      yAxis: { type: "value", name: "m s.n.m.", ...eje, splitLine: { lineStyle: { color: color("borde"), opacity: 0.35 } } },
      series: [
        { type: "line", name: "cauce", data: p.muestras.map((m) => [m.km, m.cota_m]), showSymbol: false, smooth: 0.2,
          lineStyle: { color: color("agua"), width: 2 },
          areaStyle: { color: { type: "linear", x: 0, y: 0, x2: 0, y2: 1,
            colorStops: [{ offset: 0, color: alfa("tierra", 0.55) }, { offset: 1, color: alfa("tierra", 0.02) }] } as never },
          markArea: p.frente_km != null ? {
            silent: true, itemStyle: { color: alfa("rojo", 0.16) },
            label: { show: true, position: "insideTop", color: color("rojo"), fontSize: 11, formatter: "onda estimada" },
            data: [[{ xAxis: Math.max(0, p.frente_km - 1.5) }, { xAxis: p.frente_km + 0.5 }]] } : undefined,
        },
        { type: "scatter", name: "impactos", data: imp.map((x) => ({ value: [x.km_desembocadura, cota(x.km_desembocadura)], name: x.nombre, tipo: x.tipo })),
          symbol: "diamond", symbolSize: 7, itemStyle: { color: color("texto-2") },
          tooltip: { trigger: "item", formatter: (q: unknown) => { const d = (q as { data: { name: string; tipo: string; value: number[] } }).data; return `${d.name}<br/>${d.tipo} · km ${d.value[0]}`; } } },
        { type: "scatter", name: "estaciones", z: 5,
          data: p.estaciones.filter((s) => s.km_desembocadura != null).map((s) => {
            const l = sev.get(s.id);
            return { value: [s.km_desembocadura!, cota(s.km_desembocadura!)], name: s.codigo,
                     itemStyle: { color: color(SEV[l?.severidad ?? "GRIS"].color.slice(6, -1)), borderColor: color("fondo"), borderWidth: 2 } };
          }),
          symbolSize: 16, label: { show: true, position: "top", color: color("texto"), fontWeight: "bold", formatter: "{b}" },
          tooltip: { trigger: "item", formatter: (q: unknown) => { const d = q as { name: string; value: number[] }; return `${d.name} · km ${d.value[0]}`; } } },
      ],
    } as EChartsOption;
  }, [p, e, tema]);

  if (!p || !opcion) return <Vacio titulo="Cargando el perfil de la quebrada…" />;
  return (
    <div onMouseLeave={() => fijarResaltarKm(null)}>
      <Grafico opcion={opcion} alto={alto}
        alEvento={{ updateAxisPointer: (ev) => {
          const x = (ev as { axesInfo?: { value: number }[] }).axesInfo?.[0]?.value;
          if (x != null) fijarResaltarKm(x);
        } }} />
      <div className="text-[11px] text-tx3 px-1">{p.metodo}</div>
    </div>
  );
}
