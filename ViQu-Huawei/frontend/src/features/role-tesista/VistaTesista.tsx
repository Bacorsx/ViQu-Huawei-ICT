// Tesista: área «Monitoreo y análisis» (camino del dato con su modelo de monitoreo, simulación en vivo, topología,
// manual y decodificador de la trama, conexiones de equipos; features/monitoreo) y área «Cómo funciona por dentro».
// Por dentro: aspectos informáticos de cada parte del sistema, con datos reales del momento (central/tesista.py).
// Simulación (procesos, reloj, nodos, gateway, trama de 24 B decodificada) · Medallón (tablas, tiempos, modelo) ·
// Visualización (servicio, contrato, peso del estado, build, seguridad). Cada parte abre con su flujo y los archivos.
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Cpu, Database, MonitorSmartphone } from "lucide-react";
import type { ReactNode } from "react";
import { useFuente } from "@/app/datos";
import { Tarjeta, Vacio, cx, formato, horaTexto } from "@/components/base";
import { Pestanas, Plegable, usePestana } from "@/components/Plegable";
import { CaminoDato } from "@/features/monitoreo/CaminoDato";
import { SimulacionVivo } from "@/features/monitoreo/SimulacionVivo";
import { Topologia } from "@/features/monitoreo/Topologia";
import { ConexionesEquipos, DecodificarTrama, ManualTrama } from "@/features/monitoreo/Trama";

type Parte = "camino" | "vivo" | "topologia" | "manual" | "decodificar" | "conexiones" | "simulacion" | "medallon" | "visualizacion";
const MONITOREO: { id: Parte; nombre: string }[] = [
  { id: "camino", nombre: "Camino del dato" }, { id: "vivo", nombre: "Simulación en vivo" }, { id: "topologia", nombre: "Topología" },
  { id: "manual", nombre: "Manual de trama" }, { id: "decodificar", nombre: "Decodificar trama" }, { id: "conexiones", nombre: "Conexiones de equipos" }];
const POR_DENTRO: { id: Parte; nombre: string }[] = [
  { id: "simulacion", nombre: "Simulación (procesos)" }, { id: "medallon", nombre: "Medallón" }, { id: "visualizacion", nombre: "Visualización" }];
type Paso = [string, string, string];

export function VistaTesista() {
  const [p, setP] = usePestana<Parte>("tesista", "camino");
  const enMonitoreo = !POR_DENTRO.some((x) => x.id === p);
  return (
    <div className="h-full overflow-auto p-3 grid gap-3 content-start auto-rows-max">
      <div className="flex items-center gap-1 flex-wrap" role="tablist" aria-label="Área">
        {[{ id: true, n: "Monitoreo y análisis", d: "red, equipos, trama y camino del dato" }, { id: false, n: "Cómo funciona por dentro", d: "procesos, Medallón y visualización" }].map((a) => (
          <button key={String(a.id)} role="tab" aria-selected={enMonitoreo === a.id} onClick={() => setP(a.id ? "camino" : "simulacion")}
            className={cx("px-3 py-1.5 rounded-lg text-left cursor-pointer", enMonitoreo === a.id ? "bg-sup2" : "hover:bg-sup2 text-tx2")}>
            <span className={cx("block text-sm", enMonitoreo === a.id && "font-semibold text-acento")}>{a.n}</span>
            <span className="block text-[11px] text-tx3">{a.d}</span>
          </button>
        ))}
      </div>
      <Pestanas<Parte> valor={p} onCambio={setP} opciones={enMonitoreo ? MONITOREO : POR_DENTRO} />
      {p === "camino" && <CaminoDato />}
      {p === "vivo" && <SimulacionVivo />}
      {p === "topologia" && <Topologia />}
      {p === "manual" && <ManualTrama />}
      {p === "decodificar" && <DecodificarTrama />}
      {p === "conexiones" && <ConexionesEquipos />}
      {p === "simulacion" && <Simulacion />}
      {p === "medallon" && <Medallon />}
      {p === "visualizacion" && <Visualizacion />}
    </div>
  );
}

function useParte<T>(parte: "simulacion" | "medallon" | "visualizacion") {
  const fuente = useFuente();
  return useQuery({ queryKey: ["tesista", parte], queryFn: () => fuente.tesista(parte) as Promise<T>, refetchInterval: 5000 });
}

function Flujo({ pasos, icono }: { pasos: Paso[]; icono: ReactNode }) {
  return (
    <div className="panel p-4">
      <div className="flex items-stretch gap-2 overflow-x-auto">
        {pasos.map(([n, archivo, que], i) => (
          <div key={n} className="flex items-stretch gap-2 min-w-56 flex-1">
            <div className="flex-1 bg-sup2 border border-borde rounded-lg p-3">
              <div className="flex items-center gap-2 font-semibold">{icono}{n}</div>
              <div className="text-xs text-tx2 mt-1">{que}</div>
              <code className="block text-[11px] text-acento mt-2 break-words">{archivo}</code>
            </div>
            {i < pasos.length - 1 && <ArrowRight className="self-center text-tx3 shrink-0" size={18} />}
          </div>
        ))}
      </div>
    </div>
  );
}

function Dato({ n, v, sub }: { n: string; v: ReactNode; sub?: ReactNode }) {
  return (
    <div className="bg-sup2 border border-borde rounded-lg p-3 min-w-0">
      <div className="etiqueta truncate">{n}</div>
      <div className="num text-xl font-semibold mt-0.5 truncate">{v ?? "—"}</div>
      {sub && <div className="text-xs text-tx3 truncate">{sub}</div>}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------- simulación
interface Sim {
  activa: boolean; sana: boolean; caidos: string[]; modo: string | null; escenario: string | null; factor: number | null;
  pausa: boolean; progreso: number | null; t_virtual: string | null; terreno_texto: string | null;
  procesos: Record<string, { pid: number; args: string }>;
  nodos: { id: number; nombre: string; rol: string; seq: number; soc: number; modo_rapido: boolean; apagado: boolean;
    rssi_dbm: number | null; entregado: boolean | null; bateria_mv: number | null;
    real: { nivel_cm: number; lluvia_mm_h: number; humedad_pct: number; vib_um_s: number } | null }[];
  gateway: Record<string, number | string | null> | null;
  central_enlace: { camino?: string; pendientes?: number; entregados?: number } | null;
  central: { ciclo: number | null; tiempos_s: Record<string, number> | null; silver: Record<string, number> | null } ;
  trama: { node_id: number; seq: number; rx: string; hex: string; mac_ok: boolean | null; error?: string;
    campos: { campo: string; offset: number; largo: number; hex: string; valor: string; unidad: string; descripcion: string }[];
    flags: { bit: number; nombre: string }[] } | null;
  proceso: Paso[];
}

function Simulacion() {
  const { data: s, error } = useParte<Sim>("simulacion");
  if (error) return <Vacio titulo="No disponible" texto={(error as Error).message} />;
  if (!s) return <Vacio titulo="Cargando…" />;
  return (
    <>
      <Flujo pasos={s.proceso} icono={<Cpu size={16} className="text-acento" />} />
      <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
        <Dato n="Corrida" v={s.activa ? (s.sana ? "en marcha" : "parcial") : "detenida"} sub={s.escenario ?? s.modo ?? ""} />
        <Dato n="Velocidad" v={s.pausa ? "pausa" : s.factor != null ? `×${s.factor}` : "—"} sub="escenario / tiempo real" />
        <Dato n="Hora del escenario" v={horaTexto(s.t_virtual, true)} sub={s.terreno_texto ?? ""} />
        <Dato n="Avance" v={s.progreso != null ? `${Math.round(s.progreso * 100)} %` : "—"} />
        <Dato n="Ciclos de la central" v={s.central?.ciclo} sub={s.central?.tiempos_s ? Object.entries(s.central.tiempos_s).map(([k, v]) => `${k} ${v}s`).join(" · ") : ""} />
        <Dato n="Enlace al servidor" v={s.central_enlace?.camino ?? "—"} sub={`${s.central_enlace?.pendientes ?? 0} en cola · ${s.central_enlace?.entregados ?? 0} entregados`} />
      </div>
      <Tarjeta titulo="Nodos simulados (misma lógica que el firmware)">
        <table className="w-full text-sm">
          <thead className="text-xs text-tx3"><tr><th className="text-left font-normal">Nodo</th><th className="text-right font-normal">seq</th>
            <th className="text-right font-normal">Batería</th><th className="text-right font-normal">RSSI</th><th className="text-left font-normal pl-3">Modo</th>
            <th className="text-right font-normal">Nivel real</th><th className="text-right font-normal">Lluvia real</th></tr></thead>
          <tbody className="num">
            {s.nodos.map((n) => (
              <tr key={n.id} className="border-t border-borde">
                <td className="py-1.5 font-sans">{n.nombre?.split(" (")[0]}</td><td className="text-right">{n.seq}</td>
                <td className="text-right">{n.soc != null ? `${Math.round(n.soc * 100)} %` : "—"}</td>
                <td className="text-right">{n.rssi_dbm ?? "—"}</td>
                <td className="pl-3 font-sans">{n.apagado ? "apagado" : n.modo_rapido ? "rápido (~10 s)" : "ahorro (5 min)"}</td>
                <td className="text-right">{n.real ? `${formato(n.real.nivel_cm, 1)} cm` : "—"}</td>
                <td className="text-right">{n.real ? `${formato(n.real.lluvia_mm_h, 1)} mm/h` : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="text-xs text-tx3 mt-2">«Real» es la verdad del simulador; lo que ve el sistema es lo que mide el sensor y llega por radio.</p>
      </Tarjeta>
      {s.gateway && (
        <Plegable titulo="Gateway: contadores" clave="tes-gw" resumen={`${s.gateway.recibidos ?? 0} recibidas · ${s.gateway.rechazados ?? 0} rechazadas`}>
          <div className="grid grid-cols-2 md:grid-cols-6 gap-2">
            {Object.entries(s.gateway).map(([k, v]) => <Dato key={k} n={k.replace(/_/g, " ")} v={typeof v === "number" ? v : String(v ?? "—").slice(0, 19)} />)}
          </div>
        </Plegable>
      )}
      {s.trama && !s.trama.error && (
        <Plegable titulo="Última trama recibida, byte a byte (24 B)" clave="tes-trama" abierta
          resumen={`N${String(s.trama.node_id).padStart(2, "0")} seq ${s.trama.seq}`}>
          <code className="block text-xs bg-sup2 rounded p-2 break-all mb-2">{s.trama.hex.match(/.{2}/g)?.join(" ")}</code>
          <table className="w-full text-xs">
            <thead className="text-tx3"><tr><th className="text-left font-normal">Campo</th><th className="text-right font-normal">Offset</th>
              <th className="text-right font-normal">Bytes</th><th className="text-left font-normal pl-3">Hex</th><th className="text-left font-normal">Valor</th>
              <th className="text-left font-normal">Descripción</th></tr></thead>
            <tbody>
              {s.trama.campos.map((c) => (
                <tr key={c.campo} className="border-t border-borde">
                  <td className="py-1 font-semibold">{c.campo}</td><td className="text-right num">{c.offset}</td><td className="text-right num">{c.largo}</td>
                  <td className="pl-3 num text-acento">{c.hex}</td><td className="num">{c.valor} {c.unidad}</td><td className="text-tx3">{c.descripcion}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className={cx("text-xs mt-2", s.trama.mac_ok ? "text-verde" : "text-rojo")}>
            MAC (HMAC-SHA256 truncado a 4 B con la clave del nodo): {s.trama.mac_ok ? "verificado" : "no coincide"}
            {s.trama.flags.length > 0 && ` · flags: ${s.trama.flags.map((f) => f.nombre).join(", ")}`}
          </p>
        </Plegable>
      )}
    </>
  );
}

// ------------------------------------------------------------------------------------------------- medallón
interface Med {
  capas: Record<"bronce" | "plata" | "oro", { tabla: string; descripcion: string; filas: number | null; ultimo: string | null; mb: number | null }[]>;
  ciclo: { ciclo: number | null; tiempos_s: Record<string, number> | null; silver: Record<string, number> | null;
    gold: Record<string, number> | null; prediccion: Record<string, number> | null; error: string | null };
  base: Record<string, unknown>; modelo: { version: string | null; experimental: boolean; horizontes: Record<string, Record<string, number>> };
  proceso: Paso[];
}
const COLOR_CAPA = { bronce: "#b0763c", plata: "#8e9bb0", oro: "#d9a520" } as const;

function Medallon() {
  const { data: m, error } = useParte<Med>("medallon");
  if (error) return <Vacio titulo="No disponible" texto={(error as Error).message} />;
  if (!m) return <Vacio titulo="Cargando…" />;
  return (
    <>
      <Flujo pasos={m.proceso} icono={<Database size={16} className="text-acento" />} />
      <div className="grid md:grid-cols-3 gap-3">
        {(["bronce", "plata", "oro"] as const).map((c) => (
          <section key={c} className="panel p-4" style={{ borderTop: `3px solid ${COLOR_CAPA[c]}` }}>
            <div className="font-semibold uppercase tracking-wide" style={{ color: COLOR_CAPA[c] }}>{c}</div>
            {m.capas[c].map((t) => (
              <div key={t.tabla} className="mt-2 text-sm">
                <div className="flex justify-between"><code className="text-xs">{t.tabla}</code>
                  <span className="num">{t.filas?.toLocaleString("es-CL") ?? "—"} filas · {t.mb ?? "—"} MB</span></div>
                <div className="text-xs text-tx3">{t.descripcion} · último {horaTexto(t.ultimo, true)}</div>
              </div>
            ))}
          </section>
        ))}
      </div>
      <div className="grid md:grid-cols-2 gap-3">
        <Tarjeta titulo="Último ciclo de la central en vivo">
          {m.ciclo.ciclo == null ? <div className="text-sm text-tx3">Sin corrida en vivo.</div> : (
            <div className="grid grid-cols-3 gap-2">
              <Dato n="Ciclo" v={m.ciclo.ciclo} />
              {Object.entries(m.ciclo.tiempos_s ?? {}).map(([k, v]) => <Dato key={k} n={`Tiempo ${k}`} v={`${v} s`} />)}
              {Object.entries(m.ciclo.silver ?? {}).slice(0, 3).map(([k, v]) => <Dato key={k} n={k.replace(/_/g, " ")} v={v} />)}
            </div>
          )}
          {m.ciclo.error && <div className="text-xs text-rojo mt-2">{m.ciclo.error}</div>}
        </Tarjeta>
        <Tarjeta titulo={`Modelo vigente${m.modelo.experimental ? " (experimental)" : ""}`}>
          <div className="text-xs text-tx3 mb-2">versión <code>{m.modelo.version ?? "—"}</code> · un XGBoost por horizonte; la alerta sale del nivel proyectado con umbral por validación anidada</div>
          <table className="w-full text-sm num">
            <thead className="text-xs text-tx3"><tr><th className="text-left font-normal">Horizonte</th>
              {["precision", "deteccion", "pr_auc", "nse"].map((k) => <th key={k} className="text-right font-normal">{k}</th>)}</tr></thead>
            <tbody>
              {Object.entries(m.modelo.horizontes).map(([h, v]) => (
                <tr key={h} className="border-t border-borde"><td className="py-1">{h} min</td>
                  {["precision", "deteccion", "pr_auc", "nse"].map((k) => <td key={k} className="text-right">{v[k] != null ? formato(Number(v[k]), 3) : "—"}</td>)}</tr>
              ))}
            </tbody>
          </table>
        </Tarjeta>
      </div>
    </>
  );
}

// ------------------------------------------------------------------------------------------------- visualización
interface Vis {
  servicio: { vivo: boolean; pid: number | null; url: string | null; desde: string | null };
  estado_ms: number; estado_bytes: number; ciclo_s: number; endpoints: number; esquemas: number; rutas: string[];
  build: { archivos: number; kb_total: number; mayores: { archivo: string; kb: number }[] };
  dependencias: Record<string, string>; seguridad: Record<string, string>; proceso: Paso[];
}

function Visualizacion() {
  const { data: v, error } = useParte<Vis>("visualizacion");
  if (error) return <Vacio titulo="No disponible" texto={(error as Error).message} />;
  if (!v) return <Vacio titulo="Cargando…" />;
  return (
    <>
      <Flujo pasos={v.proceso} icono={<MonitorSmartphone size={16} className="text-acento" />} />
      <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
        <Dato n="Servicio" v={v.servicio.vivo ? "en marcha" : "detenido"} sub={`PID ${v.servicio.pid ?? "—"} · desde ${v.servicio.desde?.slice(11, 16) ?? "—"}`} />
        <Dato n="Cálculo de /estado" v={`${v.estado_ms} ms`} sub="Oro → contrato" />
        <Dato n="Peso de /estado" v={`${(v.estado_bytes / 1024).toFixed(1)} KB`} sub="por evento SSE (meta < 10 KB)" />
        <Dato n="Ciclo" v={`${v.ciclo_s} s`} sub="del reloj de los datos" />
        <Dato n="Endpoints" v={v.endpoints} sub={`${v.esquemas} esquemas en el contrato`} />
        <Dato n="Build del cliente" v={`${(v.build.kb_total / 1024).toFixed(1)} MB`} sub={`${v.build.archivos} archivos`} />
      </div>
      <div className="grid md:grid-cols-2 gap-3">
        <Tarjeta titulo="Seguridad del acceso">
          <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
            {Object.entries(v.seguridad).map(([k, x]) => (<div key={k} className="contents"><dt className="text-tx3">{k.replace(/_/g, " ")}</dt><dd>{x}</dd></div>))}
          </dl>
        </Tarjeta>
        <Tarjeta titulo="Dependencias del cliente (versiones fijadas)">
          <div className="flex flex-wrap gap-1">
            {Object.entries(v.dependencias).map(([k, x]) => <span key={k} className="text-xs px-2 py-0.5 rounded bg-sup3 num">{k} {x}</span>)}
          </div>
          <div className="etiqueta mt-3 mb-1">Archivos más pesados del build</div>
          {v.build.mayores.map((a) => <div key={a.archivo} className="flex justify-between text-xs num"><span>{a.archivo}</span><span>{a.kb} KB</span></div>)}
        </Tarjeta>
      </div>
      <Plegable titulo={`Endpoints del servidor (${v.endpoints})`} clave="tes-rutas">
        <div className="columns-1 md:columns-3 text-xs num">{v.rutas.map((r) => <div key={r}>{r}</div>)}</div>
      </Plegable>
    </>
  );
}
