// Envoltorio de Apache ECharts: tema desde los tokens CSS, redimensión automática y grupo de sincronización
// (echarts.connect) para hidrogramas multiserie con cursor compartido.
import * as echarts from "echarts";
import { useEffect, useRef } from "react";
import { useIdioma } from "@/app/idioma";
import { traducirOpcion } from "@/app/traductor";
import { useUI } from "@/store/ui";

export function color(token: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(`--${token}`).trim() || "#888";
}

/** Color del tema con transparencia (ECharts no entiende color-mix de CSS). */
export function alfa(token: string, a: number): string {
  const h = color(token).replace("#", "");
  if (h.length !== 6) return color(token);
  const n = parseInt(h, 16);
  return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${a})`;
}

export function baseEje() {
  const tx3 = color("texto-3");
  const borde = color("borde");
  return {
    axisLine: { lineStyle: { color: borde } },
    axisTick: { lineStyle: { color: borde } },
    axisLabel: { color: tx3, fontSize: 11, fontFamily: "Cascadia Mono, Consolas, monospace" },
    splitLine: { lineStyle: { color: borde, opacity: 0.5 } },
    nameTextStyle: { color: tx3, fontSize: 11 },
  };
}

export function tooltipBase() {
  return {
    backgroundColor: color("superficie-2"),
    borderColor: color("borde-fuerte"),
    textStyle: { color: color("texto"), fontSize: 12 },
    axisPointer: { lineStyle: { color: color("acento"), opacity: 0.6 } },
  };
}

export function Grafico({ opcion, grupo, alto = 220, alEvento }: {
  opcion: echarts.EChartsOption;
  grupo?: string;
  alto?: number | string;
  alEvento?: Record<string, (p: unknown) => void>;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const graf = useRef<echarts.ECharts | null>(null);
  const tema = useUI((s) => s.tema);
  const idioma = useIdioma((s) => s.idioma);

  useEffect(() => {
    if (!ref.current) return;
    const g = echarts.init(ref.current, undefined, { renderer: "canvas" });
    graf.current = g;
    if (grupo) {
      g.group = grupo;
      echarts.connect(grupo);
    }
    const ro = new ResizeObserver(() => g.resize());
    ro.observe(ref.current);
    return () => {
      ro.disconnect();
      g.dispose();
      graf.current = null;
    };
  }, [grupo]);

  useEffect(() => {
    graf.current?.setOption(traducirOpcion({ animation: false, backgroundColor: "transparent", ...opcion }), { notMerge: true });
  }, [opcion, tema, idioma]);

  useEffect(() => {
    const g = graf.current;
    if (!g || !alEvento) return;
    Object.entries(alEvento).forEach(([ev, f]) => g.on(ev, f));
    return () => {
      Object.keys(alEvento).forEach((ev) => g.off(ev));
    };
  }, [alEvento]);

  return <div ref={ref} style={{ height: alto, width: "100%" }} />;
}
