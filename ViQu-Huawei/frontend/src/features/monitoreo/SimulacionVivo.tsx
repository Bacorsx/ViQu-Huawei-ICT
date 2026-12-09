// Simulación en vivo (Analista y Tesista), como la capa «Red y equipos» de prototipo_crea: se elige un equipo y se ve
// cómo está montado, lo que mide de verdad el simulador, lo que llegó al sistema y su estado en el gateway, más el
// terreno (situación, suelo, isoterma, cauce, fallas) y los niveles medidos. Se actualiza cada 2 s. Solo lectura:
// la corrida se inicia, pausa o cambia de velocidad desde el iniciador o la barra de mando (este equipo).
import { Activity, Cpu, Radio, Router, Server } from "lucide-react";
import { useEffect, useMemo, useRef, type ReactNode } from "react";
import { Tarjeta, Vacio, cx, edadTexto, horaTexto } from "@/components/base";
import { Grafico, alfa, baseEje, color, tooltipBase } from "@/components/Grafico";
import { Plegable, usePestana } from "@/components/Plegable";
import { SEV } from "@/components/base";
import type { Severidad } from "@/types/dominio";
import { DibujoCentral, DibujoGateway, DibujoRepetidor, DibujoSensor } from "./DibujosEquipo";
import { corto, nn, useMonitoreo, type NodoVivo, type Pieza, type Vivo } from "./tipos";

const MODO: Record<string, string> = { escenario: "Escenario de práctica", real: "1:1 con la realidad (CEAZA-Met)", catastrofe: "Catástrofe documentada" };
const n0 = (v: number | null | undefined, d = 0, u = "") => (v == null ? "—" : `${v.toLocaleString("es-CL", { maximumFractionDigits: d, minimumFractionDigits: d })}${u}`);

function sev(e: string | null | undefined): Severidad {
  return (e && e in SEV ? e : "GRIS") as Severidad;
}

/** Guarda en el navegador el nivel real (la «verdad» del simulador) de cada sensor, por hora del escenario. */
function useHistorialReal(v: Vivo | undefined) {
  const h = useRef<Record<number, [string, number][]>>({});
  const ultimo = useRef<string | null>(null);
  useEffect(() => {
    if (!v?.t_virtual || v.t_virtual === ultimo.current) return;
    if (ultimo.current && v.t_virtual < ultimo.current) h.current = {};      // corrida nueva
    ultimo.current = v.t_virtual;
    for (const n of v.nodos) {
      if (n.rol !== "sensor" || !n.real) continue;
      const l = (h.current[n.id] ??= []);
      l.push([v.t_virtual, n.real.nivel_cm]);
      if (l.length > 600) l.shift();
    }
  }, [v]);
  return h.current;
}

export function SimulacionVivo() {
  const { data: v, error, dataUpdatedAt } = useMonitoreo<Vivo>("vivo", 2000);
  const real = useHistorialReal(v);
  const [sel, setSel] = usePestana<string>("monitoreo-equipo", "1");
  if (error && !v) return <Vacio titulo="Simulación no disponible" texto={(error as Error).message} />;
  if (!v) return <Vacio titulo="Cargando la simulación…" />;
  if (!v.nodos.length) return <Vacio titulo="No hay corrida registrada" texto="Inicia una simulación desde el iniciador de ViQu (este equipo) y vuelve a esta pestaña." />;
  const elegido = v.nodos.find((n) => String(n.id) === sel) ? sel : ["gw", "central"].includes(sel) ? sel : String(v.nodos[0]!.id);
  const nodo = v.nodos.find((n) => String(n.id) === elegido);
  return (
    <div className="grid gap-3">
      <Cabecera v={v} actualizado={dataUpdatedAt} />
      <div className="flex gap-1.5 flex-wrap" role="tablist" aria-label="Equipo">
        {v.nodos.map((n) => {
          const s = SEV[sev(n.estado_gateway)];
          return (
            <BotonEquipo key={n.id} activo={elegido === String(n.id)} onClick={() => setSel(String(n.id))}
              icono={n.rol === "sensor" ? <Activity size={15} /> : <Radio size={15} className="text-sim" />}
              texto={corto(n.nombre)} sub={n.apagado ? "desconectado" : n.rol === "sensor" ? s.texto : "repetidor"}
              color={n.apagado ? "var(--gris)" : n.rol === "sensor" ? s.color : "var(--sim)"} />
          );
        })}
        <BotonEquipo activo={elegido === "gw"} onClick={() => setSel("gw")} icono={<Router size={15} />} texto="Gateway edge"
          sub={v.enlace?.sin_enlace ? "sin 4G" : v.enlace?.camino ?? "—"} color="var(--verde)" />
        <BotonEquipo activo={elegido === "central"} onClick={() => setSel("central")} icono={<Server size={15} />} texto="Central"
          sub={`ciclo ${v.central?.ciclo ?? "—"}`} color="var(--amarillo)" />
      </div>
      {nodo ? <DetalleNodo n={nodo} v={v} real={real[nodo.id] ?? []} /> : elegido === "gw" ? <DetalleGateway v={v} /> : <DetalleCentral v={v} />}
    </div>
  );
}

function BotonEquipo({ activo, onClick, icono, texto, sub, color }: { activo: boolean; onClick: () => void; icono: ReactNode; texto: string; sub: string; color: string }) {
  return (
    <button role="tab" aria-selected={activo} onClick={onClick}
      className={cx("flex items-center gap-2 px-3 min-h-12 rounded-lg border text-left cursor-pointer", activo ? "bg-sup3 border-acento" : "border-borde hover:bg-sup2")}>
      <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ background: color }} aria-hidden />
      {icono}
      <span className="leading-tight"><span className={cx("block text-sm", activo && "font-semibold")}>{texto}</span>
        <span className="block text-[11px] text-tx3">{sub}</span></span>
    </button>
  );
}

function Cabecera({ v, actualizado }: { v: Vivo; actualizado: number }) {
  const estado = v.activa ? (v.sana ? (v.pausa ? "en pausa" : "en marcha") : "parcial") : "detenida";
  const tono = v.activa ? (v.sana ? (v.pausa ? "var(--amarillo)" : "var(--verde)") : "var(--rojo-sc)") : "var(--gris)";
  const t = v.terreno;
  return (
    <section className="panel p-4 grid gap-3">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
        <span className="inline-flex items-center gap-2 font-semibold" style={{ color: tono }}>
          <span className={cx("w-2.5 h-2.5 rounded-full", v.activa && !v.pausa && "latido")} style={{ background: tono }} />Corrida {estado}
        </span>
        <span className="text-sm"><span className="text-tx3">Modo </span>{MODO[v.modo ?? ""] ?? v.modo ?? "—"}</span>
        <span className="text-sm"><span className="text-tx3">Situación </span>{v.situacion ?? "—"}</span>
        <span className="text-sm"><span className="text-tx3">Velocidad </span><span className="num">{v.pausa ? "pausa" : v.factor != null ? `×${v.factor}` : "—"}</span></span>
        <span className="text-sm"><span className="text-tx3">Hora del escenario </span><span className="num">{horaTexto(v.t_virtual, true)}</span></span>
        <span className="text-sm"><span className="text-tx3">Fase </span>{v.fase.nombre ?? v.fase.id}</span>
        <span className="text-xs text-tx3 ml-auto">actualizado {edadTexto((Date.now() - actualizado) / 1000)} · cada 2 s</span>
      </div>
      <div className="h-2 rounded-full bg-sup3 overflow-hidden" role="progressbar" aria-valuenow={Math.round((v.progreso ?? 0) * 100)} aria-valuemin={0} aria-valuemax={100}>
        <div className="h-full bg-acento transition-all" style={{ width: `${Math.min(100, (v.progreso ?? 0) * 100)}%` }} />
      </div>
      <div className="flex flex-wrap gap-1.5 text-xs">
        <span className="text-tx3 mr-1">Terreno:</span>
        {t && [["Suelo", t.suelo], ["Isoterma", t.isoterma], ["Cauce", t.cauce]].map(([k, x]) => (
          <span key={k} className="px-2 py-0.5 rounded bg-sup3">{k}: {x}</span>))}
        {t?.fallas?.map((f) => <span key={f} className="px-2 py-0.5 rounded text-rojo border border-rojo/40">falla: {f}</span>)}
        {v.terreno_texto && <span className="text-tx3">· {v.terreno_texto}</span>}
        {v.aluviones.length > 0 && <span className="text-rojo font-semibold">· aluvión en la cabecera ≈ {horaTexto(v.aluviones[0], true)}</span>}
      </div>
      {!v.activa && <p className="text-xs text-tx3">Se muestra el último estado guardado. La corrida se inicia desde el iniciador de ViQu (solo en este equipo); aquí es de solo lectura.</p>}
      {v.caidos.length > 0 && <p className="text-xs text-rojo">Se detuvo: {v.caidos.join(", ")}. Reanúdala desde el iniciador.</p>}
    </section>
  );
}

function Grupos({ g }: { g: Record<string, [string, ReactNode][]> }) {
  return (
    <div className="grid sm:grid-cols-2 gap-3">
      {Object.entries(g).map(([t, filas]) => (
        <div key={t} className="bg-sup2 border border-borde rounded-lg p-3">
          <div className="etiqueta mb-1.5">{t}</div>
          <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
            {filas.map(([k, x]) => <div key={k} className="contents"><dt className="text-tx3">{k}</dt><dd className="num text-right min-w-0 break-words">{x ?? "—"}</dd></div>)}
          </dl>
        </div>
      ))}
    </div>
  );
}

function TablaPiezas({ piezas }: { piezas: Pieza[] }) {
  const total = piezas.reduce((s, p) => s + (p.precio_clp || 0), 0);
  return (
    <table className="w-full text-xs">
      <thead className="text-tx3"><tr><th className="text-left font-normal py-1">Función</th><th className="text-left font-normal">Componente</th>
        <th className="text-right font-normal">CLP</th><th className="text-right font-normal">Vida útil</th></tr></thead>
      <tbody>
        {piezas.map((p) => (
          <tr key={p.funcion + p.componente} className="border-t border-borde"><td className="py-1 pr-2">{p.funcion}</td><td className="pr-2 text-tx2">{p.componente}</td>
            <td className="text-right num">{p.precio_clp.toLocaleString("es-CL")}</td><td className="text-right num">{p.vida_anios} años</td></tr>
        ))}
        <tr className="border-t border-borde2 font-semibold"><td className="py-1" colSpan={2}>Total del equipo</td><td className="text-right num">{total.toLocaleString("es-CL")}</td><td /></tr>
      </tbody>
    </table>
  );
}

function DetalleNodo({ n, v, real }: { n: NodoVivo; v: Vivo; real: [string, number][] }) {
  const sensor = n.rol === "sensor";
  const u = n.ultimo;
  const s = SEV[sev(n.estado_gateway)];
  const g: Record<string, [string, ReactNode][]> = {
    Identidad: [["ID", nn(n.id)], ["Rol", sensor ? "sensor" : "repetidor"], ["Quebrada", n.config.quebrada ?? "—"],
      ["Posición", n.config.posicion ?? "—"], ["Cota", n0(n.config.cota_m, 0, " m")], ["Ubicación", n.config.ilustrativo ? "ilustrativa" : "real"]],
    Energía: [["Batería", n0(u?.bateria_mv, 0, " mV")], ["Carga", n.soc != null ? `${Math.round(n.soc * 100)} %` : "—"],
      ["Batería (tipo)", sensor ? "LiFePO4 6 Ah" : "LiFePO4 12 Ah"], ["Reposo", sensor ? "powerTimer (~50 nA)" : "escucha siempre"]],
    Radio: [["Último envío", horaTexto(u?.t, true)], ["seq", u?.seq ?? "—"], ["Llegó al gateway", u ? (u.entregado ? "sí" : "se perdió") : "—"],
      ["RSSI último salto", n0(u?.rssi_dbm, 1, " dBm")], ["Ruta", n.config.ruta.join(" → ")]],
  };
  if (sensor) {
    g["Medición (verdad del simulador)"] = [["Nivel", n0(n.real?.nivel_cm, 1, " cm")], ["Lluvia", n0(n.real?.lluvia_mm_h, 1, " mm/h")],
      ["Humedad del suelo", n0(n.real?.humedad_pct, 0, " %")], ["Vibración", n0(n.real?.vib_um_s, 0, " µm/s")], ["Aire", n0(n.real?.temp_c, 1, " °C")]];
    g["Estado en el gateway"] = [["Semáforo", <span key="s" style={{ color: s.color }} className="font-semibold">{s.texto}</span>],
      ["Modo", n.modo_rapido ? "rápido (cada 1 min)" : "normal (cada 5 min)"], ["Cable de ruptura", n.cable_cortado ? "cortado" : "íntegro"],
      ["Radar", n.falla_radar ? "con falla provocada" : "normal"], ["Conectado", n.apagado ? "no" : "sí"]];
  } else {
    g.Estado = [["Modo", "latido cada 15 min"], ["Conectado", n.apagado ? "no" : "sí"]];
  }
  return (
    <div className="grid gap-3">
      <div className="grid xl:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)] gap-3">
        <Tarjeta titulo={n.nombre}>
          {sensor ? <DibujoSensor n={n} /> : <DibujoRepetidor n={n} />}
          {n.cable_cortado && <p className="text-sm text-rojo mt-2">El cable de ruptura está cortado: el flujo de detritos pasó por este sensor.</p>}
        </Tarjeta>
        <Grupos g={g} />
      </div>
      {sensor && <GraficoNivel n={n} v={v} real={real} />}
      <Plegable titulo="Piezas del equipo" clave="mon-piezas" resumen={`${(sensor ? v.piezas.sensor : v.piezas.repetidor).length} piezas`}>
        <TablaPiezas piezas={sensor ? v.piezas.sensor : v.piezas.repetidor} />
      </Plegable>
    </div>
  );
}

function GraficoNivel({ n, v, real }: { n: NodoVivo; v: Vivo; real: [string, number][] }) {
  const medido = v.medido[String(n.id)] ?? [];
  const opcion = useMemo(() => ({
    grid: { left: 48, right: 48, top: 34, bottom: 28 },
    tooltip: { trigger: "axis", ...tooltipBase() },
    legend: { top: 0, textStyle: { color: color("texto-2"), fontSize: 11 }, data: ["Real (simulador)", "Medido (crudo)", "Kalman (Plata)", "Lluvia"] },
    xAxis: { type: "time", ...baseEje() },
    yAxis: [{ type: "value", name: "cm", min: 0, ...baseEje() }, { type: "value", name: "mm", min: 0, ...baseEje(), splitLine: { show: false } }],
    series: [
      { name: "Lluvia", type: "bar", yAxisIndex: 1, barMaxWidth: 4, itemStyle: { color: alfa("agua", 0.35) },
        data: medido.map((m) => [m.ts, m.lluvia_mm]) },
      { name: "Real (simulador)", type: "line", showSymbol: real.length < 20, symbolSize: 4, lineStyle: { width: 1.5, type: "dashed", color: color("texto-3") },
        itemStyle: { color: color("texto-3") }, data: real },
      { name: "Medido (crudo)", type: "scatter", symbolSize: 4, itemStyle: { color: alfa("amarillo", 0.8) },
        data: medido.map((m) => [m.ts, m.crudo]) },
      { name: "Kalman (Plata)", type: "line", showSymbol: false, lineStyle: { width: 2.4, color: color("acento") }, itemStyle: { color: color("acento") },
        data: medido.map((m) => [m.ts, m.kalman]),
        markLine: { silent: true, symbol: "none", label: { color: color("texto-3"), fontSize: 10 },
          data: [{ yAxis: v.umbrales.amarillo_cm, lineStyle: { color: color("amarillo"), type: "dotted" }, label: { formatter: "atención" } },
            { yAxis: v.umbrales.rojo_cm, lineStyle: { color: color("rojo"), type: "dotted" }, label: { formatter: "peligro" } }] } },
    ],
  }), [medido, real, v.umbrales]);
  return (
    <Tarjeta titulo={`Niveles de ${nn(n.id)}: verdad del simulador frente a lo que midió y estimó el sistema`}
      pie="Punteado: el nivel real del terreno simulado (se acumula mientras la vista está abierta). Puntos: lectura cruda del radar que llegó a Plata. Línea: estimación de Kalman. Barras: lluvia de cada lectura.">
      {medido.length === 0 && real.length === 0 ? <Vacio titulo="Sin lecturas todavía" texto="Llegan con el siguiente ciclo de la central (cada 10 s)." /> : <Grafico opcion={opcion as never} alto={280} />}
    </Tarjeta>
  );
}

function DetalleGateway({ v }: { v: Vivo }) {
  const g = v.gateway ?? {};
  const c = v.enlace ?? {};
  const env = Math.max(g.tramas_enviadas ?? 1, 1);
  return (
    <div className="grid gap-3">
      <div className="grid xl:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)] gap-3">
        <Tarjeta titulo="Gateway edge"><DibujoGateway v={v} /></Tarjeta>
        <Grupos g={{
          Tramas: [["Enviadas por los nodos", g.tramas_enviadas ?? 0], ["Aceptadas", g.recibidos ?? 0],
            ["Perdidas en el aire", `${g.perdidas_en_el_aire ?? 0} (${(100 * (g.perdidas_en_el_aire ?? 0) / env).toFixed(1)} %)`],
            ["Duplicadas", g.duplicados ?? 0], ["Rechazadas (MAC o seq)", g.rechazados ?? 0]],
          Alertas: [["Cambios de estado", g.alertas ?? 0], ["Última", g.ultima_alerta?.cambio ?? "—"], ["Registro", "HMAC encadenado"]],
          "Enlace con la central": [["Camino", c.camino ?? "—"], ["4G", c.sin_enlace ? "cortado" : "activo"], ["Respaldo satelital", c.sin_satelite ? "apagado" : "listo"],
            ["En cola", c.pendientes ?? 0], ["Entregadas", c.entregados ?? 0],
            ["Por satélite", `${c.satelite?.mensajes ?? 0} mensajes · ${c.satelite?.bytes ?? 0} B`]],
        }} />
      </div>
      {g.ultima_alerta?.mensaje && <p className="panel p-3 text-sm">{g.ultima_alerta.mensaje}</p>}
      <Plegable titulo="Piezas del gateway" clave="mon-piezas-gw"><TablaPiezas piezas={v.piezas.gateway} /></Plegable>
    </div>
  );
}

function DetalleCentral({ v }: { v: Vivo }) {
  const c = v.central ?? {};
  const ts = c.tiempos_s ?? {};
  return (
    <div className="grid gap-3">
      <Tarjeta titulo="Central (este equipo)"><DibujoCentral c={c} /></Tarjeta>
      <Grupos g={{
        Medallón: [["Tramas de la corrida", c.bronze_vivo ?? 0], ["Ciclos", c.ciclo ?? 0],
          ["Último ciclo", c.ultimo ? edadTexto(Date.now() / 1000 - c.ultimo) : "—"]],
        Tiempos: [["Plata", n0(ts.silver, 2, " s")], ["Oro", n0(ts.gold, 2, " s")], ["Previsión + SHAP", n0(ts.prediccion, 2, " s")]],
        Estado: [["Proceso", c.vivo === false ? "sin publicar estado" : "en marcha"], ["Error", c.error || "ninguno"]],
      }} />
      <p className="text-xs text-tx3 flex items-center gap-1"><Cpu size={13} /> La central relee la cola del gateway cada 10 s (hora real) y arma Plata, Oro y la previsión.</p>
    </div>
  );
}
