// Trama de 24 B (Tesista): el manual (docs/TRAMA.md), el decodificador byte a byte de una trama recibida o pegada en
// hexadecimal, y las conexiones físicas de los equipos (docs/HARDWARE.md) con sus piezas.
import { CheckCircle2, HelpCircle, XCircle } from "lucide-react";
import { useState } from "react";
import { Boton, Tarjeta, Vacio, horaTexto } from "@/components/base";
import { Markdown } from "@/components/Markdown";
import { Plegable } from "@/components/Plegable";
import { DibujoGateway, DibujoRepetidor, DibujoSensor } from "./DibujosEquipo";
import { nn, useMonitoreo, type Desglose, type Piezas, type TramaReciente } from "./tipos";

const EJEMPLO = "00010000002a6aad27c00fac00e0000e013b00480a1a7a4d";

/** Los 24 bytes de la trama en una tira, un color por campo. */
export function TiraBytes({ d }: { d: Desglose }) {
  return (
    <div className="flex flex-wrap gap-1.5" aria-label="Bytes de la trama por campo">
      {d.campos.map((c) => (
        <div key={c.campo} className="rounded-md px-2 py-1 border-2" style={{ borderColor: `var(--${c.color})` }}>
          <div className="text-[11px] font-semibold" style={{ color: `var(--${c.color})` }}>{c.campo} · {c.offset}–{c.offset + c.largo - 1}</div>
          <div className="num text-sm tracking-wider">{c.hex}</div>
        </div>
      ))}
    </div>
  );
}

export function ManualTrama() {
  const { data, error } = useMonitoreo<{ archivo: string; markdown: string }>("documento/trama");
  const { data: ej } = useMonitoreo<Desglose>(`decodificar?hex=${EJEMPLO}`);
  if (error && !data) return <Vacio titulo="No disponible" texto={(error as Error).message} />;
  return (
    <div className="grid gap-3">
      {ej && <Tarjeta titulo="Mapa de la trama (vector de ejemplo del manual, §6)"><TiraBytes d={ej} /></Tarjeta>}
      <section className="panel p-5">{data ? <Markdown texto={data.markdown} /> : <Vacio titulo="Cargando el manual…" />}
        {data && <p className="text-xs text-tx3 mt-4">Fuente: {data.archivo}</p>}</section>
    </div>
  );
}

export function DecodificarTrama() {
  const { data: rec } = useMonitoreo<TramaReciente[]>("tramas", 10_000);
  const [hex, setHex] = useState<string | null>(null);
  const [texto, setTexto] = useState("");
  const actual = hex ?? rec?.[0]?.hex ?? EJEMPLO;
  const limpio = actual.replace(/\s/g, "");
  const { data: d, error, isFetching } = useMonitoreo<Desglose>(`decodificar?hex=${encodeURIComponent(limpio)}`, 0, /^[0-9a-fA-F]*$/.test(limpio));
  return (
    <div className="grid xl:grid-cols-[minmax(0,1fr)_minmax(0,2fr)] gap-3 items-start">
      <Tarjeta titulo="Elegir una trama">
        <div className="flex gap-2 mb-3">
          <input value={texto} onChange={(e) => setTexto(e.target.value)} placeholder="Pegar trama en hex (48 caracteres)"
            aria-label="Trama en hexadecimal" className="flex-1 min-w-0 min-h-11 rounded-lg bg-sup2 border border-borde px-2 text-sm num" />
          <Boton variante="primario" onClick={() => setHex(texto.trim() || null)} disabled={!texto.trim()}>Decodificar</Boton>
        </div>
        <div className="etiqueta mb-1">Recibidas (más recientes primero)</div>
        <div className="overflow-auto max-h-[28rem] grid gap-0.5">
          {(rec ?? []).map((t) => (
            <button key={`${t.node_id}-${t.seq}`} onClick={() => setHex(t.hex)}
              className={`text-left px-2 py-1.5 rounded text-xs cursor-pointer ${t.hex === actual ? "bg-sup3 font-semibold" : "hover:bg-sup2"}`}>
              <span className="num">{nn(t.node_id)} · seq {t.seq}</span> <span className="text-tx3">· {horaTexto(t.rx, true)} · {t.flags || "sin flags"}</span>
            </button>
          ))}
          {rec && rec.length === 0 && <div className="text-xs text-tx3">Bronce está vacío: se usa el vector de ejemplo.</div>}
        </div>
      </Tarjeta>
      <div className="grid gap-3">
        {error ? <Vacio titulo="No es una trama válida" texto={(error as Error).message} /> : !d ? <Vacio titulo={isFetching ? "Decodificando…" : "Elige una trama"} /> : (
          <>
            <Tarjeta titulo={`Trama de ${nn(d.node_id)}${d.nombre ? ` · ${d.nombre}` : ""}`}>
              <code className="block text-xs bg-sup2 rounded p-2 break-all mb-3 num">{d.hex.match(/.{2}/g)?.join(" ")}</code>
              <TiraBytes d={d} />
            </Tarjeta>
            <Tarjeta titulo="Campo por campo">
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead className="text-tx3"><tr>{["Campo", "Bytes", "Hex", "Crudo", "Valor", "Descripción"].map((h) => <th key={h} className="text-left font-normal py-1 pr-3">{h}</th>)}</tr></thead>
                  <tbody>{d.campos.map((c) => (
                    <tr key={c.campo} className="border-t border-borde align-top">
                      <td className="py-1.5 pr-3 font-semibold" style={{ color: `var(--${c.color})` }}>{c.campo}</td>
                      <td className="pr-3 num">{c.offset}–{c.offset + c.largo - 1}</td><td className="pr-3 num">{c.hex}</td>
                      <td className="pr-3 num">{c.crudo}</td><td className="pr-3 num">{c.valor} {c.unidad}</td><td className="text-tx2">{c.descripcion}</td>
                    </tr>))}</tbody>
                </table>
              </div>
            </Tarjeta>
            <div className="grid md:grid-cols-2 gap-3">
              <Tarjeta titulo="Flags activas">
                {d.flags.length === 0 ? <div className="text-sm text-tx3">Ninguna.</div> :
                  <ul className="text-sm grid gap-1">{d.flags.map((f) => <li key={f.bit}><span className="num text-tx3">bit {f.bit} ({f.mascara})</span> · {f.nombre}</li>)}</ul>}
                {d.reservados && <p className="text-sm text-rojo mt-2">Bits reservados en uso: firmware de otra versión.</p>}
              </Tarjeta>
              <Tarjeta titulo="Autenticidad (MAC)">
                {d.mac_ok == null ? <p className="text-sm flex gap-2"><HelpCircle size={18} className="text-gris shrink-0" />Nodo no registrado en el gateway: no se puede verificar el MAC.</p>
                  : d.mac_ok ? <p className="text-sm flex gap-2"><CheckCircle2 size={18} className="text-verde shrink-0" />MAC válido: la armó el nodo con su clave y nadie la alteró.</p>
                    : <p className="text-sm flex gap-2"><XCircle size={18} className="text-rojo shrink-0" />MAC inválido: falsificada, alterada o de otra clave (iría a cuarentena).</p>}
                <p className="text-xs text-tx3 mt-2">HMAC-SHA256 truncado a 4 B con la clave del nodo (derivada de la maestra). En el aire viaja cifrada dentro de un paquete Reticulum de {d.aire.reticulum_b} B ({d.aire.via_repetidor_b} B por un repetidor).</p>
              </Tarjeta>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

export function ConexionesEquipos() {
  const { data, error } = useMonitoreo<{ archivo: string; markdown: string; piezas: Piezas }>("documento/hardware");
  if (error && !data) return <Vacio titulo="No disponible" texto={(error as Error).message} />;
  if (!data) return <Vacio titulo="Cargando…" />;
  const nombres = { sensor: "Nodo sensor", repetidor: "Repetidor", gateway: "Gateway (piloto)" } as const;
  return (
    <div className="grid gap-3">
      <div className="grid xl:grid-cols-3 gap-3">
        <Tarjeta titulo="Nodo sensor: buses de cada pieza"><DibujoSensor n={{ nombre: "nodo sensor", config: { altura_sensor_cm: 250 } as never, real: { nivel_cm: 60, lluvia_mm_h: 0, humedad_pct: 0, vib_um_s: 0, temp_c: null } }} /></Tarjeta>
        <Tarjeta titulo="Repetidor"><DibujoRepetidor n={{}} /></Tarjeta>
        <Tarjeta titulo="Gateway"><DibujoGateway v={{ gateway: null, enlace: null }} /></Tarjeta>
      </div>
      {(Object.keys(nombres) as (keyof typeof nombres)[]).map((k) => {
        const p = data.piezas[k];
        return (
          <Plegable key={k} titulo={`Piezas · ${nombres[k]}`} clave={`mon-con-${k}`} resumen={`${p.length} piezas · ${p.reduce((s, x) => s + x.precio_clp, 0).toLocaleString("es-CL")} CLP`}>
            <table className="w-full text-xs">
              <thead className="text-tx3"><tr><th className="text-left font-normal py-1">Función</th><th className="text-left font-normal">Componente</th>
                <th className="text-right font-normal">CLP</th><th className="text-right font-normal">Vida útil</th><th className="text-left font-normal pl-3">Fuente del precio</th></tr></thead>
              <tbody>{p.map((x) => (
                <tr key={x.funcion + x.componente} className="border-t border-borde"><td className="py-1 pr-2">{x.funcion}</td><td className="pr-2 text-tx2">{x.componente}</td>
                  <td className="text-right num">{x.precio_clp.toLocaleString("es-CL")}</td><td className="text-right num">{x.vida_anios} años</td><td className="pl-3 text-tx3">{x.fuente}</td></tr>))}</tbody>
            </table>
          </Plegable>
        );
      })}
      <section className="panel p-5"><Markdown texto={data.markdown} /><p className="text-xs text-tx3 mt-4">Fuente: {data.archivo}</p></section>
    </div>
  );
}
