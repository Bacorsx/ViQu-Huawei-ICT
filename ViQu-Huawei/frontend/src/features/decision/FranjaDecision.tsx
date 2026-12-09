// Franja de decisión (rama ViQu-Huawei; evaluación externa P11): lo primero que ve quien decide. Por estación, una fila:
// AHORA (lo observado) · 15 · 30 · 60 min (lo previsto por el modelo) · 120 min solo como tendencia (detección baja).
// Si la estación calló, lo dice en grande: «SIN SEÑAL desde HH:MM» y conserva el último estado (puede ser el sensor
// arrastrado por el aluvión). Solo presenta lo que entrega el servidor: no decide nada.
import { WifiOff } from "lucide-react";
import { useEstado, useQuebrada } from "@/app/datos";
import { SEV, cx, horaTexto } from "@/components/base";
import { useUI } from "@/store/ui";
import { useT, type ClaveTexto } from "@/app/idioma";
import type { LecturaTelemetria } from "@/types/dominio";

const ACCION = [15, 30, 60];
const TENDENCIA = 120;

type Celda = "VERDE" | "AMARILLO" | "ROJO" | "GRIS";

function previsto(l: LecturaTelemetria, h: number, amarillo?: number): Celda {
  const p = l.prevision.find((x) => x.horizonte_min === h);
  if (!p) return "GRIS";
  if (p.alerta_roja) return "ROJO";
  if (amarillo != null && p.nivel_pred_cm >= amarillo) return "AMARILLO";
  return "VERDE";
}

function Casilla({ etiqueta, s, tenue, pista }: { etiqueta: string; s: Celda | LecturaTelemetria["severidad"]; tenue?: boolean; pista?: string }) {
  const sev = SEV[s];
  const t = useT();
  return (
    <div title={pista} className={cx("flex flex-col items-center justify-center rounded-md px-2 py-1 min-w-14", tenue && "opacity-55")}
         style={{ background: `color-mix(in srgb, ${sev.color} ${tenue ? 18 : 30}%, transparent)`, border: `1px solid ${sev.color}` }}>
      <span className="text-[10px] text-tx3 leading-none">{etiqueta}</span>
      <span className="text-xs font-bold leading-tight" style={{ color: sev.color }}>{t(("sev." + s) as ClaveTexto)}</span>
    </div>
  );
}

export function FranjaDecision() {
  const t = useT();
  const { data: e } = useEstado();
  const { quebrada } = useUI();
  const { data: q } = useQuebrada(quebrada);
  if (!e) return null;
  const sensores = e.estaciones.filter((l) => !q || q.estaciones.some((s) => s.id === l.node_id));
  if (!sensores.length) return null;
  return (
    <div className="panel p-2 space-y-1.5 shadow-lg" role="region" aria-label="Decisión por horizonte">
      <div className="flex items-center justify-between gap-3 text-[11px] text-tx3 px-1">
        <span className="font-semibold text-tx2">{t("decision.titulo")}</span>
        <span>{e.origen_datos === "terreno" ? t("decision.terreno") : t("decision.simulado")} · {t("decision.umbrales")}: {e.fuente_umbrales || "—"}</span>
      </div>
      {sensores.map((l) => {
        const est = q?.estaciones.find((s) => s.id === l.node_id);
        const amarillo = est?.umbrales?.amarillo_cm;
        return (
          <div key={l.node_id} className="flex items-center gap-1.5 flex-wrap">
            <span className="text-xs font-semibold w-24 truncate" title={est?.nombre}>{est?.codigo ?? `N${String(l.node_id).padStart(2, "0")}`}</span>
            <Casilla etiqueta={t("decision.ahora")} s={l.severidad} />
            {ACCION.map((h) => <Casilla key={h} etiqueta={`${h} min`} s={previsto(l, h, amarillo)} />)}
            <Casilla etiqueta={`${TENDENCIA} min`} s={previsto(l, TENDENCIA, amarillo)} tenue
                     pista={t("decision.tendencia")} />
            {l.frescura.sin_senal && (
              <span className="inline-flex items-center gap-1 text-xs font-bold px-2 py-1 rounded-md bg-rojo text-white" role="alert">
                <WifiOff size={14} /> {t("decision.sinsenal")} {horaTexto(l.frescura.ts)}
              </span>
            )}
          </div>
        );
      })}
      <div className="text-[10px] text-tx3 px-1">
        {t("decision.encuadre")}
      </div>
    </div>
  );
}
