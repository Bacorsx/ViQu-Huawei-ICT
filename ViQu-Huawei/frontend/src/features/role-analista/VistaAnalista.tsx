// Analista de datos: observabilidad y auditoría. Salud de las fuentes externas (sin conectores fingidos), transporte
// de campo (LoRa/RNS) y troncal (Internet / Iridium), calidad (brechas, flags, cuarentena), tabla auditable de Plata
// con su origen en Bronce y trazabilidad Bronce → Plata → Oro de la fila elegida.
import { createColumnHelper, flexRender, getCoreRowModel, getFilteredRowModel, getSortedRowModel, useReactTable, type SortingState } from "@tanstack/react-table";
import { useQuery } from "@tanstack/react-query";
import { ArrowDown, ArrowUp, Database, Download, Radio, Satellite } from "lucide-react";
import { useMemo, useState } from "react";
import { useCalidad, useFuente, useFuentesExternas, useTransporte } from "@/app/datos";
import { Boton, Tarjeta, Vacio, cx, edadTexto, formato, horaTexto } from "@/components/base";
import { Pestanas, usePestana } from "@/components/Plegable";
import type { FilaAuditoria, FuenteExternaAPI } from "@/types/dominio";
import { SimulacionVivo } from "@/features/monitoreo/SimulacionVivo";

const EST_FUENTE: Record<FuenteExternaAPI["estado"], { texto: string; color: string }> = {
  en_vivo: { texto: "En vivo", color: "var(--verde)" },
  referencia: { texto: "Referencia", color: "var(--acento-2)" },
  caida: { texto: "Caída", color: "var(--rojo)" },
  sin_configurar: { texto: "Sin configurar", color: "var(--gris)" },
};

type PestanaAnalista = "fuentes" | "vivo" | "red" | "auditoria" | "accesos";

export function VistaAnalista() {
  const [fila, setFila] = useState<FilaAuditoria | null>(null);
  const [p, setP] = usePestana<PestanaAnalista>("analista", "fuentes");
  return (
    <div className="h-full overflow-auto p-3 grid grid-cols-12 gap-3 content-start auto-rows-max">
      <div className="col-span-12">
        <Pestanas<PestanaAnalista> valor={p} onCambio={setP} opciones={[
          { id: "fuentes", nombre: "Fuentes" }, { id: "vivo", nombre: "Simulación en vivo" }, { id: "red", nombre: "Transporte y calidad" },
          { id: "auditoria", nombre: "Auditoría Bronce → Plata → Oro" }, { id: "accesos", nombre: "Accesos" }]} />
      </div>
      {p === "fuentes" && (<><div className="col-span-12"><Fuentes /></div><div className="col-span-12"><Catalogo /></div></>)}
      {p === "red" && (<><div className="col-span-12 xl:col-span-7"><TransporteRed /></div><div className="col-span-12 xl:col-span-5"><CalidadDatos /></div></>)}
      {p === "auditoria" && (<><div className="col-span-12 xl:col-span-8"><TablaAuditoria alElegir={setFila} elegida={fila} /></div>
        <div className="col-span-12 xl:col-span-4"><PanelTrazabilidad fila={fila} /></div></>)}
      {p === "vivo" && <div className="col-span-12"><SimulacionVivo /></div>}
      {p === "accesos" && <div className="col-span-12"><Accesos /></div>}
    </div>
  );
}

const INTEGRACION = {
  en_vivo: { texto: "En vivo", color: "var(--verde)" },
  descarga: { texto: "Descarga", color: "var(--acento-2)" },
  catalogo: { texto: "Catálogo", color: "var(--gris)" },
} as const;

function Catalogo() {
  const fuente = useFuente();
  const [ambito, setAmbito] = useState<"todas" | "chile" | "internacional">("todas");
  const { data } = useQuery({ queryKey: ["catalogo"], queryFn: () => fuente.catalogo(), staleTime: 300_000 });
  const filas = (data?.fuentes ?? []).filter((f) => ambito === "todas" || f.ambito === ambito);
  return (
    <Tarjeta titulo={`Catálogo de fuentes · Chile e internacional${data?.consultado ? ` (consultado ${data.consultado})` : ""}`}
      accion={
        <div className="flex gap-1">
          {(["todas", "chile", "internacional"] as const).map((a) => (
            <button key={a} onClick={() => setAmbito(a)}
              className={cx("px-2 h-8 rounded text-xs cursor-pointer capitalize", ambito === a ? "bg-sup3 font-semibold" : "text-tx2 hover:bg-sup2")}>{a}</button>
          ))}
        </div>
      }
      pie="Detalle y referencias en docs/FUENTES_DATOS.md. «Catálogo» = requiere convenio o cuenta, o no responde desde este equipo.">
      <div className="overflow-auto max-h-96">
        <table className="w-full text-xs">
          <thead className="text-tx3 sticky top-0 bg-sup"><tr>
            <th className="text-left font-normal py-1">Fuente</th><th className="text-left font-normal">Qué entrega</th>
            <th className="text-left font-normal">Uso en ViQu</th><th className="text-left font-normal">Acceso</th>
            <th className="text-left font-normal">Integración</th></tr></thead>
          <tbody>
            {filas.map((f) => {
              const i = INTEGRACION[f.integracion];
              return (
                <tr key={f.id} className="border-t border-borde align-top">
                  <td className="py-1.5 pr-2"><a href={f.url || undefined} target="_blank" rel="noreferrer" className="font-semibold hover:text-acento">{f.nombre}</a>
                    <div className="text-tx3">{f.institucion} · {f.pais}</div></td>
                  <td className="pr-2 text-tx2">{f.variables}<div className="text-tx3">{f.cobertura}</div></td>
                  <td className="pr-2 text-tx2">{f.uso_viqu}{f.nota && <div className="text-tx3">{f.nota}</div>}</td>
                  <td className="pr-2">{f.acceso}<div className="text-tx3">{f.licencia}</div></td>
                  <td><span style={{ color: i.color }} className="font-semibold">{i.texto}</span>
                    {f.detalle_vivo && <div className="text-tx3 max-w-56">{f.detalle_vivo}</div>}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </Tarjeta>
  );
}

function Accesos() {
  const fuente = useFuente();
  const { data, error } = useQuery({ queryKey: ["accesos"], queryFn: () => fuente.accesos(), refetchInterval: 30_000 });
  return (
    <Tarjeta titulo="Registro de accesos (firmado con HMAC)"
      pie={data ? (data.integro ? "Cadena verificada: ninguna línea fue editada ni borrada." : "¡El registro fue alterado!") : undefined}>
      {error ? <Vacio titulo="No disponible" texto={(error as Error).message} /> : !data ? <Vacio titulo="Cargando…" /> :
        data.filas.length === 0 ? <div className="text-sm text-tx3">Sin accesos registrados (solo se registran los remotos, las escrituras y la API pública).</div> : (
          <div className="overflow-auto max-h-72">
            <table className="w-full text-xs num">
              <thead className="text-tx3 sticky top-0 bg-sup"><tr>
                <th className="text-left font-normal py-1">Hora</th><th className="text-left font-normal">Origen</th>
                <th className="text-left font-normal">Quién</th><th className="text-left font-normal">Solicitud</th>
                <th className="text-right font-normal">Resultado</th></tr></thead>
              <tbody>
                {data.filas.map((f, i) => (
                  <tr key={i} className="border-t border-borde">
                    <td className="py-1">{horaTexto(f.ts, true)}</td>
                    <td>{f.local ? "este equipo" : f.ip}</td>
                    <td className="font-sans">{f.quien}</td>
                    <td>{f.metodo} {f.ruta}</td>
                    <td className="text-right" style={{ color: f.estado >= 400 ? "var(--rojo)" : "var(--verde)" }}>{f.estado}{f.motivo ? ` · ${f.motivo}` : ""}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
    </Tarjeta>
  );
}

function Fuentes() {
  const { data } = useFuentesExternas();
  return (
    <Tarjeta titulo="Fuentes y conectores externos" pie="ViQu nunca finge un conector: si una fuente no tiene enlace en vivo, se declara como referencia.">
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-2">
        {(data ?? []).map((f) => {
          const s = EST_FUENTE[f.estado];
          return (
            <div key={f.id} className="bg-sup2 border border-borde rounded-lg p-3 min-w-0" title={f.detalle}>
              <div className="flex items-center gap-2">
                <span className={cx("w-2 h-2 rounded-full", f.estado === "en_vivo" && "latido")} style={{ background: s.color }} />
                <b className="truncate">{f.nombre}</b>
              </div>
              <div className="text-xs mt-1" style={{ color: s.color }}>{s.texto} · {f.tipo}</div>
              <div className="text-[11px] text-tx3 mt-1 line-clamp-3">{f.detalle}</div>
              {f.ultimo_dato && <div className="text-[11px] text-tx3 mt-1 num">último: {horaTexto(f.ultimo_dato, true)} ({edadTexto(f.edad_s)})</div>}
            </div>
          );
        })}
      </div>
    </Tarjeta>
  );
}

function TransporteRed() {
  const { data: t } = useTransporte();
  if (!t) return <Tarjeta titulo="Transporte"><Vacio titulo="Cargando…" /></Tarjeta>;
  const total = (t.tramas_24h.internet ?? 0) + (t.tramas_24h.iridium ?? 0);
  return (
    <Tarjeta titulo="Transporte · campo LoRa/RNS y troncal">
      <div className="flex items-center gap-4 mb-3 text-sm flex-wrap">
        <span className="inline-flex items-center gap-1.5"><Radio size={16} className="text-acento" /> Campo: LoRa · Reticulum (RNS)</span>
        <span className="inline-flex items-center gap-1.5">
          <Satellite size={16} style={{ color: t.troncal === "iridium" ? "var(--amarillo)" : "var(--texto-3)" }} />
          Troncal activa: <b>{t.troncal === "internet" ? "Internet (4G)" : t.troncal === "iridium" ? "Iridium SBD" : "sin enlace"}</b>
        </span>
        <span className="text-tx3">Cola en el gateway: <b className="num text-tx">{t.pendientes_cola ?? "—"}</b></span>
      </div>
      <div className="flex h-3 rounded overflow-hidden mb-1 bg-sup3" aria-label="Proporción por troncal en 24 h">
        <div style={{ width: `${total ? (100 * (t.tramas_24h.internet ?? 0)) / total : 0}%`, background: "var(--verde)" }} />
        <div style={{ width: `${total ? (100 * (t.tramas_24h.iridium ?? 0)) / total : 0}%`, background: "var(--amarillo)" }} />
      </div>
      <div className="text-xs text-tx3 mb-3 num">24 h: {t.tramas_24h.internet ?? 0} tramas por Internet · {t.tramas_24h.iridium ?? 0} mensajes Iridium (alertas y resúmenes ≤ 340 B)</div>
      <table className="w-full text-sm">
        <thead className="text-xs text-tx3"><tr>
          <th className="text-left font-normal py-1">Equipo</th><th className="text-right font-normal">PDR</th>
          <th className="text-right font-normal">RSSI</th><th className="text-right font-normal">SNR</th>
          <th className="text-right font-normal">Latencia p50/p95</th><th className="text-right font-normal">Batería</th>
          <th className="text-right font-normal">Último</th></tr></thead>
        <tbody className="num">
          {t.nodos.map((n) => (
            <tr key={n.node_id} className="border-t border-borde">
              <td className="py-1.5 font-sans">{n.nombre.split(" (")[0]}</td>
              <td className="text-right" style={{ color: (n.pdr_pct ?? 0) < 90 ? "var(--amarillo)" : undefined }}>{n.pdr_pct != null ? `${formato(n.pdr_pct, 1)} %` : "—"}</td>
              <td className="text-right">{n.rssi_medio_dbm ?? "—"}</td>
              <td className="text-right">{n.snr_medio_db ?? "—"}</td>
              <td className="text-right">{n.latencia_p50_s ?? "—"} / {n.latencia_p95_s ?? "—"} s</td>
              <td className="text-right">{n.bateria_ultima_mv != null ? `${formato(n.bateria_ultima_mv / 1000, 2)} V` : "—"}</td>
              <td className="text-right text-tx3">{horaTexto(n.ts_ultima, true)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {t.satelite.length > 0 && (
        <div className="mt-3 text-xs text-tx3">Últimos mensajes satelitales: {t.satelite.slice(0, 5).map((m) => `${m.tipo} ${horaTexto(m.ts)} (${m.bytes ?? "?"} B)`).join(" · ")}</div>
      )}
    </Tarjeta>
  );
}

function CalidadDatos() {
  const { data: c } = useCalidad();
  if (!c) return <Tarjeta titulo="Calidad"><Vacio titulo="Cargando…" /></Tarjeta>;
  return (
    <Tarjeta titulo="Calidad del dato · últimas 24 h (Plata)">
      <div className="grid grid-cols-3 gap-2 mb-3">
        <Cifra t="Brechas" v={c.brechas.length} malo={c.brechas.length > 0} />
        <Cifra t="Atípicas" v={c.atipicos_24h} malo={c.atipicos_24h > 0} />
        <Cifra t="Inválidas" v={c.lecturas_invalidas_24h} malo={c.lecturas_invalidas_24h > 0} />
      </div>
      <div className="etiqueta mb-1">Flags de las tramas</div>
      <div className="flex flex-wrap gap-1 mb-3">
        {Object.entries(c.flags).length === 0 && <span className="text-xs text-tx3">Ninguno.</span>}
        {Object.entries(c.flags).sort((a, b) => b[1] - a[1]).map(([k, v]) => (
          <span key={k} className="text-xs px-2 py-0.5 rounded bg-sup3 num">{k} · {v}</span>
        ))}
      </div>
      <div className="etiqueta mb-1">Cuarentena del gateway (rechazadas)</div>
      <div className="flex flex-wrap gap-1 mb-3">
        {Object.entries(c.cuarentena).length === 0 && <span className="text-xs text-tx3">Vacía.</span>}
        {Object.entries(c.cuarentena).map(([k, v]) => <span key={k} className="text-xs px-2 py-0.5 rounded bg-sup3">{k} · {v}</span>)}
      </div>
      {c.brechas.length > 0 && (
        <>
          <div className="etiqueta mb-1">Brechas</div>
          <ul className="text-xs num space-y-0.5 max-h-28 overflow-auto">
            {c.brechas.slice(-12).reverse().map((b) => (
              <li key={`${b.node_id}${b.desde}`}>N{String(b.node_id).padStart(2, "0")} · {horaTexto(b.desde, true)} → {horaTexto(b.hasta)} ({formato(b.minutos, 0)} min)</li>
            ))}
          </ul>
        </>
      )}
    </Tarjeta>
  );
}

function Cifra({ t, v, malo }: { t: string; v: number; malo: boolean }) {
  return (
    <div className="bg-sup2 border border-borde rounded-lg p-2 text-center">
      <div className="num text-2xl font-semibold" style={{ color: malo ? "var(--amarillo)" : "var(--verde)" }}>{v}</div>
      <div className="text-xs text-tx3">{t}</div>
    </div>
  );
}

const col = createColumnHelper<FilaAuditoria>();
const COLUMNAS = [
  col.accessor("ts", { header: "Medido", cell: (c) => horaTexto(c.getValue(), true) }),
  col.accessor("node_id", { header: "Nodo", cell: (c) => `N${String(c.getValue()).padStart(2, "0")}` }),
  col.accessor("seq", { header: "seq" }),
  col.accessor("nivel_crudo_cm", { header: "Crudo (cm)", cell: (c) => c.getValue()?.toFixed(1) ?? "—" }),
  col.accessor("nivel_kf", { header: "Kalman (cm)", cell: (c) => c.getValue()?.toFixed(1) ?? "—" }),
  col.accessor("lluvia_mm", { header: "Lluvia", cell: (c) => c.getValue()?.toFixed(1) ?? "—" }),
  col.accessor("lectura_valida", { header: "Válida", cell: (c) => (c.getValue() === false ? "✕" : "✓") }),
  col.accessor("atipico", { header: "Atípica", cell: (c) => (c.getValue() ? "sí" : "") }),
  col.accessor("flags_txt", { header: "Flags", cell: (c) => c.getValue() || "" }),
  col.accessor("rssi_dbm", { header: "RSSI" }),
  col.accessor("saltos", { header: "Saltos" }),
  col.accessor("latencia_s", { header: "Lat. (s)", cell: (c) => c.getValue()?.toFixed(2) ?? "—" }),
  col.accessor("gateway", { header: "Gateway" }),
];

function TablaAuditoria({ alElegir, elegida }: { alElegir: (f: FilaAuditoria) => void; elegida: FilaAuditoria | null }) {
  const fuente = useFuente();
  const [horas, setHoras] = useState(6);
  const [nodo, setNodo] = useState<number | null>(null);
  const [filtro, setFiltro] = useState("");
  const [orden, setOrden] = useState<SortingState>([{ id: "ts", desc: true }]);
  const { data, error, isLoading } = useQuery({
    queryKey: ["vivo", "auditoria", nodo, horas], queryFn: () => fuente.auditoria(nodo, horas),
  });
  // chips con conteo: todas / atípicas / inválidas (filtran las filas ya cargadas)
  const [tipo, setTipo] = useState<"todas" | "atipicas" | "invalidas">("todas");
  const cuentas = useMemo(() => {
    const d = data ?? [];
    return { todas: d.length, atipicas: d.filter((f) => f.atipico).length, invalidas: d.filter((f) => f.lectura_valida === false).length };
  }, [data]);
  const filas = useMemo(() => {
    const d = data ?? [];
    if (tipo === "atipicas") return d.filter((f) => f.atipico);
    if (tipo === "invalidas") return d.filter((f) => f.lectura_valida === false);
    return d;
  }, [data, tipo]);
  const tabla = useReactTable({
    data: filas, columns: COLUMNAS, state: { sorting: orden, globalFilter: filtro }, onSortingChange: setOrden,
    onGlobalFilterChange: setFiltro, getCoreRowModel: getCoreRowModel(), getSortedRowModel: getSortedRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
  });
  const exportar = () => {
    const vis = tabla.getFilteredRowModel().rows.map((r) => r.original);
    const cab = COLUMNAS.map((c) => (c as { accessorKey?: string }).accessorKey ?? "");
    const csv = [cab.join(";"), ...vis.map((f) => cab.map((k) => String((f as unknown as Record<string, unknown>)[k] ?? "")).join(";"))].join("\n");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob(["﻿" + csv], { type: "text/csv;charset=utf-8" }));
    a.download = `viqu_auditoria_${new Date().toISOString().slice(0, 16)}.csv`;
    a.click();
  };
  return (
    <Tarjeta titulo="Tabla auditable · Plata con su origen en Bronce"
      accion={<Boton variante="fantasma" onClick={exportar} className="min-h-8"><Download size={14} /> CSV</Boton>}>
      <div className="flex gap-2 mb-2 flex-wrap">
        <select value={horas} onChange={(e) => setHoras(Number(e.target.value))} className="bg-sup2 border border-borde rounded-md h-9 px-2 text-sm">
          {[1, 6, 24, 72].map((h) => <option key={h} value={h}>Últimas {h} h</option>)}
        </select>
        <select value={nodo ?? ""} onChange={(e) => setNodo(e.target.value ? Number(e.target.value) : null)} className="bg-sup2 border border-borde rounded-md h-9 px-2 text-sm">
          <option value="">Todos los nodos</option><option value="1">N01</option><option value="3">N03</option><option value="2">N02 (repetidor)</option>
        </select>
        <input value={filtro} onChange={(e) => setFiltro(e.target.value)} placeholder="Filtrar (flags, seq, gateway…)"
          className="bg-sup2 border border-borde rounded-md h-9 px-2 text-sm flex-1 min-w-40" />
        <span className="text-xs text-tx3 self-center num">{tabla.getFilteredRowModel().rows.length} filas</span>
      </div>
      <div className="flex gap-2 mb-2 flex-wrap" role="group" aria-label="Tipo de lectura">
        {([["todas", "Todas"], ["atipicas", "Atípicas"], ["invalidas", "Inválidas"]] as const).map(([k, t]) => (
          <button key={k} onClick={() => setTipo(k)} aria-pressed={tipo === k}
            className={cx("h-8 px-3 rounded-full text-xs border cursor-pointer transition",
              tipo === k ? "border-acento bg-sup3 text-tx font-semibold" : "border-borde text-tx2 hover:bg-sup2")}>
            {t} · <span className="num">{cuentas[k]}</span>
          </button>
        ))}
      </div>
      {error ? <Vacio titulo="No disponible" texto={(error as Error).message} /> : isLoading ? <Vacio titulo="Cargando…" /> : (
        <div className="overflow-auto max-h-[380px] border border-borde rounded-md">
          <table className="w-full text-xs num">
            <thead className="sticky top-0 bg-sup3 z-10">
              {tabla.getHeaderGroups().map((g) => (
                <tr key={g.id}>{g.headers.map((h) => (
                  <th key={h.id} onClick={h.column.getToggleSortingHandler()} className="text-left font-semibold px-2 py-1.5 cursor-pointer select-none whitespace-nowrap font-sans">
                    {flexRender(h.column.columnDef.header, h.getContext())}
                    {h.column.getIsSorted() === "asc" ? <ArrowUp size={11} className="inline ml-1" /> : h.column.getIsSorted() === "desc" ? <ArrowDown size={11} className="inline ml-1" /> : null}
                  </th>))}</tr>
              ))}
            </thead>
            <tbody>
              {tabla.getRowModel().rows.slice(0, 500).map((r) => (
                <tr key={r.id} onClick={() => alElegir(r.original)}
                  className={cx("border-t border-borde cursor-pointer hover:bg-sup2", elegida?.seq === r.original.seq && elegida?.node_id === r.original.node_id && "bg-sup3",
                    r.original.lectura_valida === false && "text-amarillo")}>
                  {r.getVisibleCells().map((c) => <td key={c.id} className="px-2 py-1 whitespace-nowrap">{flexRender(c.column.columnDef.cell, c.getContext())}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Tarjeta>
  );
}

function PanelTrazabilidad({ fila }: { fila: FilaAuditoria | null }) {
  const fuente = useFuente();
  const { data, error, isLoading } = useQuery({
    queryKey: ["traza", fila?.node_id, fila?.seq], enabled: !!fila,
    queryFn: () => fuente.trazabilidad(fila!.node_id, fila!.seq),
  });
  const COLOR = { bronce: "#b0763c", plata: "#9aa7b8", oro: "#e3b341" } as const;
  return (
    <Tarjeta titulo="Trazabilidad Medallón">
      {!fila ? <Vacio titulo="Elige una fila de la tabla" texto="Verás la misma lectura en Bronce (cruda, con su trama), Plata (validada) y Oro (métrica y alerta)." /> :
        error ? <Vacio titulo="No disponible" texto={(error as Error).message} /> : isLoading || !data ? <Vacio titulo="Cargando…" /> : (
          <div className="space-y-3">
            <div className="text-xs text-tx3">N{String(data.node_id).padStart(2, "0")} · seq {data.seq} · llegó por LoRa/RNS
              {data.transporte.saltos != null && ` (${data.transporte.saltos} salto/s${data.transporte.via ? ` vía N${String(data.transporte.via).padStart(2, "0")}` : ""})`} → {data.transporte.troncal}</div>
            {data.capas.map((c) => (
              <div key={c.capa + c.tabla} className="rounded-lg border p-2" style={{ borderColor: COLOR[c.capa] }}>
                <div className="flex items-center gap-2 text-sm font-semibold" style={{ color: COLOR[c.capa] }}>
                  <Database size={14} /> {c.capa.toUpperCase()} <span className="text-tx3 font-normal text-xs">{c.tabla}</span>
                </div>
                <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 text-xs mt-1 num">
                  {Object.entries(c.valores).filter(([, v]) => v !== null && v !== "").map(([k, v]) => (
                    <div key={k} className="contents"><dt className="text-tx3 font-sans">{k}</dt><dd className="truncate" title={String(v)}>{String(v)}</dd></div>
                  ))}
                </dl>
              </div>
            ))}
          </div>
        )}
    </Tarjeta>
  );
}
