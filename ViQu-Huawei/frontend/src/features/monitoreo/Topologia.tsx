// Topología (Tesista): sensores → repetidores → gateway → central, con lo medido en el gateway (gold_red), el perfil
// de terreno de cada enlace (Copernicus DEM, Fresnel) y la pila de comunicación de cada equipo.
import { useMemo, useState } from "react";
import { Tarjeta, Vacio } from "@/components/base";
import { Grafico, alfa, baseEje, color, tooltipBase } from "@/components/Grafico";
import { corto, nn, useMonitoreo, type EquipoTopo, type Topologia as Topo } from "./tipos";

export function Topologia() {
  const { data: t, error } = useMonitoreo<Topo>("topologia", 15_000);
  if (error && !t) return <Vacio titulo="No disponible" texto={(error as Error).message} />;
  if (!t) return <Vacio titulo="Cargando la topología…" />;
  const r = t.radio;
  return (
    <div className="grid gap-3">
      <Tarjeta titulo={`Esquema lógico de la red · fase «${t.fase.nombre ?? t.fase.id}»`} pie={t.fase.texto}>
        <Diagrama equipos={t.equipos} />
      </Tarjeta>
      <div className="grid xl:grid-cols-2 gap-3">
        <Enlaces t={t} />
        <Tarjeta titulo="Equipos y rutas">
          <div className="overflow-auto max-h-96">
            <table className="w-full text-xs">
              <thead className="text-tx3 sticky top-0 bg-sup"><tr><th className="text-left font-normal py-1">Equipo</th><th className="text-left font-normal">Ruta</th>
                <th className="text-left font-normal">Respaldo</th><th className="text-right font-normal">Entrega</th><th className="text-right font-normal whitespace-nowrap pl-2">RSSI / SNR</th>
                <th className="text-right font-normal pl-2">Batería mV</th></tr></thead>
              <tbody>
                {t.equipos.map((e) => (
                  <tr key={e.id} className="border-t border-borde">
                    <td className="py-1 pr-2"><span className="font-semibold">{nn(e.id)}</span> <span className="text-tx3">{corto(e.nombre).replace(/^N\d+\s*/, "")}</span>
                      {e.ilustrativo && <span className="text-tx3"> · ilustrativo</span>}{e.cliente !== "publico" && <span className="text-demo"> · privado</span>}</td>
                    <td className="num">{[nn(e.id), ...e.via.map(nn), "GW"].join(" → ")}</td>
                    <td className="num text-tx3">{e.via_respaldo ? [nn(e.id), ...e.via_respaldo.map(nn), "GW"].join(" → ") : "—"}</td>
                    <td className="text-right num">{e.radio?.pdr != null ? `${e.radio.pdr.toFixed(1)} %` : "—"}</td>
                    <td className="text-right num whitespace-nowrap pl-2">{e.radio ? `${e.radio.rssi?.toFixed(0) ?? "—"} / ${e.radio.snr?.toFixed(1) ?? "—"}` : "—"}</td>
                    <td className="text-right num pl-2">{e.radio?.bateria_mv ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Tarjeta>
      </div>
      <Tarjeta titulo="Pila de comunicación de cada equipo"
        pie={`Radio: ${r.frecuencia_mhz} MHz, BW ${r.ancho_banda_khz} kHz, SF${r.sf}, CR 4/${r.cr}, ${r.potencia_dbm} dBm + antena ${r.ganancia_antena_dbi} dBi → p.i.r.e. ${r.pire_dbm} dBm (límite SUBTEL ${r.pire_max_dbm} dBm). Guía: docs/RETICULUM.md y docs/RED_LORA.md.`}>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="text-tx3"><tr>{["Equipo", "Aplicación", "Reticulum", "Interfaz", "Energía"].map((h) => <th key={h} className="text-left font-normal py-1 pr-3">{h}</th>)}</tr></thead>
            <tbody>{t.pila.map((p) => (
              <tr key={p.equipo} className="border-t border-borde align-top"><td className="py-1.5 pr-3 font-semibold">{p.equipo}</td><td className="pr-3">{p.aplicacion}</td>
                <td className="pr-3 text-tx2">{p.reticulum}</td><td className="pr-3 text-tx2">{p.interfaz}</td><td className="text-tx2">{p.energia}</td></tr>))}</tbody>
          </table>
        </div>
      </Tarjeta>
    </div>
  );
}

/** Una columna por nivel: sensores, repetidores (más lejos del gateway primero), gateway y central. */
function Diagrama({ equipos }: { equipos: EquipoTopo[] }) {
  const sensores = equipos.filter((e) => e.rol === "sensor").map((e) => e.id);
  const niveles = [...new Set(equipos.filter((e) => e.rol === "relay").map((e) => e.via.length))].sort((a, b) => b - a);
  const cols: number[][] = [sensores, ...niveles.map((k) => equipos.filter((e) => e.rol === "relay" && e.via.length === k).map((e) => e.id)), [0], [-1]];
  const [fila, anchoC, w, h] = [60, 250, 212, 50];
  const W = anchoC * cols.length + 30;
  const H = fila * Math.max(...cols.map((c) => c.length)) + 70;
  const pos = new Map<number, [number, number]>();
  cols.forEach((c, i) => c.forEach((id, j) => pos.set(id, [16 + i * anchoC, 16 + j * fila + (H - 70 - fila * c.length) / 2])));
  const por = new Map(equipos.map((e) => [e.id, e]));
  const flecha = (a: number, b: number, k: string, tok = "texto-3", punteada = false) => {
    const [x1, y1] = pos.get(a)!; const [x2, y2] = pos.get(b)!;
    const [sx, sy, ex, ey] = [x1 + w, y1 + h / 2, x2 - 4, y2 + h / 2];
    const mx = (sx + ex) / 2;
    return <path key={k} d={`M${sx},${sy} C${mx},${sy} ${mx},${ey} ${ex},${ey}`} className={`flecha${punteada ? "" : " flujo"}`}
      style={{ stroke: `var(--${tok})`, strokeDasharray: punteada ? "4 6" : undefined, opacity: punteada ? 0.5 : 1 }} markerEnd="url(#punta-topo)" />;
  };
  return (
    <div className="overflow-x-auto">
      <svg className="diagrama" viewBox={`0 0 ${W} ${H}`} style={{ minWidth: 760 }} width="100%" role="img" aria-label="Topología de la red">
        <defs><marker id="punta-topo" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">
          <path d="M0,0 L10,5 L0,10 z" style={{ fill: "var(--texto-3)" }} /></marker></defs>
        {equipos.map((e) => e.via_respaldo?.length ? flecha(e.id, e.via_respaldo[0] && pos.has(e.via_respaldo[0]) ? e.via_respaldo[0] : 0, `r${e.id}`, "texto-3", true) : null)}
        {equipos.map((e) => flecha(e.id, e.via[0] && pos.has(e.via[0]) ? e.via[0] : 0, `p${e.id}`, e.rol === "sensor" ? "acento" : "sim"))}
        {flecha(0, -1, "gc", "amarillo")}
        {[...pos.entries()].map(([id, [x, y]]) => {
          const e = por.get(id);
          const tok = id === 0 ? "verde" : id < 0 ? "amarillo" : e?.rol === "sensor" ? "acento" : "sim";
          const titulo = id === 0 ? "Gateway edge" : id < 0 ? "Central · ViQu" : `${nn(id)} ${corto(e!.nombre).replace(/^N\d+\s*/, "")}`.slice(0, 32);
          const sub = id === 0 ? "MAC, seq, reglas · 4G + Iridium" : id < 0 ? "PostgreSQL · modelo · vistas"
            : e?.radio ? `entrega ${e.radio.pdr?.toFixed(0) ?? "—"} % · ${e.radio.rssi?.toFixed(0) ?? "—"} dBm` : e?.ilustrativo ? "ubicación ilustrativa" : "sin datos de radio";
          return (
            <g key={id}>
              <rect x={x} y={y} width={w} height={h} rx={9} style={{ fill: "var(--superficie-2)", stroke: `var(--${tok})`, strokeWidth: 2 }} />
              <text className="t" x={x + 10} y={y + 20}>{titulo}</text>
              <text className="s" x={x + 10} y={y + 38}>{sub}</text>
            </g>
          );
        })}
        <text className="s" x={16} y={H - 12}>Línea animada: ruta principal (LoRa sobre Reticulum, cifrada hasta el gateway). Punteada tenue: ruta de respaldo. Amarilla: gateway → central por HTTPS mTLS.</text>
      </svg>
    </div>
  );
}

function Enlaces({ t }: { t: Topo }) {
  const conPerfil = t.enlaces.filter((e) => e.perfil?.length);
  const [i, setI] = useState(0);
  const e = conPerfil[Math.min(i, conPerfil.length - 1)];
  const opcion = useMemo(() => e?.perfil ? ({
    grid: { left: 52, right: 16, top: 26, bottom: 30 },
    tooltip: { trigger: "axis", ...tooltipBase() },
    legend: { top: 0, textStyle: { color: color("texto-2"), fontSize: 11 } },
    xAxis: { type: "value", name: "km", ...baseEje() },
    yAxis: { type: "value", name: "m", scale: true, ...baseEje() },
    series: [
      { name: "Terreno", type: "line", showSymbol: false, areaStyle: { color: alfa("tierra", 0.35) }, lineStyle: { color: color("tierra") }, itemStyle: { color: color("tierra") },
        data: e.perfil.map((p) => [p.km, p.terreno_m]) },
      { name: "Línea de vista", type: "line", showSymbol: false, lineStyle: { color: color("acento"), width: 2 }, itemStyle: { color: color("acento") },
        data: e.perfil.map((p) => [p.km, p.linea_m]) },
      { name: "60 % de Fresnel", type: "line", showSymbol: false, lineStyle: { color: color("acento-2"), type: "dashed" }, itemStyle: { color: color("acento-2") },
        data: e.perfil.map((p) => [p.km, p.fresnel_inf_m]) },
    ],
  }) : null, [e]);
  return (
    <Tarjeta titulo="Enlaces con el perfil de terreno real"
      pie="Pérdida por terreno con Deygout (ITU-R P.526) sobre Copernicus GLO-30. Se confirma midiendo RSSI y SNR en terreno.">
      {!conPerfil.length ? <Vacio titulo="Sin perfiles" texto="Genera geo/sitio.json con herramientas/geografia.py." /> : (
        <>
          <select value={i} onChange={(x) => setI(Number(x.target.value))} aria-label="Enlace"
            className="w-full min-h-10 rounded-lg bg-sup2 border border-borde px-2 text-sm mb-2">
            {conPerfil.map((x, k) => <option key={k} value={k}>{x.nombre} · {x.d_km} km · pérdida {x.perdida_db} dB{x.linea_de_vista ? " · con vista" : ""}</option>)}
          </select>
          {opcion && <Grafico opcion={opcion as never} alto={230} />}
          {e && <div className="text-xs text-tx3 mt-1 num">Distancia {e.d_km} km · pérdida por terreno {e.perdida_db} dB{e.margen_db != null ? ` · margen ${e.margen_db} dB (mín. ${t.radio.margen_min_db} dB)` : ""}{e.despeje_fresnel != null ? ` · despeje de Fresnel ${e.despeje_fresnel}` : ""}</div>}
        </>
      )}
    </Tarjeta>
  );
}
