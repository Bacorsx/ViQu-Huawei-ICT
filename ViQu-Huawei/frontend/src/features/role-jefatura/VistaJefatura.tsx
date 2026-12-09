// Jefatura institucional: «¿hay que actuar?» en una sola pantalla, sin desplazarse.
// Estado por quebrada, tasa máxima de ascenso, ETA al punto de impacto más cercano, previsión 15–120 min, origen del
// servidor y estado del protocolo. Todo lo calculó el servidor.
import { Clock, MapPin, ShieldCheck, ShieldAlert, TrendingUp } from "lucide-react";
import { useContexto, useEstado, useProtocolo, useQuebradas } from "@/app/datos";
import { PildoraSeveridad, SEV, Tarjeta, Vacio, cx, edadTexto, formato } from "@/components/base";
import { Mapa } from "@/map/Mapa";
import { Plegable } from "@/components/Plegable";
import type { LecturaTelemetria, Quebrada } from "@/types/dominio";

export function VistaJefatura() {
  const { data: e } = useEstado();
  const { data: qs } = useQuebradas();
  const { data: prot } = useProtocolo();
  const { data: ctx } = useContexto();
  if (!e || !qs) return <Vacio titulo="Conectando con el servidor…" />;
  const peor = SEV[e.peor];
  const accion = e.quebradas.find((q) => q.severidad === e.peor)?.accion ?? "—";
  const actuar = e.peor === "ROJO" || e.peor === "ROJO_SC" || e.peor === "AMARILLO";

  return (
    <div className="h-full grid grid-cols-12 gap-3 p-3 min-h-0">
      <div className="col-span-12 xl:col-span-7 flex flex-col gap-3 min-h-0">
        {/* respuesta principal */}
        <section className="panel p-5 flex items-center gap-5" style={{ borderColor: actuar ? peor.color : undefined,
          background: actuar ? `color-mix(in srgb, ${peor.color} 9%, var(--superficie))` : undefined }}>
          <peor.icono size={56} style={{ color: peor.color }} aria-hidden />
          <div className="min-w-0">
            <div className="etiqueta">¿Hay que actuar?</div>
            <div className="text-3xl font-bold mt-1" style={{ color: peor.color }}>
              {e.peor === "GRIS" ? "Sin datos recientes" : actuar ? "Sí" : "No"} · {peor.texto}
            </div>
            <div className="text-tx2 mt-1 first-letter:uppercase">{accion}.</div>
            <div className="text-tx3 text-xs mt-2" title="ViQu es apoyo a la decisión: no emite órdenes de evacuación.">
              SENAPRED: <b className="text-tx2">{e.quebradas[0]?.senapred ?? "—"}</b>
            </div>
          </div>
        </section>

        {/* tarjetas por quebrada */}
        <div className="grid gap-3 min-h-0 overflow-auto">
          {qs.map((q) => <TarjetaQuebrada key={q.id} q={q} />)}
        </div>

        {/* protocolo + origen: plegado, el detalle está en COGRID */}
        <Plegable titulo="Protocolo y origen de los datos" clave="jef-proto"
          resumen={prot ? `${prot.pasos[0] ?? ""} · acta ${prot.acta_integra ? "íntegra" : "¡alterada!"}` : ""}>
        <div className="grid grid-cols-2 gap-3">
          <Tarjeta titulo="Protocolo del COGRID">
            {prot ? (
              <>
                <div className="flex items-center gap-2 mb-2">
                  <PildoraSeveridad s={prot.severidad} />
                  <span className="text-xs text-tx3">{prot.acta.length} registros en el acta</span>
                  <span className={cx("ml-auto inline-flex items-center gap-1 text-xs", prot.acta_integra ? "text-verde" : "text-rojo")}>
                    {prot.acta_integra ? <ShieldCheck size={14} /> : <ShieldAlert size={14} />}
                    {prot.acta_integra ? "Acta íntegra (HMAC)" : "¡Acta alterada!"}
                  </span>
                </div>
                <ol className="list-decimal pl-5 space-y-1 text-sm text-tx2">
                  {prot.pasos.slice(0, 3).map((p) => <li key={p}>{p}</li>)}
                </ol>
              </>
            ) : <Vacio titulo="Sin protocolo" />}
          </Tarjeta>
          <Tarjeta titulo="Origen y enlace">
            <dl className="grid grid-cols-2 gap-y-2 text-sm">
              <dt className="text-tx3">Servidor</dt><dd>{ctx?.despliegue === "nube" ? "Nube" : "Local (edge)"}</dd>
              <dt className="text-tx3">Modo</dt><dd className="capitalize">{ctx?.modo ?? "—"}</dd>
              <dt className="text-tx3">Enlace troncal</dt>
              <dd>{e.troncal === "internet" ? "Internet" : e.troncal === "iridium" ? "Iridium (satélite)" : "Sin enlace"}</dd>
              <dt className="text-tx3">Isoterma 0 °C</dt>
              <dd className="num">{e.isoterma_m != null ? `${formato(e.isoterma_m, 0)} m` : "sin dato"}
                <span className="text-tx3 text-xs"> · modelo</span></dd>
              <dt className="text-tx3">Fase</dt><dd className="text-xs text-tx2">{ctx?.fase_texto ?? "—"}</dd>
            </dl>
          </Tarjeta>
        </div>
        </Plegable>
      </div>
      <div className="col-span-12 xl:col-span-5 panel overflow-hidden min-h-[360px]">
        <Mapa compacto />
      </div>
    </div>
  );
}

function TarjetaQuebrada({ q }: { q: Quebrada }) {
  const { data: e } = useEstado();
  const eq = e?.quebradas.find((x) => x.quebrada_id === q.id);
  const lecturas = e?.estaciones.filter((l) => q.estaciones.some((s) => s.id === l.node_id)) ?? [];
  const eta = eq?.eta_min_impacto;
  const punto = eta ? q.puntos_impacto.find((p) => p.id === eta.punto_id) : undefined;
  const viejo = lecturas.length > 0 && lecturas.every((l) => l.frescura.vieja);
  return (
    <section className="panel p-4">
      <div className="flex items-center gap-3 flex-wrap">
        <h3 className="text-lg font-semibold">{q.nombre}</h3>
        {viejo && <span className="text-xs text-amarillo">datos viejos: los valores no son actuales</span>}
        <span className="text-xs text-tx3">{q.comuna} · {formato(q.largo_km, 0)} km · Tc {q.tc_min != null ? `${formato(q.tc_min / 60, 1)} h` : "—"}{q.tc_rango_min ? ` (${formato((q.tc_rango_min[0] ?? 0) / 60, 1)}–${formato((q.tc_rango_min[1] ?? 0) / 60, 1)} h)` : ""}</span>
        <span className="ml-auto">{eq && <PildoraSeveridad s={eq.severidad} senapred={eq.senapred} grande />}</span>
      </div>
      <div className={cx("grid grid-cols-3 gap-3 mt-3", viejo && "viejo")}>
        <Grande icono={<TrendingUp size={16} />} etiqueta="Tasa máx. de ascenso"
          valor={eq?.tasa_max_cm_min != null ? `${eq.tasa_max_cm_min > 0 ? "+" : ""}${formato(eq.tasa_max_cm_min, 2)}` : "—"} unidad="cm/min"
          tono={eq?.tasa_max_cm_min != null && eq.tasa_max_cm_min > 0.5 ? "var(--rojo)" : undefined} />
        <Grande icono={<Clock size={16} />} etiqueta="Llegada estimada al impacto"
          valor={eta ? formato(eta.minutos, 0) : "—"} unidad={eta ? "min" : ""}
          pista={eta ? `${eta.metodo}` : "Solo con una estación en atención o peligro"} />
        <Grande icono={<MapPin size={16} />} etiqueta="Punto más cercano" valor={punto?.nombre ?? "—"}
          unidad={punto ? `${punto.tipo} · km ${formato(punto.km_desembocadura, 1)}` : ""} chico />
      </div>
      <div className="mt-3 grid gap-2">
        {lecturas.map((l) => <FilaEstacion key={l.node_id} l={l} codigo={q.estaciones.find((s) => s.id === l.node_id)?.codigo ?? ""} />)}
      </div>
    </section>
  );
}

function Grande({ icono, etiqueta, valor, unidad, tono, pista, chico }: {
  icono: React.ReactNode; etiqueta: string; valor: string; unidad?: string; tono?: string; pista?: string; chico?: boolean;
}) {
  return (
    <div className="bg-sup2 rounded-lg p-3 border border-borde min-w-0" title={pista}>
      <div className="etiqueta flex items-center gap-1.5">{icono}{etiqueta}</div>
      <div className={cx("mt-1 font-semibold truncate", chico ? "text-base" : "num text-3xl")} style={{ color: tono }}>{valor}</div>
      {unidad && <div className="text-xs text-tx3 truncate">{unidad}</div>}
    </div>
  );
}

function FilaEstacion({ l, codigo }: { l: LecturaTelemetria; codigo: string }) {
  return (
    <div className={cx("flex items-center gap-3 text-sm bg-sup2 rounded-md px-3 py-2 border border-borde", l.frescura.vieja && "viejo")}>
      <b className="w-10">{codigo}</b>
      <PildoraSeveridad s={l.severidad} />
      <span className="num">{l.nivel_cm != null ? `${formato(l.nivel_cm, 0)} cm` : "—"}</span>
      <span className="text-tx3 text-xs">{edadTexto(l.frescura.edad_s)}</span>
      <div className="ml-auto flex items-center gap-1" aria-label="Previsión del modelo">
        <span className="text-[11px] text-tx3 mr-1">previsión</span>
        {[15, 30, 60, 120].map((h) => {
          const p = l.prevision.find((x) => x.horizonte_min === h);
          const c = p == null ? "var(--gris)" : p.alerta_roja ? "var(--rojo)" : "var(--verde)";
          return (
            <span key={h} className="num text-[11px] px-1.5 py-0.5 rounded"
              style={{ color: c, border: `1px solid ${c}` }}
              title={p ? `${h} min: ${formato(p.nivel_pred_cm, 0)} cm${p.alerta_roja ? " · alerta roja prevista" : ""}` : `${h} min: sin previsión`}>
              {h}′ {p == null ? "·" : p.alerta_roja ? "✕" : "✓"}
            </span>
          );
        })}
      </div>
    </div>
  );
}
