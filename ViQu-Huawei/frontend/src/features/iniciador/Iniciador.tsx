// Iniciador de ViQu (ventana nativa pywebview). Misma estética que el visualizador. Habla con Python por
// window.pywebview.api (lanzador/iniciador.py): estado del equipo, preparar la base, simulación, enlace y ventanas.
import {
  Activity, AlertTriangle, CheckCircle2, Copy, Cpu, Database, ExternalLink, KeyRound, Pause, Play, Power, RefreshCw,
  Satellite, Server, ShieldCheck, Square, UserPlus, Users, Wifi, WifiOff, XCircle,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { Boton, cx } from "@/components/base";
import { NOMBRE_VISTA, ROLES } from "@/app/rutas";

interface EstadoIni {
  ocupado: string | null;
  servidor: { vivo: boolean; url: string | null };
  despliegue: string;
  trl: number;
  fase: string;
  fases: Record<string, string>;
  visualizador: boolean;
  base: { ok: boolean; url?: string | null; filas_oro?: number; ultimo?: string; error?: string };
  modelo: { ok: boolean; version?: string; horizontes?: number[]; error?: string };
  simulacion: {
    activa: boolean; sana?: boolean; parcial?: boolean; caidos?: string[]; modo?: string; escenario?: string;
    progreso?: number; factor?: number; pausa?: boolean; sin_enlace?: boolean; sin_satelite?: boolean; camino?: string;
    pendientes?: number; error?: string;
  };
}
interface Opciones {
  situaciones: Record<string, string>;
  modos: Record<string, { nombre: string; texto: string }>;
  catastrofes: { id: string; nombre: string; piloto: boolean }[];
}
interface Usuario { nombre: string; rol: string; rol_nombre: string; vistas: string[] }
interface Linea { t: string; nivel: string; texto: string }
interface Revision { estado: "ok" | "info" | "aviso" | "falla"; que: string; detalle: string; como?: string }

type ApiPy = {
  estado(): Promise<EstadoIni>;
  opciones(): Promise<Opciones>;
  registro(desde: number): Promise<Linea[]>;
  revisar(): Promise<Revision[]>;
  preparar(): Promise<{ ok: boolean; error?: string }>;
  iniciar_servidor(): Promise<{ ok: boolean }>;
  iniciar_simulacion(modo: string, situacion: string, factor: number, evento: string | null): Promise<{ ok: boolean; error?: string }>;
  detener_simulacion(): Promise<{ ok: boolean }>;
  reanudar(): Promise<{ ok: boolean }>;
  cambiar(clave: string, valor: unknown): Promise<{ ok: boolean }>;
  cambiar_fase(fase: string): Promise<{ ok: boolean }>;
  abrir(rol: string, navegador: boolean): Promise<{ ok: boolean; error?: string }>;
  apagar(): Promise<{ ok: boolean; error?: string }>;
  usuarios(): Promise<Usuario[]>;
  crear_usuarios(): Promise<{ ok: boolean; claves: Record<string, string> }>;
  nueva_clave(nombre: string): Promise<{ ok: boolean; claves?: Record<string, string>; error?: string }>;
  tunel(): Promise<{ listo: boolean; falta: string[]; dominio: string | null; explicacion: string }>;
};

declare global {
  interface Window { pywebview?: { api: ApiPy } }
}

function usePy(): ApiPy | null {
  const [api, setApi] = useState<ApiPy | null>(window.pywebview?.api ?? null);
  useEffect(() => {
    if (api) return;
    const listo = () => setApi(window.pywebview?.api ?? null);
    window.addEventListener("pywebviewready", listo);
    const t = window.setInterval(() => window.pywebview?.api && listo(), 300);
    return () => { window.removeEventListener("pywebviewready", listo); clearInterval(t); };
  }, [api]);
  return api;
}

export function Iniciador() {
  const py = usePy();
  const [e, setE] = useState<EstadoIni | null>(null);
  const [op, setOp] = useState<Opciones | null>(null);
  const [log, setLog] = useState<Linea[]>([]);
  const [rev, setRev] = useState<Revision[] | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [modo, setModo] = useState("escenario");
  const [situacion, setSituacion] = useState("tormenta");
  const [evento, setEvento] = useState<string>("");
  const [factor, setFactor] = useState(60);
  const [tunel, setTunel] = useState<{ listo: boolean; falta: string[]; dominio: string | null; explicacion: string } | null>(null);
  const [usuarios, setUsuarios] = useState<Usuario[] | null>(null);
  const [claves, setClaves] = useState<Record<string, string> | null>(null);
  const finLog = useRef<HTMLDivElement>(null);

  const refrescar = useCallback(async () => {
    if (!py) return;
    const [est, l] = await Promise.all([py.estado(), py.registro(0)]);
    setE(est);
    setLog(l);
  }, [py]);

  useEffect(() => {
    document.documentElement.dataset.theme = "dark";
    if (!py) return;
    py.tunel().then(setTunel).catch(() => setTunel(null));
    py.usuarios().then(setUsuarios).catch(() => setUsuarios([]));
    py.opciones().then((o) => { setOp(o); setEvento(o.catastrofes.find((c) => c.piloto)?.id ?? o.catastrofes[0]?.id ?? ""); });
    void refrescar();
    const t = window.setInterval(refrescar, 2000);
    return () => clearInterval(t);
  }, [py, refrescar]);
  useEffect(() => { finLog.current?.scrollIntoView({ block: "end" }); }, [log.length]);

  const hacer = async (p: Promise<{ ok: boolean; error?: string }>) => {
    const r = await p;
    setAviso(r.ok ? null : r.error ?? "No se pudo");
    void refrescar();
  };

  if (!py) {
    return (
      <Pantalla>
        <div className="panel p-6 max-w-xl">
          <h2 className="text-lg font-semibold">Este es el iniciador de ViQu</h2>
          <p className="text-tx2 mt-2 text-sm">Funciona dentro de la ventana «Abrir ViQu». Si lo ves en el navegador, abre el
            visualizador desde la <a className="text-acento underline" href="#/">portada</a>.</p>
        </div>
      </Pantalla>
    );
  }
  const sim = e?.simulacion;
  const hayUsuarios = (usuarios?.length ?? 0) > 0;
  const listo = !!e?.servidor.vivo && !!e?.base.ok && hayUsuarios;
  const mostrarClaves = async (p: Promise<{ ok: boolean; claves?: Record<string, string>; error?: string }>) => {
    const r = await p;
    setAviso(r.ok ? null : r.error ?? "No se pudo");
    if (r.claves && Object.keys(r.claves).length) setClaves(r.claves);
    setUsuarios(await py.usuarios());
    void refrescar();
  };
  return (
    <Pantalla ocupado={e?.ocupado}>
      <div className="grid grid-cols-12 gap-3 min-h-0">
        {/* estado del sistema */}
        <div className="col-span-12 grid grid-cols-2 lg:grid-cols-4 gap-3">
          <Estado icono={<Database size={18} />} titulo="Base de datos" ok={e?.base.ok}
            linea={e?.base.ok ? `${e.base.url}` : e?.base.error ?? "…"}
            sub={e?.base.ok ? `${(e.base.filas_oro ?? 0).toLocaleString("es-CL")} filas en Oro · último ${e.base.ultimo?.slice(0, 16) ?? "—"}` : "PostgreSQL"} />
          <Estado icono={<Cpu size={18} />} titulo="Modelo entrenado" ok={e?.modelo.ok}
            linea={e?.modelo.ok ? `versión ${e.modelo.version ?? "vigente"}` : e?.modelo.error ?? "…"}
            sub={`previsión ${(e?.modelo.horizontes ?? [15, 30, 60, 120]).join(" / ")} min`} />
          <Estado icono={<Server size={18} />} titulo="Servidor Medallón" ok={e?.servidor.vivo}
            linea={e?.servidor.vivo ? e.servidor.url ?? "" : "detenido"} sub={`${e?.despliegue === "nube" ? "Nube" : "Local (edge)"} · TRL ${e?.trl ?? "—"}`} />
          <Estado icono={<Activity size={18} />} titulo="Terreno simulado" ok={sim?.activa ? (sim.sana ?? true) : undefined}
            linea={sim?.activa ? `${sim.escenario ?? sim.modo} · ×${sim.factor ?? 1}` : "sin corrida"}
            sub={sim?.activa ? `avance ${Math.round((sim.progreso ?? 0) * 100)} %${sim.parcial ? ` · caído: ${sim.caidos?.join(", ")}` : ""}` : "datos de la base"} />
        </div>

        {/* columna izquierda: pasos */}
        <div className="col-span-12 lg:col-span-7 flex flex-col gap-3">
          <Bloque n={1} titulo="Preparar" texto="Revisa el equipo y deja la base con la historia procesada y el modelo entrenado (no sobrescribe nada).">
            <div className="flex gap-2 flex-wrap">
              <Boton onClick={async () => setRev(await py.revisar())}><ShieldCheck size={16} /> Revisar el equipo</Boton>
              <Boton onClick={() => hacer(py.preparar())} disabled={!!e?.ocupado}><Database size={16} /> Preparar la base</Boton>
              {!e?.servidor.vivo && <Boton variante="primario" onClick={() => hacer(py.iniciar_servidor())}><Power size={16} /> Iniciar servidor</Boton>}
            </div>
            {rev && (
              <ul className="mt-3 grid sm:grid-cols-2 gap-1 text-xs">
                {rev.map((r) => (
                  <li key={r.que} className="flex gap-1.5" title={r.como}>
                    {r.estado === "ok" ? <CheckCircle2 size={14} className="text-verde shrink-0" /> : r.estado === "falla" ? <XCircle size={14} className="text-rojo shrink-0" />
                      : r.estado === "aviso" ? <AlertTriangle size={14} className="text-amarillo shrink-0" /> : <CheckCircle2 size={14} className="text-tx3 shrink-0" />}
                    <span><b>{r.que}:</b> <span className="text-tx2">{r.detalle}</span></span>
                  </li>
                ))}
              </ul>
            )}
          </Bloque>

          <Bloque n={2} titulo="Datos del terreno" texto="Sin sensores en terreno (TRL 3) los datos vienen de una simulación con la lógica real del firmware, el gateway y la central. Corre aparte y se ve con la franja «SIMULACIÓN».">
            {op && (
              <div className="grid gap-2">
                <div className="grid grid-cols-3 gap-2">
                  {Object.entries(op.modos).map(([k, v]) => (
                    <button key={k} onClick={() => setModo(k)} title={v.texto}
                      className={cx("rounded-lg border p-2 text-left text-sm cursor-pointer min-h-14", modo === k ? "border-acento bg-sup3" : "border-borde hover:bg-sup2")}>
                      <div className="font-semibold">{v.nombre}</div>
                    </button>
                  ))}
                </div>
                <div className="text-xs text-tx3">{op.modos[modo]?.texto}</div>
                <div className="flex gap-2 flex-wrap items-center">
                  {modo === "escenario" && (
                    <>
                      <select value={situacion} onChange={(ev) => setSituacion(ev.target.value)} className="bg-sup2 border border-borde rounded-md h-11 px-2">
                        {Object.entries(op.situaciones).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                      </select>
                      <label className="text-sm text-tx2 flex items-center gap-2">velocidad ×
                        <select value={factor} onChange={(ev) => setFactor(Number(ev.target.value))} className="bg-sup2 border border-borde rounded-md h-11 px-2 num">
                          {[1, 10, 30, 60, 120, 300].map((f) => <option key={f} value={f}>{f}</option>)}
                        </select>
                      </label>
                    </>
                  )}
                  {modo === "catastrofe" && (
                    <select value={evento} onChange={(ev) => setEvento(ev.target.value)} className="bg-sup2 border border-borde rounded-md h-11 px-2 max-w-md">
                      {op.catastrofes.map((c) => <option key={c.id} value={c.id}>{c.nombre}</option>)}
                    </select>
                  )}
                  <Boton variante="primario" disabled={!!e?.ocupado || !e?.base.ok}
                    onClick={() => hacer(py.iniciar_simulacion(modo, situacion, factor, modo === "catastrofe" ? evento : null))}>
                    <Play size={16} /> {sim?.activa ? "Reiniciar corrida" : "Iniciar corrida"}
                  </Boton>
                  {sim?.activa && (
                    <>
                      <Boton onClick={() => hacer(py.cambiar("pausa", !sim.pausa))}>{sim.pausa ? <Play size={16} /> : <Pause size={16} />}{sim.pausa ? "Seguir" : "Pausar"}</Boton>
                      {sim.modo !== "real" && (
                        <label className="text-sm text-tx2 flex items-center gap-2" title="Cambia la velocidad sin reiniciar la corrida">
                          en vivo ×
                          <select value={sim.factor ?? 60} onChange={(ev) => hacer(py.cambiar("factor", Number(ev.target.value)))}
                            className="bg-sup2 border border-borde rounded-md h-11 px-2 num">
                            {[0.5, 1, 2, 5, 10, 30, 60, 120, 300, 600].map((f) => <option key={f} value={f}>{f}</option>)}
                          </select>
                        </label>
                      )}
                      <Boton variante="fantasma" onClick={() => hacer(py.detener_simulacion())}><Square size={16} /> Detener</Boton>
                    </>
                  )}
                  {sim?.parcial && <Boton onClick={() => hacer(py.reanudar())}><RefreshCw size={16} /> Reanudar</Boton>}
                </div>
                {sim?.activa && (
                  <div className="mt-1 grid grid-cols-2 gap-2">
                    <Interruptor activo={!sim.sin_enlace} onClick={() => hacer(py.cambiar("sin_enlace", !sim.sin_enlace))}
                      on={<><Wifi size={16} /> 4G del gateway: conectado</>} off={<><WifiOff size={16} /> 4G cortado → respaldo satelital</>} />
                    <Interruptor activo={!sim.sin_satelite} onClick={() => hacer(py.cambiar("sin_satelite", !sim.sin_satelite))}
                      on={<><Satellite size={16} /> Iridium disponible</>} off={<><Satellite size={16} /> Iridium caído</>} />
                    <div className="col-span-2 text-xs text-tx3">Camino activo gateway → servidor: <b className="text-tx2">{sim.camino ?? "—"}</b>
                      {sim.pendientes != null && <> · {sim.pendientes} tramas en cola (llegan al volver el 4G)</>}</div>
                  </div>
                )}
              </div>
            )}
          </Bloque>

          <Bloque n={3} titulo="Usuarios" texto="Para entrar al visualizador siempre se pide usuario y clave; el rol lo decide el usuario. Crea uno por rol (las claves se muestran una sola vez).">
            <TarjetaUsuarios usuarios={usuarios} claves={claves} ocupado={!!e?.ocupado}
              crear={() => mostrarClaves(py.crear_usuarios())} nueva={(n) => mostrarClaves(py.nueva_clave(n))}
              cerrarClaves={() => setClaves(null)} />
          </Bloque>

          <Bloque n={4} titulo="Abrir el visualizador" texto="Cada ventana abre la portada con el usuario del rol ya escrito: falta la clave. Puedes abrir varias a la vez (por ejemplo, Jefatura en el proyector y Analista en el notebook).">
            {usuarios && !hayUsuarios && (
              <div className="text-sm text-amarillo mb-2 inline-flex items-center gap-2"><AlertTriangle size={16} /> Crea los usuarios primero (paso 3).</div>
            )}
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
              {ROLES.map((r) => (
                <button key={r.id} disabled={!listo} onClick={() => hacer(py.abrir(r.id, false))}
                  className="panel p-3 text-left hover:border-acento disabled:opacity-40 cursor-pointer min-h-24 transition">
                  <div className="font-semibold">{r.corto}</div>
                  <div className="text-xs text-tx3 mt-1 line-clamp-2">{r.pregunta}</div>
                </button>
              ))}
            </div>
            <div className="flex gap-2 mt-2 flex-wrap">
              <Boton disabled={!e?.servidor.vivo} onClick={() => hacer(py.abrir("demo", false))}>Modo feria (escenarios grabados)</Boton>
              <Boton variante="fantasma" disabled={!e?.servidor.vivo || !hayUsuarios} onClick={() => hacer(py.abrir("", true))}><ExternalLink size={16} /> Abrir en el navegador</Boton>
            </div>
          </Bloque>
        </div>

        {/* columna derecha: fase y registro */}
        <div className="col-span-12 lg:col-span-5 flex flex-col gap-3 min-h-0">
          <section className="panel p-4">
            <div className="etiqueta">Fase de despliegue</div>
            <div className="flex gap-2 mt-2 flex-wrap">
              {e && Object.entries(e.fases).map(([k, v]) => (
                <button key={k} onClick={() => hacer(py.cambiar_fase(k))}
                  className={cx("px-3 min-h-11 rounded-lg border text-sm cursor-pointer", e.fase === k ? "border-acento bg-sup3 font-semibold" : "border-borde hover:bg-sup2")}>
                  {v}
                </button>
              ))}
            </div>
            <div className="text-xs text-tx3 mt-2">Fase 1: Quebrada Santa Gracia → 2: comuna → 3: comunas aledañas → 4: Región de Coquimbo.</div>
          </section>
          <section className="panel p-4">
            <div className="etiqueta">Publicar en Internet</div>
            <p className="text-sm text-tx2 mt-1">{tunel?.explicacion ?? "Túnel con nombre + Cloudflare Access (sin abrir puertos)."}</p>
            <button disabled role="switch" aria-checked={false}
              className="mt-2 min-h-11 rounded-lg border border-borde px-3 text-sm text-tx3 cursor-not-allowed">
              {tunel?.listo ? `Listo para ${tunel.dominio}: actívalo con python -m lanzador.tunel iniciar` : "Deshabilitado: falta configurar"}
            </button>
            {tunel && !tunel.listo && (
              <ul className="mt-2 text-xs text-tx3 list-disc pl-5 space-y-0.5">
                {tunel.falta.map((f) => <li key={f}>{f}</li>)}
              </ul>
            )}
            <div className="text-xs text-tx3 mt-2">Pasos en docs/PUBLICACION.md. Mientras tanto ViQu solo se usa en este equipo
              (127.0.0.1); la API pública de datos está en /api/datos/docs.</div>
          </section>
          <section className="panel p-4">
            <div className="etiqueta">Servicio</div>
            <p className="text-sm text-tx2 mt-1">Cerrar esta ventana <b>no</b> apaga ViQu: el servidor (solo en este equipo,
              127.0.0.1) y la simulación siguen para los visualizadores abiertos.</p>
            <Boton variante="peligro" className="mt-2" disabled={!e?.servidor.vivo || !!e?.ocupado}
              onClick={() => { if (window.confirm("¿Apagar ViQu? Se detienen el servidor y la simulación; los visualizadores abiertos quedarán sin datos.")) void hacer(py.apagar()); }}>
              <Power size={16} /> Apagar ViQu
            </Boton>
          </section>
          <section className="panel p-4 flex-1 min-h-64 flex flex-col">
            <div className="etiqueta mb-2">Registro</div>
            <div className="flex-1 overflow-auto bg-fondo rounded-md border border-borde p-2 text-xs num leading-relaxed">
              {log.map((l, i) => (
                <div key={i} className={l.nivel === "error" ? "text-rojo" : l.nivel === "ok" ? "text-verde" : "text-tx2"}>
                  <span className="text-tx3">{l.t}</span> {l.texto}
                </div>
              ))}
              <div ref={finLog} />
            </div>
          </section>
          {aviso && <div className="panel p-3 text-sm text-amarillo border-amarillo">{aviso}</div>}
        </div>
      </div>
    </Pantalla>
  );
}

function Pantalla({ children, ocupado }: { children: ReactNode; ocupado?: string | null }) {
  return (
    <div className="h-full overflow-auto bg-fondo">
      <header className="flex items-center gap-3 px-5 h-16 border-b border-borde bg-sup sticky top-0 z-10">
        <img src="./viqu.svg" alt="" className="w-9 h-9" />
        <div>
          <div className="font-bold tracking-wide">ViQu · Iniciador</div>
          <div className="text-[11px] text-tx3 -mt-0.5">Vigía de Quebrada · servidor Medallón local</div>
        </div>
        {ocupado && <span className="ml-auto text-sm text-acento latido inline-flex items-center gap-2"><RefreshCw size={14} className="animate-spin" /> {ocupado}…</span>}
      </header>
      <div className="p-4">{children}</div>
    </div>
  );
}

function Estado({ icono, titulo, ok, linea, sub }: { icono: ReactNode; titulo: string; ok: boolean | undefined; linea: string; sub: string }) {
  const c = ok === undefined ? "var(--gris)" : ok ? "var(--verde)" : "var(--rojo)";
  return (
    <div className="panel p-4 min-w-0" style={{ borderTop: `3px solid ${c}` }}>
      <div className="flex items-center gap-2 text-tx2">{icono}<span className="etiqueta">{titulo}</span>
        <span className="ml-auto w-2.5 h-2.5 rounded-full" style={{ background: c }} /></div>
      <div className="font-semibold mt-2 truncate" title={linea}>{linea}</div>
      <div className="text-xs text-tx3 mt-0.5 truncate" title={sub}>{sub}</div>
    </div>
  );
}

function Bloque({ n, titulo, texto, children }: { n: number; titulo: string; texto: string; children: ReactNode }) {
  return (
    <section className="panel p-4">
      <div className="flex items-center gap-2">
        <span className="num w-7 h-7 grid place-items-center rounded-full bg-acento text-fondo text-sm font-bold">{n}</span>
        <h2 className="text-lg font-semibold">{titulo}</h2>
      </div>
      <p className="text-sm text-tx2 mt-1 mb-3">{texto}</p>
      {children}
    </section>
  );
}

function Interruptor({ activo, onClick, on, off }: { activo: boolean; onClick: () => void; on: ReactNode; off: ReactNode }) {
  return (
    <button onClick={onClick} role="switch" aria-checked={activo}
      className={cx("min-h-11 rounded-lg border px-3 text-sm inline-flex items-center gap-2 cursor-pointer",
        activo ? "border-verde/50 text-verde" : "border-amarillo text-amarillo bg-sup3")}>
      {activo ? on : off}
    </button>
  );
}

function TarjetaUsuarios({ usuarios, claves, ocupado, crear, nueva, cerrarClaves }: {
  usuarios: Usuario[] | null; claves: Record<string, string> | null; ocupado: boolean;
  crear: () => void; nueva: (nombre: string) => void; cerrarClaves: () => void;
}) {
  const [copiado, setCopiado] = useState(false);
  const texto = claves ? Object.entries(claves).map(([n, k]) => `${n}\t${k}`).join("\n") : "";
  const copiar = async () => {
    try {
      await navigator.clipboard.writeText(texto);
      setCopiado(true);
    } catch {
      setCopiado(false);
    }
  };
  const faltan = ROLES.filter((r) => !usuarios?.some((u) => u.rol === r.id));
  return (
    <div className="grid gap-2">
      {claves && (
        <div className="rounded-lg border border-amarillo bg-sup3 p-3">
          <div className="text-sm font-semibold text-amarillo inline-flex items-center gap-2"><KeyRound size={16} /> Anota estas claves: no se vuelven a mostrar</div>
          <table className="mt-2 text-sm num">
            <tbody>
              {Object.entries(claves).map(([n, k]) => (
                <tr key={n}><td className="pr-4 text-tx2">{n}</td><td className="select-all font-semibold">{k}</td></tr>
              ))}
            </tbody>
          </table>
          <div className="flex gap-2 mt-2">
            <Boton onClick={copiar}><Copy size={16} /> {copiado ? "Copiadas" : "Copiar"}</Boton>
            <Boton variante="fantasma" onClick={() => { setCopiado(false); cerrarClaves(); }}>Ya las anoté</Boton>
          </div>
        </div>
      )}
      {usuarios === null ? <div className="text-sm text-tx3">Cargando…</div> : usuarios.length === 0 ? (
        <div className="text-sm text-tx2 inline-flex items-center gap-2"><Users size={16} /> Aún no hay usuarios: nadie puede entrar al visualizador.</div>
      ) : (
        <ul className="grid gap-1 text-sm">
          {usuarios.map((u) => (
            <li key={u.nombre} className="flex items-center gap-2 flex-wrap">
              <b className="min-w-24">{u.nombre}</b>
              <span className="text-tx3">{u.rol_nombre}</span>
              <span className="text-xs text-tx3">· ve {u.vistas.map((v) => NOMBRE_VISTA[v] ?? v).join(", ") || "—"}</span>
              <Boton variante="fantasma" className="ml-auto" disabled={ocupado} onClick={() => {
                if (window.confirm(`¿Nueva clave para ${u.nombre}? La actual deja de servir.`)) nueva(u.nombre);
              }}><KeyRound size={14} /> Nueva clave</Boton>
            </li>
          ))}
        </ul>
      )}
      {faltan.length > 0 && (
        <div>
          <Boton variante={usuarios?.length ? "secundario" : "primario"} disabled={ocupado} onClick={crear}>
            <UserPlus size={16} /> Crear usuarios por rol ({faltan.map((r) => r.corto).join(", ")})
          </Boton>
        </div>
      )}
    </div>
  );
}
