// Modelo de monitoreo y análisis (Tesista): el camino del dato por toda la app, en funcionamiento. Cada etapa —del
// escenario simulado a las vistas por rol— muestra su salud y sus métricas del momento; por las flechas viajan
// paquetes mientras hay corrida. Abajo, los indicadores del modelo de monitoreo (valor frente a meta), el recorrido
// de la última trama etapa por etapa y el diagrama de procesos de la app. Se actualiza cada 3 s.
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useFuente } from "@/app/datos";
import { Tarjeta, Vacio, cx, horaTexto } from "@/components/base";
import { COLOR_SALUD, TEXTO_SALUD, nn, useMonitoreo, type Camino, type Etapa, type Salud } from "./tipos";

const W = 1220;
const FILA1 = ["escenario", "nodos", "aire", "gateway", "troncal"];
const FILA2 = ["bronce", "plata", "oro", "modelo", "api", "vistas"];
const BANDAS: { texto: string; ids: string[]; tok: string }[] = [
  { texto: "Terreno (simulado: misma lógica del firmware)", ids: ["escenario", "nodos", "aire"], tok: "acento" },
  { texto: "Gateway edge", ids: ["gateway", "troncal"], tok: "verde" },
  { texto: "Central · Medallón en PostgreSQL", ids: ["bronce", "plata", "oro", "modelo"], tok: "amarillo" },
  { texto: "Visualización", ids: ["api", "vistas"], tok: "sim" },
];

function geometria() {
  const g = new Map<string, { x: number; y: number; w: number; h: number }>();
  FILA1.forEach((id, i) => g.set(id, { x: 30 + i * 240, y: 74, w: 200, h: 124 }));
  FILA2.forEach((id, i) => g.set(id, { x: 30 + i * 194, y: 330, w: 170, h: 124 }));
  return g;
}
const G = geometria();

function aristas(): { de: string; a: string; d: string }[] {
  const out: { de: string; a: string; d: string }[] = [];
  const recta = (de: string, a: string) => {
    const p = G.get(de)!; const q = G.get(a)!;
    out.push({ de, a, d: `M${p.x + p.w},${p.y + p.h / 2} L${q.x - 6},${q.y + q.h / 2}` });
  };
  FILA1.slice(0, -1).forEach((id, i) => recta(id, FILA1[i + 1]!));
  const t = G.get("troncal")!; const b = G.get("bronce")!;
  out.push({ de: "troncal", a: "bronce", d: `M${t.x + t.w / 2},${t.y + t.h} L${t.x + t.w / 2},262 L${b.x + b.w / 2},262 L${b.x + b.w / 2},${b.y - 6}` });
  FILA2.slice(0, -1).forEach((id, i) => recta(id, FILA2[i + 1]!));
  return out;
}
const ARISTAS = aristas();

export function CaminoDato() {
  const { data: c, error, dataUpdatedAt } = useMonitoreo<Camino>("camino", 3000);
  const [sel, setSel] = useState<string>("gateway");
  if (error && !c) return <Vacio titulo="No disponible" texto={(error as Error).message} />;
  if (!c) return <Vacio titulo="Cargando el camino del dato…" />;
  const por = new Map(c.etapas.map((e) => [e.id, e]));
  const elegida = por.get(sel) ?? c.etapas[0]!;
  return (
    <div className="grid gap-3">
      <Tarjeta titulo="Camino del dato por toda la app · en funcionamiento"
        accion={<span className="text-xs text-tx3">{c.activa ? "corrida en marcha" : "sin corrida: se muestra lo último que hay en la base"} · {horaTexto(new Date(dataUpdatedAt).toISOString())} · cada 3 s</span>}
        pie="Toca una etapa para ver qué hace, en qué archivo está y sus métricas. Color del borde: salud de la etapa (verde en orden, amarillo revisar, rojo falla, gris sin corrida).">
        <div className="overflow-x-auto">
          <Diagrama c={c} por={por} sel={elegida.id} alElegir={setSel} />
        </div>
        <Leyenda />
      </Tarjeta>
      <DetalleEtapa e={elegida} />
      <div className="grid xl:grid-cols-2 gap-3">
        <Indicadores c={c} />
        <Recorrido c={c} />
      </div>
      <Procesos activa={c.activa} />
      {c.central_error && <p className="panel p-3 text-sm text-rojo">Error de la central: {c.central_error}</p>}
    </div>
  );
}

function Diagrama({ c, por, sel, alElegir }: { c: Camino; por: Map<string, Etapa>; sel: string; alElegir: (id: string) => void }) {
  return (
    <svg className="diagrama" viewBox={`0 0 ${W} 480`} width="100%" style={{ minWidth: 900 }} role="img" aria-label="Camino del dato: del terreno a las vistas">
      <defs><marker id="punta-camino" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">
        <path d="M0,0 L10,5 L0,10 z" style={{ fill: "var(--texto-3)" }} /></marker></defs>
      {BANDAS.map((b) => {
        const cajas = b.ids.map((id) => G.get(id)!);
        const x = Math.min(...cajas.map((q) => q.x)) - 12;
        const x2 = Math.max(...cajas.map((q) => q.x + q.w)) + 12;
        const y = cajas[0]!.y - 34;
        return (
          <g key={b.texto}>
            <rect x={x} y={y} width={x2 - x} height={cajas[0]!.h + 46} rx={12}
              style={{ fill: `color-mix(in srgb, var(--${b.tok}) 6%, transparent)`, stroke: `color-mix(in srgb, var(--${b.tok}) 35%, transparent)`, strokeDasharray: "5 5" }} />
            <text className="s" x={x2 - 12} y={y + 18} textAnchor="end" style={{ fill: `var(--${b.tok})`, fontWeight: 600 }}>{b.texto}</text>
          </g>
        );
      })}
      {ARISTAS.map((a, k) => {
        const s = por.get(a.de)?.salud ?? "inactivo";
        const vivo = c.activa && s !== "inactivo" && s !== "falla";
        return (
          <g key={k}>
            <path d={a.d} className={cx("flecha", vivo && "flujo")} markerEnd="url(#punta-camino)"
              style={{ stroke: vivo ? "var(--acento)" : "var(--texto-3)", opacity: vivo ? 0.9 : 0.5 }} />
            {vivo && (
              <circle r={4.5} className="paquete" style={{ fill: "var(--acento)" }}>
                <animateMotion dur={a.de === "troncal" ? "2.4s" : "1.5s"} repeatCount="indefinite" path={a.d} begin={`${(k % 4) * 0.35}s`} />
              </circle>
            )}
          </g>
        );
      })}
      {[...FILA1, ...FILA2].map((id) => {
        const e = por.get(id);
        if (!e) return null;
        const q = G.get(id)!;
        const col = COLOR_SALUD[e.salud];
        return (
          <g key={id} className="etapa" tabIndex={0} role="button" aria-label={`${e.nombre}: ${TEXTO_SALUD[e.salud]}`}
            onClick={() => alElegir(id)} onKeyDown={(ev) => (ev.key === "Enter" || ev.key === " ") && alElegir(id)}>
            <rect className="fondo" x={q.x} y={q.y} width={q.w} height={q.h} rx={10}
              style={{ fill: "var(--superficie-2)", stroke: col, strokeWidth: sel === id ? 3.5 : 2 }} />
            {sel === id && <rect x={q.x - 4} y={q.y - 4} width={q.w + 8} height={q.h + 8} rx={13} style={{ fill: "none", stroke: "var(--acento)", strokeWidth: 1.2, strokeDasharray: "3 3" }} />}
            <circle cx={q.x + q.w - 14} cy={q.y + 16} r={5} style={{ fill: col }} className={e.salud === "ok" && c.activa ? "latido" : undefined} />
            <text className="t" x={q.x + 10} y={q.y + 22}>{e.nombre}</text>
            {e.metricas.slice(0, 4).map((m, j) => (
              <text key={j} className={j === 0 ? "v" : "s"} x={q.x + 10} y={q.y + 44 + 18 * j}>{m.length > 28 ? `${m.slice(0, 27)}…` : m}</text>
            ))}
            <text className="s" x={q.x + 10} y={q.y + q.h - 8} style={{ fill: col, fontWeight: 600 }}>{TEXTO_SALUD[e.salud]}</text>
          </g>
        );
      })}
      <text className="s" x={30} y={472}>Del sensor a la pantalla: la trama de 24 B se arma en el nodo, cruza el aire cifrada, el gateway decide la alerta sin Internet, y la central la refina y la publica por SSE.</text>
    </svg>
  );
}

function Leyenda() {
  return (
    <div className="flex flex-wrap gap-3 text-xs text-tx3 mt-2">
      {(Object.keys(COLOR_SALUD) as Salud[]).map((s) => (
        <span key={s} className="inline-flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full" style={{ background: COLOR_SALUD[s] }} />{TEXTO_SALUD[s]}</span>
      ))}
      <span className="inline-flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-acento" />paquete de datos en tránsito</span>
    </div>
  );
}

function DetalleEtapa({ e }: { e: Etapa }) {
  return (
    <section className="panel p-4 grid md:grid-cols-[1fr_auto] gap-3" style={{ borderLeft: `4px solid ${COLOR_SALUD[e.salud]}` }}>
      <div>
        <div className="flex items-center gap-2"><span className="font-semibold text-base">{e.nombre}</span>
          <span className="text-xs font-semibold" style={{ color: COLOR_SALUD[e.salud] }}>{TEXTO_SALUD[e.salud]}</span></div>
        <p className="text-sm text-tx2 mt-1">{e.que}</p>
        <code className="block text-xs text-acento mt-2">{e.archivo}</code>
      </div>
      <div className="flex flex-wrap md:flex-col gap-1.5">
        {e.metricas.map((m) => <span key={m} className="text-xs px-2 py-1 rounded bg-sup3 num">{m}</span>)}
      </div>
    </section>
  );
}

function Indicadores({ c }: { c: Camino }) {
  return (
    <Tarjeta titulo="Modelo de monitoreo: indicadores frente a su meta"
      pie="Si un indicador sale de su meta, la etapa correspondiente del diagrama cambia de color. Metas tomadas del diseño (docs/RED_LORA.md, docs/FUNCIONAMIENTO.md).">
      <table className="w-full text-sm">
        <thead className="text-xs text-tx3"><tr><th className="text-left font-normal py-1">Indicador</th><th className="text-right font-normal">Ahora</th>
          <th className="text-right font-normal">Meta</th><th className="text-right font-normal">Estado</th></tr></thead>
        <tbody>
          {c.indicadores.map((i) => (
            <tr key={i.nombre} className="border-t border-borde">
              <td className="py-1.5 pr-2">{i.nombre}</td><td className="text-right num">{i.valor}</td><td className="text-right num text-tx3">{i.meta}</td>
              <td className="text-right"><span className="inline-flex items-center gap-1.5 text-xs font-semibold" style={{ color: COLOR_SALUD[i.salud] }}>
                <span className="w-2 h-2 rounded-full" style={{ background: COLOR_SALUD[i.salud] }} />{TEXTO_SALUD[i.salud]}</span></td>
            </tr>
          ))}
        </tbody>
      </table>
    </Tarjeta>
  );
}

function Recorrido({ c }: { c: Camino }) {
  const r = c.recorrido;
  return (
    <Tarjeta titulo={r ? `Recorrido de la última trama · ${nn(r.node_id)} seq ${r.seq}` : "Recorrido de la última trama"}
      pie="Medición, gateway, Plata y Oro van en la hora del escenario; la llegada a la central, en la hora real del equipo (en una corrida acelerada no se restan).">
      {!r ? <Vacio titulo="Sin tramas en Bronce" /> : (
        <ol className="relative border-l-2 border-borde2 ml-2 grid gap-3">
          {r.pasos.map((p, i) => (
            <li key={p.etapa} className="pl-4 relative">
              <span className="absolute -left-[7px] top-1 w-3 h-3 rounded-full border-2" style={{ background: i === r.pasos.length - 1 ? "var(--acento)" : "var(--superficie)", borderColor: "var(--acento)" }} />
              <div className="flex flex-wrap items-baseline gap-x-2">
                <span className="font-semibold text-sm">{p.etapa}</span>
                <span className="num text-xs text-tx3">{p.ts ? new Date(p.ts).toLocaleString("es-CL", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", second: "2-digit" }) : "—"}{p.reloj === "real" ? " (hora real)" : ""}</span>
                {p.desde_medicion_s != null && i > 0 && <span className="num text-xs text-acento" title="respecto de la medición (hora del escenario)">{p.desde_medicion_s >= 0 ? "+" : "−"}{Math.abs(p.desde_medicion_s)} s</span>}
              </div>
              <div className="text-xs text-tx2">{p.detalle}</div>
            </li>
          ))}
          {r.pasos.length < 6 && <li className="pl-4 text-xs text-tx3">Las etapas que faltan llegan con el siguiente ciclo de la central.</li>}
        </ol>
      )}
    </Tarjeta>
  );
}

interface SimProc { activa: boolean; procesos: Record<string, { pid: number; args: string }> }

/** Procesos de la app y por dónde pasa el dato entre ellos. */
function Procesos({ activa }: { activa: boolean }) {
  const fuente = useFuente();
  const { data } = useQuery({ queryKey: ["tesista", "simulacion"], queryFn: () => fuente.tesista("simulacion") as Promise<SimProc>, refetchInterval: 5000 });
  const pid = (k: string) => data?.procesos?.[k]?.pid;
  const cajas: { id: string; x: number; y: number; t: string; s: string; vivo: boolean | null }[] = [
    { id: "terreno", x: 10, y: 40, t: "Proceso «terreno»", s: pid("terreno") ? `PID ${pid("terreno")} · nodos + gateway` : "detenido", vivo: !!pid("terreno") },
    { id: "cola", x: 265, y: 40, t: "Cola del gateway", s: "datos/vivo/cola_central (archivos)", vivo: activa },
    { id: "central", x: 520, y: 40, t: "Proceso «central»", s: pid("central") ? `PID ${pid("central")} · ciclo cada 10 s` : "detenido", vivo: !!pid("central") },
    { id: "pg", x: 775, y: 40, t: "PostgreSQL", s: "base viqu (Bronce, Plata, Oro)", vivo: true },
    { id: "api", x: 775, y: 170, t: "Servicio ViQu (uvicorn)", s: "FastAPI · 127.0.0.1 · /api/v1", vivo: true },
    { id: "nav", x: 520, y: 170, t: "Navegador / iniciador", s: "React · SSE /api/v1/stream", vivo: true },
    { id: "ext", x: 10, y: 170, t: "Fuentes externas", s: "CEAZA-Met, DMC, GloFAS, GDACS", vivo: null },
  ];
  const pos = new Map(cajas.map((c) => [c.id, c]));
  const lin = (a: string, b: string, et: string) => {
    const p = pos.get(a)!; const q = pos.get(b)!;
    const [x1, y1, x2, y2] = p.y === q.y ? (p.x < q.x ? [p.x + 210, p.y + 30, q.x - 6, q.y + 30] : [p.x - 6, p.y + 30, q.x + 216, q.y + 30]) : q.y > p.y ? [p.x + 110, p.y + 60, q.x + 110, q.y - 6] : [p.x + 110, p.y, q.x + 110, q.y + 66];
    const vivo = (p.vivo ?? true) && (q.vivo ?? true) && activa;
    return (
      <g key={a + b}>
        <path d={`M${x1},${y1} L${x2},${y2}`} className={cx("flecha", vivo && "flujo")} markerEnd="url(#punta-proc)" style={{ stroke: vivo ? "var(--acento)" : "var(--texto-3)" }} />
        <text className="s" x={p.y === q.y ? (x1 + x2) / 2 : x1 + 8} y={p.y === q.y ? y1 - 38 : (y1 + y2) / 2 + 4} textAnchor={p.y === q.y ? "middle" : "start"}>{et}</text>
      </g>
    );
  };
  return (
    <Tarjeta titulo="Procesos de la app y cómo se pasan el dato"
      pie="Todo corre en este equipo y escucha solo en 127.0.0.1; el acceso remoto entra por el túnel con Cloudflare Access y usuario de ViQu (docs/PUBLICACION.md).">
      <div className="overflow-x-auto">
        <svg className="diagrama" viewBox="0 0 1000 250" width="100%" style={{ minWidth: 760 }} role="img" aria-label="Procesos de la app">
          <defs><marker id="punta-proc" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">
            <path d="M0,0 L10,5 L0,10 z" style={{ fill: "var(--texto-3)" }} /></marker></defs>
          {lin("terreno", "cola", "tramas")}{lin("cola", "central", "POST bronze")}{lin("central", "pg", "SQL")}
          {lin("pg", "api", "consultas")}{lin("api", "nav", "REST + SSE")}{lin("ext", "terreno", "lluvia 1:1")}
          {cajas.map((c) => {
            const col = c.vivo == null ? "var(--gris)" : c.vivo ? "var(--verde)" : "var(--gris)";
            return (
              <g key={c.id}>
                <rect x={c.x} y={c.y} width={210} height={60} rx={9} style={{ fill: "var(--superficie-2)", stroke: col, strokeWidth: 2 }} />
                <circle cx={c.x + 196} cy={c.y + 14} r={4.5} style={{ fill: col }} />
                <text className="t" x={c.x + 10} y={c.y + 24}>{c.t}</text>
                <text className="s" x={c.x + 10} y={c.y + 44}>{c.s}</text>
              </g>
            );
          })}
        </svg>
      </div>
    </Tarjeta>
  );
}
