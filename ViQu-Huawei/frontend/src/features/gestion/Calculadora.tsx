// Calculadora en vivo: modificar o agregar partes de cada tipo de nodo, cantidad de nodos por quebrada (con comuna y
// fase), costos de operación y fases incluidas. Cada cambio se envía al servidor (espera de 300 ms) y el resultado a
// 1, 3, 5 y 10 años se actualiza sin recargar. Escenarios guardables y exportación CSV.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Plus, RotateCcw, Save, Trash2 } from "lucide-react";
import { useEffect, useMemo, useState, type Dispatch, type SetStateAction } from "react";
import { useFuente } from "@/app/datos";
import { Boton, Tarjeta, Vacio, cx } from "@/components/base";
import type { CatalogoGestion, ConfigGestion, FilaDesglose, Operacion, Parte } from "@/types/gestion";
import { useUI } from "@/store/ui";
import { clp, millones } from "./VistaGestion";

const HS = [1, 3, 5, 10];
const NOMBRE_OP: Record<keyof Operacion, string> = {
  visitas_quebrada_anio: "Visitas de mantención por quebrada al año", costo_visita: "Costo por visita (CLP)",
  conectividad_mes_gateway: "Conectividad por gateway al mes (CLP)", servidor_mes: "Servidor y respaldo al mes (CLP)",
  energia_anio_gateway: "Energía por gateway al año (CLP)", personal_mes: "Personal de operación al mes (CLP)",
  reserva_danos_pct: "Reserva por robos y daños (% del equipo)", aluviones_quebrada_anio: "Aluviones por quebrada al año",
};

function useRetrasado<T>(v: T, ms = 300): T {
  const [d, setD] = useState(v);
  useEffect(() => {
    const t = window.setTimeout(() => setD(v), ms);
    return () => clearTimeout(t);
  }, [v, ms]);
  return d;
}

export function Calculadora({ cat, cfg, setCfg }: { cat: CatalogoGestion; cfg: ConfigGestion; setCfg: Dispatch<SetStateAction<ConfigGestion | null>> }) {
  const fuente = useFuente();
  const qc = useQueryClient();
  const [eq, setEq] = useState("sensor");
  const [h, setH] = useState(10);
  const [nombre, setNombre] = useState("");
  const [aviso, setAviso] = useState<string | null>(null);
  const soloLectura = useUI((s) => s.rol) === "tesista";
  const retrasada = useRetrasado(cfg);
  const { data: r, isFetching, error } = useQuery({
    queryKey: ["gestion", "calc", JSON.stringify(retrasada)], queryFn: () => fuente.gestionCalcular(retrasada),
    placeholderData: (p) => p,
  });
  const { data: escenarios } = useQuery({ queryKey: ["gestion", "escenarios"], queryFn: () => fuente.gestionEscenarios() });

  const cambiar = (f: (c: ConfigGestion) => void) => setCfg((c) => {
    if (!c) return c;
    const n = structuredClone(c);
    f(n);
    return n;
  });
  const parte = (i: number, k: keyof Parte, v: string) => cambiar((c) => {
    const p = c.bom[eq]![i]!;
    (p as unknown as Record<string, unknown>)[k] = ["clp", "vida_anios", "cantidad"].includes(k) ? Number(v) : v;
  });
  const fila = (i: number, k: string, v: string) => cambiar((c) => {
    const f = c.inventario[i]! as unknown as Record<string, unknown>;
    f[k] = ["quebrada", "comuna", "tipo_gateway"].includes(k) ? v : Number(v);
  });

  const exportar = () => {
    if (!r) return;
    const filas = [["Quebrada", "Comuna", "Fase", "Quebradas", "Sensores", "Inversión", ...HS.map((x) => `Total ${x} años`)],
      ...r.por_quebrada.map((q) => [q.quebrada, q.comuna, q.fase, q.quebradas, q.sensores, q.inversion, ...HS.map((x) => q[`total_${x}`])]),
      [], ["Año", ...Object.values(cat.categorias), "Total", "Acumulado"],
      ...r.anual.map((a) => [a.anio, ...Object.keys(cat.categorias).map((k) => a[k]), a.total, a.acumulado])];
    const csv = filas.map((f) => f.map((x) => `"${String(x ?? "").replace(/"/g, '""')}"`).join(";")).join("\n");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob(["﻿" + csv], { type: "text/csv;charset=utf-8" }));
    a.download = `viqu_costos_${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
  };
  const guardar = async () => {
    try {
      const g = await fuente.gestionGuardar(nombre || `Escenario ${new Date().toLocaleString("es-CL")}`, cfg);
      setAviso(`Guardado «${g.nombre}»`);
      qc.invalidateQueries({ queryKey: ["gestion", "escenarios"] });
    } catch (e) {
      setAviso(e instanceof Error ? e.message : "No se pudo guardar");
    }
  };

  const partes = cfg.bom[eq] ?? [];
  const costoEq = useMemo(() => partes.reduce((s, p) => s + (Number(p.clp) || 0) * (Number(p.cantidad) || 0), 0), [partes]);

  return (
    <div className="grid grid-cols-12 gap-3 content-start auto-rows-max">
      {/* resultado siempre visible */}
      <div className="col-span-12 panel p-3 flex items-center gap-4 flex-wrap sticky top-0 z-10">
        {HS.map((x) => (
          <button key={x} onClick={() => setH(x)} className={cx("text-left rounded-lg px-3 py-2 border cursor-pointer min-w-36", h === x ? "border-acento bg-sup3" : "border-borde")}>
            <div className="etiqueta">{x} año{x > 1 ? "s" : ""}</div>
            <div className={cx("num text-xl font-semibold", isFetching && "opacity-60")}>{millones(r?.horizontes[x])}</div>
          </button>
        ))}
        <div className="text-sm">
          <div className="text-tx3 text-xs">Inversión inicial · operación año 1</div>
          <div className="num">{millones(r?.inversion)} · {millones(r?.operacion_anual)}</div>
          <div className="text-tx3 text-xs">{r?.totales.quebradas} quebradas · {r?.totales.sensores} sensores</div>
        </div>
        {isFetching && <span className="text-xs text-tx3 latido">recalculando…</span>}
        {error && <span className="text-xs text-rojo">{(error as Error).message}</span>}
        <div className="ml-auto flex items-center gap-2 flex-wrap">
          <input value={nombre} onChange={(e) => setNombre(e.target.value)} placeholder="Nombre del escenario"
            className="bg-sup2 border border-borde rounded-md h-11 px-2 text-sm w-48" />
          <Boton onClick={guardar} disabled={soloLectura} title={soloLectura ? "Tesista: solo lectura" : undefined}>
            <Save size={16} /> Guardar
          </Boton>
          <select onChange={(e) => { const s = escenarios?.find((x) => x.nombre === e.target.value); if (s) setCfg(structuredClone(s.config)); }}
            defaultValue="" className="bg-sup2 border border-borde rounded-md h-11 px-2 text-sm max-w-44">
            <option value="" disabled>Cargar escenario…</option>
            {(escenarios ?? []).map((s) => <option key={s.nombre} value={s.nombre}>{s.nombre}</option>)}
          </select>
          <Boton variante="fantasma" onClick={() => setCfg(structuredClone(cat.config))} title="Volver a los valores cotizados"><RotateCcw size={16} /> Restablecer</Boton>
          <Boton variante="fantasma" onClick={exportar}><Download size={16} /> CSV</Boton>
        </div>
        {aviso && <div className="w-full text-xs text-acento">{aviso}</div>}
      </div>

      {/* partes por tipo de nodo */}
      <div className="col-span-12 xl:col-span-7">
        <Tarjeta titulo="Partes por tipo de equipo"
          accion={
            <div className="flex gap-1">
              {Object.entries(cat.equipos).map(([k, n]) => (
                <button key={k} onClick={() => setEq(k)} className={cx("px-2 h-9 rounded text-xs cursor-pointer", eq === k ? "bg-sup3 font-semibold" : "text-tx2 hover:bg-sup2")}>{n}</button>
              ))}
            </div>
          }
          pie={`Costo de un ${cat.equipos[eq]?.toLowerCase()}: ${clp(costoEq)}. Las vidas útiles definen los recambios; 99 = no se repone.`}>
          <div className="overflow-auto max-h-[420px]">
            <table className="w-full text-xs">
              <thead className="text-tx3 sticky top-0 bg-sup"><tr>
                <th className="text-left font-normal py-1">Función</th><th className="text-left font-normal">Componente</th>
                <th className="text-right font-normal">CLP c/u</th><th className="text-right font-normal">Cant.</th>
                <th className="text-right font-normal">Vida (años)</th><th className="text-left font-normal">Fuente</th><th /></tr></thead>
              <tbody>
                {partes.map((p, i) => (
                  <tr key={i} className={cx("border-t border-borde", p.agregada && "bg-sup2")}>
                    <td className="py-1 pr-1"><input value={p.funcion} onChange={(e) => parte(i, "funcion", e.target.value)} className="w-28 bg-transparent border-b border-borde" /></td>
                    <td className="pr-1"><input value={p.componente} onChange={(e) => parte(i, "componente", e.target.value)} className="w-full min-w-48 bg-transparent border-b border-borde" /></td>
                    <td className="pr-1 text-right"><input type="number" min={0} step={500} value={p.clp} onChange={(e) => parte(i, "clp", e.target.value)} className="w-24 bg-sup2 border border-borde rounded px-1 h-8 text-right num" /></td>
                    <td className="pr-1 text-right"><input type="number" min={0} step={1} value={p.cantidad} onChange={(e) => parte(i, "cantidad", e.target.value)} className="w-14 bg-sup2 border border-borde rounded px-1 h-8 text-right num" /></td>
                    <td className="pr-1 text-right"><input type="number" min={1} max={99} value={p.vida_anios} onChange={(e) => parte(i, "vida_anios", e.target.value)} className="w-14 bg-sup2 border border-borde rounded px-1 h-8 text-right num" /></td>
                    <td className="pr-1 text-tx3 max-w-40 truncate" title={p.fuente}>{p.agregada ? "agregada por el usuario" : p.fuente}</td>
                    <td><button onClick={() => cambiar((c) => { c.bom[eq]!.splice(i, 1); })} className="w-8 h-8 grid place-items-center rounded hover:bg-sup3 cursor-pointer" aria-label="Quitar parte"><Trash2 size={14} /></button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Boton className="mt-2" onClick={() => cambiar((c) => { c.bom[eq]!.push({ funcion: "Nueva", componente: "Describe la parte", clp: 0, vida_anios: 5, cantidad: 1, fuente: "usuario", agregada: true }); })}>
            <Plus size={16} /> Agregar parte
          </Boton>
        </Tarjeta>
      </div>

      {/* operación y fases */}
      <div className="col-span-12 xl:col-span-5 flex flex-col gap-3">
        <Tarjeta titulo="Fases incluidas">
          <div className="flex gap-2 flex-wrap">
            {[1, 2, 3, 4].map((f) => (
              <label key={f} className="flex items-center gap-2 text-sm cursor-pointer min-h-9">
                <input type="checkbox" checked={cfg.fases.includes(f)} className="w-4 h-4 accent-[var(--acento)]"
                  onChange={() => cambiar((c) => { c.fases = c.fases.includes(f) ? c.fases.filter((x) => x !== f) : [...c.fases, f].sort(); })} />
                {f} · {cat.fases[f]?.nombre}
              </label>
            ))}
          </div>
          <div className="flex gap-2 mt-2 flex-wrap">
            <span className="text-xs text-tx3 self-center">Costos de operación como en la fase:</span>
            {[1, 2, 3, 4].map((f) => (
              <button key={f} onClick={() => cambiar((c) => { c.operacion = { ...cat.operacion_por_fase[f]! }; })}
                className="px-2 h-8 rounded border border-borde text-xs hover:bg-sup2 cursor-pointer">{f}</button>
            ))}
          </div>
        </Tarjeta>
        <Tarjeta titulo="Operación y mantención">
          <div className="grid gap-1.5">
            {(Object.keys(NOMBRE_OP) as (keyof Operacion)[]).map((k) => (
              <label key={k} className="flex items-center justify-between gap-2 text-xs">
                <span className="text-tx2">{NOMBRE_OP[k]}</span>
                <input type="number" min={0} step={k.endsWith("pct") || k.startsWith("aluviones") || k.startsWith("visitas") ? 0.1 : 1000}
                  value={cfg.operacion[k]} onChange={(e) => cambiar((c) => { c.operacion[k] = Number(e.target.value); })}
                  className="w-28 bg-sup2 border border-borde rounded px-1 h-8 text-right num" />
              </label>
            ))}
          </div>
        </Tarjeta>
      </div>

      {/* inventario por quebrada */}
      <div className="col-span-12">
        <Tarjeta titulo="Nodos por quebrada (comuna y fase)"
          pie="Las filas «por definir» representan grupos de quebradas aún sin cauce trazado; sus cantidades vienen del plan por fases y se pueden editar. Nodos y gateways son por quebrada.">
          <div className="overflow-auto">
            <table className="w-full text-xs">
              <thead className="text-tx3"><tr>
                <th className="text-left font-normal py-1">Quebrada</th><th className="text-left font-normal">Comuna</th>
                <th className="text-right font-normal">Fase</th><th className="text-right font-normal">N.º quebradas</th>
                <th className="text-right font-normal">Sensores</th><th className="text-right font-normal">Repetidores</th>
                <th className="text-right font-normal">Gateways</th><th className="text-left font-normal">Tipo de gateway</th>
                <th className="text-right font-normal">Instal. sensor</th><th className="text-right font-normal">Total {h} a</th><th /></tr></thead>
              <tbody>
                {cfg.inventario.map((f, i) => {
                  const res = r?.por_quebrada.find((q: FilaDesglose) => q.id === f.id);
                  const n = (k: string, paso = 1, ancho = "w-14") => (
                    <input type="number" min={0} step={paso} value={(f as unknown as Record<string, number>)[k]}
                      onChange={(e) => fila(i, k, e.target.value)} className={cx(ancho, "bg-sup2 border border-borde rounded px-1 h-8 text-right num")} />
                  );
                  return (
                    <tr key={f.id} className={cx("border-t border-borde", !cfg.fases.includes(f.fase) && "opacity-40")}>
                      <td className="py-1 pr-1"><input value={f.quebrada} onChange={(e) => fila(i, "quebrada", e.target.value)} className="w-56 bg-transparent border-b border-borde" /></td>
                      <td className="pr-1"><input value={f.comuna} onChange={(e) => fila(i, "comuna", e.target.value)} className="w-40 bg-transparent border-b border-borde" /></td>
                      <td className="pr-1 text-right">
                        <select value={f.fase} onChange={(e) => fila(i, "fase", e.target.value)} className="bg-sup2 border border-borde rounded h-8">
                          {[1, 2, 3, 4].map((x) => <option key={x} value={x}>{x}</option>)}
                        </select>
                      </td>
                      <td className="pr-1 text-right">{n("quebradas")}</td>
                      <td className="pr-1 text-right">{n("sensores")}</td>
                      <td className="pr-1 text-right">{n("repetidores")}</td>
                      <td className="pr-1 text-right">{n("gateways", 0.25)}</td>
                      <td className="pr-1">
                        <select value={f.tipo_gateway} onChange={(e) => fila(i, "tipo_gateway", e.target.value)} className="bg-sup2 border border-borde rounded h-8">
                          <option value="gateway_terreno">De terreno</option><option value="gateway_piloto">Del piloto</option>
                        </select>
                      </td>
                      <td className="pr-1 text-right">{n("instalacion_sensor", 10000, "w-24")}</td>
                      <td className="pr-1 text-right num text-acento">{res ? millones(res[`total_${h}`]) : "—"}</td>
                      <td><button onClick={() => cambiar((c) => { c.inventario.splice(i, 1); })} className="w-8 h-8 grid place-items-center rounded hover:bg-sup3 cursor-pointer" aria-label="Quitar fila"><Trash2 size={14} /></button></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <Boton className="mt-2" onClick={() => cambiar((c) => {
            c.inventario.push({ id: `nueva-${Date.now()}`, quebrada: "Nueva quebrada", comuna: "La Serena", fase: 2, quebradas: 1, sensores: 2,
              repetidores: 1, gateways: 0, tipo_gateway: "gateway_terreno", instalacion_sensor: 280000, instalacion_repetidor: 180000,
              instalacion_gateway: 200000 });
          })}><Plus size={16} /> Agregar quebrada</Boton>
        </Tarjeta>
      </div>

      {/* desgloses */}
      {r ? (
        <>
          <div className="col-span-12 lg:col-span-6"><Desglose titulo="Por comuna" filas={r.por_comuna} clave="comuna" h={h} /></div>
          <div className="col-span-12 lg:col-span-6"><Desglose titulo="Por fase" filas={r.por_fase} clave="fase" h={h} /></div>
        </>
      ) : <div className="col-span-12"><Vacio titulo="Calculando…" /></div>}
    </div>
  );
}

function Desglose({ titulo, filas, clave, h }: { titulo: string; filas: FilaDesglose[]; clave: "comuna" | "fase"; h: number }) {
  const total = filas.reduce((s, f) => s + (f[`total_${h}`] ?? 0), 0) || 1;
  return (
    <Tarjeta titulo={`${titulo} · ${h} año${h > 1 ? "s" : ""}`}>
      {filas.map((f) => {
        const v = f[`total_${h}`] ?? 0;
        return (
          <div key={String(f[clave])} className="mb-2">
            <div className="flex justify-between text-sm"><span>{clave === "fase" ? `Fase ${f.fase}` : f.comuna}
              <span className="text-tx3 text-xs"> · {f.quebradas} quebradas · {f.sensores} sensores</span></span>
              <span className="num">{millones(v)}</span></div>
            <div className="h-2 rounded bg-sup3 overflow-hidden"><div className="h-full bg-acento" style={{ width: `${(100 * v) / total}%` }} /></div>
          </div>
        );
      })}
    </Tarjeta>
  );
}
