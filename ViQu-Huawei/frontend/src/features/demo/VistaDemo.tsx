// Modo feria: los 3 escenarios grabados (normal, intermedio, catastrófico), ~30 s cada uno, sin servidor.
// Pantalla simple como pidió el evaluador: mapa + estado de los sensores + «¿hay que actuar?» + semáforo 15–120 min.
import { Pause, Play, Presentation, RotateCcw, Square } from "lucide-react";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEstado, useFuente } from "@/app/datos";
import { Boton, PildoraSeveridad, SEV, Vacio, cx, formato, horaTexto } from "@/components/base";
import { Mapa } from "@/map/Mapa";
import { MockFuente } from "@/services/mocks/mockFuente";
import { FranjaDecision } from "@/features/decision/FranjaDecision";
import { GUION, useDato, useIdioma, useT } from "@/app/idioma";

export function VistaDemo() {
  const fuente = useFuente();
  if (!(fuente instanceof MockFuente)) {
    return <Vacio titulo="El modo feria usa escenarios grabados" accion={<Boton onClick={() => { location.href = `${location.pathname}?demo#/demo`; }}>Abrir modo feria</Boton>} />;
  }
  return <Demo f={fuente} />;
}

// El pitch va de menos a más (normal → intermedio → catastrófico), sea cual sea el orden del índice grabado.
const ORDEN_PITCH = ["normal", "intermedio", "catastrofico"];
function ordenPitch(indice: { clave: string }[] | undefined): string[] {
  const claves = (indice ?? []).map((x) => x.clave);
  const rango = (c: string) => (ORDEN_PITCH.includes(c) ? ORDEN_PITCH.indexOf(c) : ORDEN_PITCH.length);
  return [...claves].sort((a, b) => rango(a) - rango(b));
}

function Demo({ f }: { f: MockFuente }) {
  const qc = useQueryClient();
  const { data: indice } = useQuery({ queryKey: ["demo-indice"], queryFn: () => f.indice() });
  const { data: esc } = useQuery({ queryKey: ["demo-esc"], queryFn: () => f.escenario() });
  const [clave, setClave] = useState("catastrofico");
  const i = useSyncExternalStore((cb) => f.reloj.escuchar(cb), () => f.reloj.indice);
  const pausa = useSyncExternalStore((cb) => f.reloj.escuchar(cb), () => f.reloj.pausa);
  const { data: e } = useEstado();
  // Modo pitch (rama ViQu-Huawei; guion del evaluador externo P15): normal → intermedio → catastrófico, ~30 s cada uno, con el
  // texto de cada escenario en pantalla (español o inglés) y la franja de decisión sobre el mapa.
  const [pitch, setPitch] = useState(false);
  const idioma = useIdioma((s) => s.idioma);
  const t = useT();
  const dato = useDato();

  // Al cambiar de escenario: el reloj vuelve a 0 y queda en pausa hasta que el nuevo esté cargado (si no, el último
  // cuadro del anterior hacía saltar también el siguiente y el pitch se salteaba «intermedio»).
  const pitchRef = useRef(false);
  pitchRef.current = pitch;
  useEffect(() => {
    f.cargar(clave).then(() => {
      f.reloj.ir(0);
      if (pitchRef.current) { f.reloj.pausa = false; f.reloj.avisar(); }
      qc.invalidateQueries();
    });
  }, [clave, f, qc]);

  useEffect(() => {
    if (!pitch || f.reloj.total < 2 || i < f.reloj.total - 1) return;
    const claves = ordenPitch(indice);
    const k = claves.indexOf(clave);
    if (k >= 0 && k < claves.length - 1) { f.reloj.pausa = true; f.reloj.ir(0); setClave(claves[k + 1]!); }
    else { setPitch(false); f.reloj.pausa = true; f.reloj.avisar(); }
  }, [i, pitch, clave, indice, f]);

  const iniciarPitch = () => {
    const primera = ordenPitch(indice)[0] ?? "normal";
    setPitch(true);
    f.reloj.pausa = false;
    if (primera === clave) { f.reloj.ir(0); f.reloj.avisar(); } else setClave(primera);
  };

  if (!e) return <Vacio titulo="Cargando escenario…" />;
  const peor = SEV[e.peor];
  const actuar = ["AMARILLO", "ROJO", "ROJO_SC"].includes(e.peor);
  return (
    <div className="h-full grid grid-cols-12 gap-3 p-3 min-h-0">
      <div className="col-span-12 lg:col-span-8 panel overflow-hidden relative min-h-[400px]">
        <Mapa />
        <div className="absolute top-3 right-3 z-10 max-w-[min(620px,calc(100%-12rem))]"><FranjaDecision /></div>
        {pitch && GUION[clave] && (
          <div className="absolute left-3 right-3 bottom-8 z-10 panel px-4 py-3 text-base font-medium shadow-lg" role="status">
            {GUION[clave][idioma]}
          </div>
        )}
        <div className="absolute top-3 left-3 panel px-3 py-2 text-sm">
          <div className="etiqueta">{t("demo.escenario")}</div>
          <div className="font-semibold">{esc?.nombre ? dato(esc.nombre) : "—"}</div>
          <div className="text-xs text-tx3 num">{horaTexto(e.hora_dato, true)}</div>
        </div>
      </div>
      <div className="col-span-12 lg:col-span-4 flex flex-col gap-3 min-h-0">
        <section className="panel p-5" style={{ borderColor: actuar ? peor.color : undefined }}>
          <div className="etiqueta">{t("pitch.actuar")}</div>
          <div className="flex items-center gap-3 mt-2">
            <peor.icono size={48} style={{ color: peor.color }} />
            <div className="text-4xl font-bold" style={{ color: peor.color }}>{actuar ? t("pitch.si") : t("pitch.no")}</div>
          </div>
          <div className="mt-2"><PildoraSeveridad s={e.peor} senapred={e.quebradas[0]?.senapred} grande /></div>
          <div className="text-sm text-tx2 mt-2 first-letter:uppercase">{dato(e.quebradas[0]?.accion)}.</div>
        </section>
        <section className="panel p-4 space-y-2">
          <div className="etiqueta">{t("demo.sensores")}</div>
          {e.estaciones.map((l) => (
            <div key={l.node_id} className="flex items-center gap-2 bg-sup2 rounded-md px-3 py-2 border border-borde">
              <b className="w-10">N{String(l.node_id).padStart(2, "0")}</b>
              <PildoraSeveridad s={l.severidad} />
              <span className="num ml-auto text-lg">{l.nivel_cm != null ? `${formato(l.nivel_cm, 0)} cm` : "—"}</span>
            </div>
          ))}
          <div className="etiqueta pt-2">{t("demo.prevision")}</div>
          <div className="grid grid-cols-4 gap-2">
            {[15, 30, 60, 120].map((h) => {
              const roja = e.estaciones.some((l) => l.prevision.find((p) => p.horizonte_min === h)?.alerta_roja);
              const hay = e.estaciones.some((l) => l.prevision.some((p) => p.horizonte_min === h));
              const c = !hay ? "var(--gris)" : roja ? "var(--rojo)" : "var(--verde)";
              return (
                <div key={h} className="rounded-lg text-center py-2 border-2" style={{ borderColor: c, color: c }}>
                  <div className="num text-xl font-bold">{h}′</div>
                  <div className="text-xs">{!hay ? "—" : roja ? t("demo.peligro") : t("demo.normal")}</div>
                </div>
              );
            })}
          </div>
        </section>
        <section className="panel p-4 mt-auto">
          <div className="flex gap-2 flex-wrap">
            {(indice ?? []).map((x) => (
              <button key={x.clave} onClick={() => setClave(x.clave)} title={dato(x.texto)}
                className={cx("flex-1 min-h-11 rounded-lg border px-3 text-sm cursor-pointer", clave === x.clave ? "bg-sup3 border-acento font-semibold" : "border-borde hover:bg-sup2")}>
                {dato(x.nombre)}
              </button>
            ))}
          </div>
          <div className="flex items-center gap-2 mt-3">
            <Boton onClick={() => { f.reloj.pausa = !f.reloj.pausa; f.reloj.avisar(); }} aria-label={pausa ? "Reproducir" : "Pausar"}>
              {pausa ? <Play size={16} /> : <Pause size={16} />}
            </Boton>
            <Boton onClick={() => f.reloj.ir(0)} aria-label="Reiniciar"><RotateCcw size={16} /></Boton>
            <Boton onClick={() => (pitch ? setPitch(false) : iniciarPitch())} variante={pitch ? "secundario" : "primario"}>
              {pitch ? <Square size={16} /> : <Presentation size={16} />} {pitch ? t("pitch.detener") : t("pitch.boton")}
            </Boton>
            <input type="range" min={0} max={Math.max(0, f.reloj.total - 1)} value={i} onChange={(ev) => f.reloj.ir(Number(ev.target.value))}
              className="flex-1 accent-[var(--acento)]" aria-label="Avance del escenario" />
          </div>
          <div className="text-[11px] text-tx3 mt-2">{dato(esc?.texto)} {dato(esc?.origen)}</div>
        </section>
      </div>
    </div>
  );
}
