// Velocidad de la simulación: acelerar o ralentizar en vivo (×0,5 a ×600) y pausar. En la demo de feria controla el
// reloj de reproducción. El servidor solo acepta estos cambios desde el propio equipo (/api/v1/sistema).
import { useQueryClient } from "@tanstack/react-query";
import { ChevronsLeft, ChevronsRight, Pause, Play } from "lucide-react";
import { useState, useSyncExternalStore } from "react";
import { useContexto, useFuente } from "@/app/datos";
import { cx } from "@/components/base";
import { MockFuente } from "@/services/mocks/mockFuente";

const VELOCIDADES = [0.5, 1, 2, 5, 10, 30, 60, 120, 300, 600];
const DEMO = [1, 2, 5, 10, 20]; // cuadros por segundo de la reproducción (5 = ~30 s por escenario)

const fmt = (v: number) => `×${v.toLocaleString("es-CL")}`;

export function ControlVelocidad() {
  const fuente = useFuente();
  if (fuente instanceof MockFuente) return <ControlDemo f={fuente} />;
  return <ControlServidor />;
}

function ControlServidor() {
  const fuente = useFuente();
  const qc = useQueryClient();
  const { data: ctx } = useContexto();
  const [error, setError] = useState<string | null>(null);
  const s = ctx?.simulacion;
  if (!s?.corriendo) return null;
  const real = s.modo === "real";
  const f = s.factor ?? 1;
  const i = VELOCIDADES.findIndex((v) => v >= f);
  const pedir = async (cuerpo: { accion: string; factor?: number }) => {
    setError(null);
    try {
      await fuente.simulacionControl(cuerpo.accion, cuerpo.factor);
      qc.invalidateQueries({ queryKey: ["vivo", "contexto"] });
    } catch (e) {
      setError(e instanceof Error ? e.message : "No se pudo");
    }
  };
  return (
    <Caja titulo={real ? "Modo 1:1: corre a ×1 (hora real)" : `Velocidad de la simulación${error ? ` · ${error}` : ""}`}>
      <Btn disabled={real || i <= 0} onClick={() => pedir({ accion: "velocidad", factor: VELOCIDADES[Math.max(0, i - 1)] })} etq="Más lento"><ChevronsLeft size={14} /></Btn>
      <span className={cx("num w-12 text-center font-semibold", s.pausa && "text-amarillo")}>{s.pausa ? "pausa" : fmt(f)}</span>
      <Btn disabled={real || i >= VELOCIDADES.length - 1} onClick={() => pedir({ accion: "velocidad", factor: VELOCIDADES[Math.min(VELOCIDADES.length - 1, i + 1)] })} etq="Más rápido"><ChevronsRight size={14} /></Btn>
      <Btn disabled={real} onClick={() => pedir({ accion: s.pausa ? "seguir" : "pausa" })} etq={s.pausa ? "Seguir" : "Pausar"}>
        {s.pausa ? <Play size={14} /> : <Pause size={14} />}
      </Btn>
      {s.progreso != null && <span className="num text-tx3 hidden xl:inline">{Math.round(s.progreso * 100)} %</span>}
    </Caja>
  );
}

function ControlDemo({ f }: { f: MockFuente }) {
  const cps = useSyncExternalStore((cb) => f.reloj.escuchar(cb), () => f.reloj.cuadrosPorSegundo);
  const pausa = useSyncExternalStore((cb) => f.reloj.escuchar(cb), () => f.reloj.pausa);
  const i = DEMO.indexOf(cps);
  const fijar = (v: number) => { f.reloj.cuadrosPorSegundo = v; f.reloj.avisar(); };
  return (
    <Caja titulo="Velocidad de reproducción de la demo (cada cuadro = 5 min del escenario)">
      <Btn disabled={i <= 0} onClick={() => fijar(DEMO[Math.max(0, i - 1)]!)} etq="Más lento"><ChevronsLeft size={14} /></Btn>
      <span className={cx("num w-12 text-center font-semibold", pausa && "text-amarillo")}>{pausa ? "pausa" : fmt(cps * 300)}</span>
      <Btn disabled={i >= DEMO.length - 1} onClick={() => fijar(DEMO[Math.min(DEMO.length - 1, i + 1)]!)} etq="Más rápido"><ChevronsRight size={14} /></Btn>
      <Btn onClick={() => { f.reloj.pausa = !f.reloj.pausa; f.reloj.avisar(); }} etq={pausa ? "Seguir" : "Pausar"}>
        {pausa ? <Play size={14} /> : <Pause size={14} />}
      </Btn>
    </Caja>
  );
}

function Caja({ titulo, children }: { titulo: string; children: React.ReactNode }) {
  return (
    <div title={titulo} className="inline-flex items-center gap-1 h-9 px-1 rounded-md bg-sup2 border border-borde text-xs" role="group" aria-label={titulo}>
      {children}
    </div>
  );
}

function Btn({ children, onClick, disabled, etq }: { children: React.ReactNode; onClick: () => void; disabled?: boolean; etq: string }) {
  return (
    <button onClick={onClick} disabled={disabled} aria-label={etq} title={etq}
      className="w-8 h-7 grid place-items-center rounded hover:bg-sup3 disabled:opacity-30 cursor-pointer disabled:cursor-not-allowed">
      {children}
    </button>
  );
}
