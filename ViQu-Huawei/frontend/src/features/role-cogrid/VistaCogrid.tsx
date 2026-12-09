// COGRID: situación espacial y coordinación. Mapa operativo a pantalla completa con capas conmutables, panel lateral
// (estación seleccionada / protocolo y acta) y línea de tiempo del evento (nivel + cambios de alerta).
import { Layers, X } from "lucide-react";
import { useMemo, useState } from "react";
import type { EChartsOption } from "echarts";
import { useAlertas, useEstado, useFuente, useProtocolo, useQuebrada, useSeries } from "@/app/datos";
import { Boton, Metrica, PildoraSeveridad, SEV, Tarjeta, Vacio, cx, edadTexto, horaTexto } from "@/components/base";
import { Grafico, alfa, baseEje, color, tooltipBase } from "@/components/Grafico";
import { Mapa } from "@/map/Mapa";
import { PerfilLongitudinal } from "@/map/PerfilLongitudinal";
import { useUI, type CapaMapa } from "@/store/ui";
import { useQueryClient } from "@tanstack/react-query";
import { Plegable } from "@/components/Plegable";
import { FranjaDecision } from "@/features/decision/FranjaDecision";
import { PanelBorde } from "@/features/borde/PanelBorde";

const NOMBRE_CAPA: [CapaMapa, string][] = [
  ["cauce", "Cauce principal (por tramo)"], ["bajadas", "Bajadas de cerro / afluentes"], ["estaciones", "Estaciones ViQu"],
  ["impacto", "Puntos de impacto (OSM)"], ["cuencas", "Cuencas"], ["subcuencas", "Subcuencas por sensor"],
  ["rio", "Río Elqui"], ["ceaza", "Estaciones CEAZA-Met"], ["enlaces", "Enlaces LoRa planificados"], ["relieve", "Relieve (sombreado)"],
];

export function VistaCogrid() {
  const [verCapas, setVerCapas] = useState(false);
  const [verPerfil, setVerPerfil] = useState(false);
  const { capas, alternarCapa, estacion } = useUI();
  return (
    <div className="h-full grid grid-cols-12 gap-3 p-3 min-h-0" style={{ gridTemplateRows: "1fr auto" }}>
      <div className="col-span-12 lg:col-span-8 xl:col-span-9 panel relative overflow-hidden min-h-[420px]">
        <Mapa />
        {/* decisión primero (evaluación externa, P11): ahora · 15 · 30 · 60 min · tendencia 120 min, por estación */}
        <div className="absolute top-3 right-3 z-10 max-w-[min(640px,calc(100%-8rem))] max-h-[calc(100%-5rem)] overflow-auto space-y-2">
          <FranjaDecision />
          {/* pantalla del gateway: semáforo del borde, pronóstico de la IA y su explicación (solo si el gateway publica) */}
          <PanelBorde />
        </div>
        <div className="absolute top-3 left-3 flex flex-col gap-2 max-w-72">
          <Boton onClick={() => setVerCapas(!verCapas)} className="shadow-lg w-fit" aria-expanded={verCapas}>
            <Layers size={16} /> Capas
          </Boton>
          {verCapas && (
            <div className="panel p-3 space-y-1 text-sm">
              {NOMBRE_CAPA.map(([k, n]) => (
                <label key={k} className="flex items-center gap-2 cursor-pointer min-h-8">
                  <input type="checkbox" checked={capas[k]} onChange={() => alternarCapa(k)} className="accent-[var(--acento)] w-4 h-4" />
                  {n}
                </label>
              ))}
              <Leyenda />
            </div>
          )}
        </div>
        <Boton onClick={() => setVerPerfil(!verPerfil)} className="absolute bottom-8 right-3 shadow-lg">
          {verPerfil ? "Ocultar perfil" : "Perfil longitudinal"}
        </Boton>
        {verPerfil && (
          <div className="absolute left-3 right-3 bottom-20 panel p-2"><PerfilLongitudinal alto={200} /></div>
        )}
      </div>
      <div className="col-span-12 lg:col-span-4 xl:col-span-3 flex flex-col gap-3 min-h-0 overflow-auto">
        {estacion != null ? <DetalleEstacion id={estacion} /> : <PanelProtocolo />}
      </div>
      <div className="col-span-12"><LineaTiempo /></div>
    </div>
  );
}

function Leyenda() {
  return (
    <div className="pt-2 mt-2 border-t border-borde text-xs text-tx3 space-y-1">
      <div className="flex flex-wrap gap-x-3 gap-y-1">
        {(["VERDE", "AMARILLO", "ROJO", "GRIS"] as const).map((s) => (
          <span key={s} className="inline-flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-full" style={{ background: SEV[s].color }} />{SEV[s].texto}</span>
        ))}
      </div>
      <div>Centro: estado observado · anillo: previsto por el modelo.</div>
      <div>Bajadas: grosor según orden de Strahler, color según la estación aguas abajo.</div>
    </div>
  );
}

function DetalleEstacion({ id }: { id: number }) {
  const { quebrada, elegirEstacion } = useUI();
  const { data: q } = useQuebrada(quebrada);
  const { data: e } = useEstado();
  const { data: series } = useSeries([id], 6, ["nivel_cm", "lluvia_mm"]);
  const est = q?.estaciones.find((s) => s.id === id);
  const l = e?.estaciones.find((x) => x.node_id === id);
  const s = series?.[0];
  const opcion = useMemo<EChartsOption | null>(() => {
    if (!s) return null;
    const eje = baseEje();
    const u = est?.umbrales;
    return {
      grid: { left: 40, right: 36, top: 14, bottom: 22 },
      tooltip: { ...tooltipBase(), trigger: "axis" },
      xAxis: { type: "time", ...eje, splitLine: { show: false } },
      yAxis: [{ type: "value", ...eje, name: "cm" }, { type: "value", ...eje, name: "mm", inverse: true, splitLine: { show: false } }],
      series: [
        { type: "bar", yAxisIndex: 1, name: "Lluvia", data: s.ts.map((t, i) => [t, s.variables.lluvia_mm?.[i]]), itemStyle: { color: alfa("acento-2", 0.6) } },
        { type: "line", name: "Nivel", showSymbol: false, data: s.ts.map((t, i) => [t, s.variables.nivel_cm?.[i]]),
          lineStyle: { color: color("agua"), width: 2 },
          markLine: u ? { symbol: "none", silent: true, label: { color: color("texto-3"), fontSize: 10 },
            data: [{ yAxis: u.amarillo_cm, lineStyle: { color: color("amarillo"), type: "dashed" } },
                   { yAxis: u.rojo_cm, lineStyle: { color: color("rojo"), type: "dashed" } }] } : undefined },
      ],
    } as EChartsOption;
  }, [s, est]);
  if (!est || !l) return <Vacio titulo="Estación sin datos" />;
  return (
    <Tarjeta titulo={`${est.codigo} · ${est.posicion ?? ""}`}
      accion={<button onClick={() => elegirEstacion(null)} className="w-8 h-8 grid place-items-center rounded hover:bg-sup2 cursor-pointer" aria-label="Cerrar"><X size={16} /></button>}>
      <div className="text-sm text-tx2 mb-2">{est.nombre}</div>
      <div className="flex items-center gap-2 mb-3"><PildoraSeveridad s={l.severidad} senapred={l.senapred} />
        <span className="text-xs text-tx3">{edadTexto(l.frescura.edad_s)}</span></div>
      <div className={cx("grid grid-cols-2 gap-3", l.frescura.vieja && "viejo")}>
        <Metrica etiqueta="Nivel" valor={l.nivel_cm} unidad="cm" />
        <Metrica etiqueta="Δh/Δt" valor={l.tasa_cm_min} unidad="cm/min" />
        <Metrica etiqueta="Lluvia 1 h" valor={l.lluvia_1h_mm} unidad="mm" />
        <Metrica etiqueta="Saturación" valor={l.saturacion_pct} unidad="%" pista="Humedad SEN0193 / saturación (44 %)" />
      </div>
      {opcion && <div className="mt-3"><Grafico opcion={opcion} alto={170} /></div>}
      {l.motivos && <div className="text-xs text-tx3 mt-2">Motivo: {l.motivos}</div>}
      <div className="text-xs text-tx3 mt-2">
        Llega por LoRa/RNS{l.transporte.saltos != null ? ` · ${l.transporte.saltos} salto(s)` : ""}
        {l.transporte.rssi_dbm != null ? ` · RSSI ${l.transporte.rssi_dbm} dBm` : ""} · troncal {l.transporte.troncal}
      </div>
    </Tarjeta>
  );
}

function PanelProtocolo() {
  const { data: p } = useProtocolo();
  const fuente = useFuente();
  const qc = useQueryClient();
  const [nota, setNota] = useState("");
  const [error, setError] = useState<string | null>(null);
  const soloLectura = useUI((s) => s.rol) === "tesista";
  if (!p) return <Vacio titulo="Cargando protocolo…" />;
  const registrar = async (accion: string) => {
    setError(null);
    try {
      await fuente.registrarActa(accion, nota);
      setNota("");
      qc.invalidateQueries({ queryKey: ["vivo", "protocolo"] });
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo registrar");
    }
  };
  return (
    <>
      <Tarjeta titulo="Protocolo sugerido">
        <PildoraSeveridad s={p.severidad} senapred={p.senapred} grande />
        <div className="text-sm text-tx2 mt-2 first-letter:uppercase">{p.accion}.</div>
        <ol className="mt-3 space-y-2">
          {p.pasos.map((paso, i) => (
            <li key={paso} className="flex gap-2 text-sm">
              <span className="num w-6 h-6 shrink-0 grid place-items-center rounded-full bg-sup3 text-xs">{i + 1}</span>
              <span className="flex-1">{paso}</span>
              {!soloLectura && <Boton variante="fantasma" className="min-h-8 px-2 text-xs" onClick={() => registrar(paso)}>Registrar</Boton>}
            </li>
          ))}
        </ol>
        {soloLectura ? (
          <div className="mt-3 text-xs text-tx3">Tesista: solo lectura. El acta la registran COGRID y Jefatura.</div>
        ) : (
          <>
            <textarea value={nota} onChange={(ev) => setNota(ev.target.value)} placeholder="Nota para el acta (opcional)"
              className="mt-3 w-full bg-sup2 border border-borde rounded-md p-2 text-sm min-h-16" />
            <Boton variante="primario" className="mt-2 w-full" onClick={() => registrar("Decisión o novedad")} disabled={!nota.trim()}>
              Registrar novedad
            </Boton>
          </>
        )}
        {error && <div className="text-rojo text-xs mt-2">{error}</div>}
      </Tarjeta>
      <Plegable titulo="Acta firmada" clave="cogrid-acta" resumen={`${p.acta.length} registros · ${p.acta_integra ? "íntegra" : "¡alterada!"}`}>
        {p.acta.length === 0 ? <div className="text-sm text-tx3">Sin registros todavía.</div> : (
          <ul className="space-y-2 text-sm">
            {[...p.acta].reverse().slice(0, 8).map((a) => (
              <li key={a.ts + a.accion} className="border-l-2 pl-2" style={{ borderColor: SEV[(a.estado as keyof typeof SEV) ?? "GRIS"]?.color ?? "var(--gris)" }}>
                <div className="text-xs text-tx3 num">{horaTexto(a.ts, true)} · {a.usuario} ({a.rol})</div>
                <div>{a.accion}</div>
                {a.nota && <div className="text-tx2 text-xs">{a.nota}</div>}
              </li>
            ))}
          </ul>
        )}
        <div className="text-xs text-tx3 mt-2">{p.acta_integra ? "Cadena HMAC verificada: ninguna línea fue editada ni borrada." : "¡La verificación del acta falló!"}</div>
      </Plegable>
    </>
  );
}

function LineaTiempo() {
  const { quebrada } = useUI();
  const { data: q } = useQuebrada(quebrada);
  const ids = q?.estaciones.filter((s) => s.rol === "sensor").map((s) => s.id) ?? [];
  const { data: series } = useSeries(ids, 24, ["nivel_cm"]);
  const { data: alertas } = useAlertas();
  const opcion = useMemo<EChartsOption | null>(() => {
    if (!series || !q) return null;
    const eje = baseEje();
    const paleta = [color("acento"), color("agua"), color("acento-2"), color("demo")];
    // solo los cambios de alerta dentro de la ventana de las series (el registro trae también la historia)
    const desde = series.flatMap((s) => s.ts.slice(0, 1)).sort()[0] ?? "";
    return {
      grid: { left: 44, right: 16, top: 24, bottom: 44 },
      legend: { top: 0, right: 10, textStyle: { color: color("texto-2"), fontSize: 11 } },
      tooltip: { ...tooltipBase(), trigger: "axis" },
      dataZoom: [{ type: "slider", height: 16, bottom: 6, borderColor: color("borde"), fillerColor: alfa("acento", 0.15),
                   textStyle: { color: color("texto-3") } }, { type: "inside" }],
      xAxis: { type: "time", ...eje },
      yAxis: { type: "value", name: "cm", ...eje },
      series: [
        ...series.map((s, i) => ({
          type: "line" as const, name: q.estaciones.find((e) => e.id === s.node_id)?.codigo ?? String(s.node_id), showSymbol: false,
          data: s.ts.map((t, j) => [t, s.variables.nivel_cm?.[j]]), lineStyle: { width: 2, color: paleta[i % 4] }, itemStyle: { color: paleta[i % 4] },
        })),
        { type: "scatter" as const, name: "Cambios de alerta", symbolSize: 10, z: 5,
          data: (alertas ?? []).filter((a) => ids.includes(a.node_id) && a.ts >= desde).map((a) => ({
            value: [a.ts, 0], itemStyle: { color: SEV[a.severidad].color.startsWith("var") ? color(SEV[a.severidad].color.slice(6, -1)) : "#888" },
            name: `${a.cambio ?? a.estado} (N${String(a.node_id).padStart(2, "0")})` })),
          tooltip: { trigger: "item" as const, formatter: (p: unknown) => (p as { name: string }).name } },
      ],
    } as EChartsOption;
  }, [series, alertas, q]);
  return (
    <Tarjeta titulo="Línea de tiempo · últimas 24 h">
      {opcion ? <Grafico opcion={opcion} alto={130} grupo="cogrid" /> : <Vacio titulo="Sin series todavía" />}
    </Tarjeta>
  );
}
