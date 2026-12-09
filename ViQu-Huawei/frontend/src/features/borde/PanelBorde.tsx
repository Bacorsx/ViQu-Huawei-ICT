// Pantalla del gateway (rama ViQu-Huawei): lo que decide y pronostica el borde, tal como lo publica el gateway
// (gateway/estado_borde.py → GET /api/v1/borde). Dos formas:
//   PanelBorde   compacto, bajo la franja de decisión del COGRID;
//   VistaGateway pantalla completa (#/gateway) para la pantalla de 7" del kit de la maqueta: se ve en el mismo equipo
//                sin iniciar sesión (desde otro equipo el servidor la pide).
// Solo presenta: el semáforo lo deciden las reglas del gateway y el pronóstico lo calcula el modelo de borde.
import { BrainCircuit, Cpu, WifiOff } from "lucide-react";
import { useBorde } from "@/app/datos";
import { type ClaveTexto, useT } from "@/app/idioma";
import { PildoraSeveridad, SEV, cx, formato } from "@/components/base";
import type { EstadoGateway, SensorBorde } from "@/types/borde";
import type { Severidad } from "@/types/dominio";

function num(v: number | null | undefined, u: string, dec?: number) {
  return v == null || Number.isNaN(v) ? "—" : `${formato(v, dec)} ${u}`;
}

const ORIGEN_ISO = { pronostico: "gw.iso_pronostico", conservadora: "gw.iso_conservadora", fija: "gw.iso_fija" } as const;

/** Probabilidad del umbral regional (Mardones, 2019) con su rango y la isoterma con que se calculó. */
function Regional({ s, grande }: { s: SensorBorde; grande?: boolean }) {
  const t = useT();
  if (s.prob_flujo_regional == null) return null;
  const r = s.prob_flujo_rango;
  const alto = s.prob_flujo_regional >= 0.5;
  return (
    <div className={cx("num", grande ? "text-sm" : "text-[11px]", alto ? "text-amarillo font-semibold" : "text-tx3")}>
      {t("gw.regional")}: P {formato(s.prob_flujo_regional, 2)}
      {r && r[0] !== r[1] && ` (${formato(r[0], 2)}–${formato(r[1], 2)})`}
      {s.isoterma_m != null && ` · ${t("gw.isoterma")} ${formato(s.isoterma_m, 0)} m`}
      {s.isoterma_origen && ` (${t(ORIGEN_ISO[s.isoterma_origen])})`}
    </div>
  );
}

function Horizontes({ s, grande }: { s: SensorBorde; grande?: boolean }) {
  const p = s.pronostico;
  if (!p?.horizontes?.length) return null;
  return (
    <div className="flex gap-1.5 flex-wrap">
      {p.horizontes.map((h) => {
        const sev: Severidad = h.rojo ? "ROJO" : "VERDE";
        return (
          <div key={h.horizonte_min} title={`umbral ${formato(h.umbral_cm)} cm`}
               className={cx("rounded-md px-2 py-1 text-center", h.tendencia && "opacity-55", grande ? "min-w-28" : "min-w-20")}
               style={{ background: `color-mix(in srgb, ${SEV[sev].color} 22%, transparent)`, border: `1px solid ${SEV[sev].color}` }}>
            <div className={cx("text-tx3 leading-none", grande ? "text-xs" : "text-[10px]")}>{h.etiqueta}</div>
            <div className={cx("num font-bold leading-tight", grande ? "text-xl" : "text-xs")} style={{ color: SEV[sev].color }}>
              {formato(h.nivel_pred_cm)} cm
            </div>
          </div>
        );
      })}
    </div>
  );
}

function Explicacion({ s, grande }: { s: SensorBorde; grande?: boolean }) {
  const t = useT();
  const e = s.pronostico?.explicacion;
  if (!e) return null;
  const aportes = Object.entries(e.aportes_cm).filter(([, v]) => Math.abs(v) >= 0.05)
    .sort((a, b) => Math.abs(b[1]) - Math.abs(a[1])).slice(0, 4);
  const max = Math.max(...aportes.map(([, v]) => Math.abs(v)), 0.01);
  return (
    <div className={cx("space-y-1", grande ? "text-base" : "text-xs")}>
      <div className="text-tx2"><b>{t("gw.porque")}:</b> {e.texto}</div>
      {grande && (
        <div className="space-y-1">
          {aportes.map(([g, v]) => (
            <div key={g} className="flex items-center gap-2">
              <span className="w-64 shrink-0 truncate text-tx3 text-sm">{g}</span>
              <span className="flex-1 min-w-0">
                <span className="block h-3 rounded-sm" style={{ width: `${(100 * Math.abs(v)) / max}%`,
                  background: v >= 0 ? "var(--rojo)" : "var(--verde)" }} />
              </span>
              <span className="num text-sm w-20 shrink-0 text-right whitespace-nowrap">{v >= 0 ? "+" : "−"}{formato(Math.abs(v), 1)} cm</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function FilaSensor({ s, grande }: { s: SensorBorde; grande?: boolean }) {
  const t = useT();
  const p = s.pronostico;
  return (
    <div className={cx("rounded-lg border border-borde p-2 space-y-1.5", grande && "p-4 space-y-3")}>
      <div className="flex items-center gap-2 flex-wrap">
        <span className={cx("font-semibold", grande ? "text-xl" : "text-xs")} title={s.nombre}>{s.codigo}</span>
        <PildoraSeveridad s={s.estado} grande={grande} />
        {s.sin_senal && (
          <span className="inline-flex items-center gap-1 text-xs font-bold px-2 py-0.5 rounded-md bg-rojo text-white" role="alert">
            <WifiOff size={13} /> SIN SEÑAL
          </span>
        )}
        <span className={cx("num text-tx2", grande ? "text-lg" : "text-xs")}>
          {t("gw.nivel")} {num(s.nivel_cm, "cm")} · {t("gw.subida")} {num(s.subida_cm, "cm")} · {t("gw.lluvia")} {num(s.lluvia_1h_mm, "mm")}
        </span>
      </div>
      <Regional s={s} grande={grande} />
      {p ? (
        <>
          <div className={cx("flex items-center gap-2 font-semibold", grande ? "text-lg" : "text-xs")}
               style={{ color: p.rojo ? "var(--rojo)" : "var(--verde)" }}>
            <BrainCircuit size={grande ? 22 : 14} />
            {t("gw.ia")}: {p.rojo ? `${t("gw.ia_rojo")} · ${p.etiqueta}` : t("gw.ia_normal")}
            <span className="text-tx3 font-normal text-xs">({p.backend} · {formato(p.ms, 2)} ms{p.calibrado ? " · calibrado" : ""})</span>
          </div>
          <Horizontes s={s} grande={grande} />
          <Explicacion s={s} grande={grande} />
        </>
      ) : (
        <div className="text-xs text-tx3">{t("gw.historia")}</div>
      )}
      {grande && s.motivos.length > 0 && <div className="text-sm text-tx3">{s.motivos.join(" · ")}</div>}
    </div>
  );
}

function Encabezado({ b, grande }: { b: EstadoGateway; grande?: boolean }) {
  const t = useT();
  return (
    <div className={cx("flex items-center justify-between gap-3 flex-wrap text-tx3", grande ? "text-sm" : "text-[11px]")}>
      <span className="inline-flex items-center gap-1.5 font-semibold text-tx2">
        <Cpu size={grande ? 18 : 13} /> {t("gw.titulo")}
        {b.modelo?.motor && <span className="font-normal text-tx3">· {b.modelo.motor} ({b.modelo.backend})</span>}
      </span>
      <span>
        {t("gw.perfil")}: <b className="text-tx2">{b.perfil?.nombre}</b>
        {b.perfil && b.perfil.escala_tiempo !== 1 && ` · 15 min ≈ ${formato(900 * b.perfil.escala_tiempo, 0)} s`}
        {b.maqueta?.tramo && ` · tramo «${b.maqueta.tramo}»`}
        {b.isoterma && ` · ${t("gw.isoterma")} ${formato(b.isoterma.cota_m, 0)} m (${t(ORIGEN_ISO[b.isoterma.origen])})`}
      </span>
    </div>
  );
}

/** Compacto, para la franja de decisión del COGRID. No aparece si el gateway no publica nada. */
export function PanelBorde() {
  const t = useT();
  const { data: b } = useBorde(2000);
  if (!b?.disponible || !b.sensores?.length) return null;
  return (
    <div className={cx("panel p-2 space-y-1.5 shadow-lg", !b.vigente && "viejo")} role="region" aria-label={t("gw.titulo")}>
      <Encabezado b={b} />
      {!b.vigente && <div className="text-xs text-amarillo">{t("gw.viejo")} ({Math.round(b.edad_s ?? 0)} s)</div>}
      {b.sensores.map((s) => <FilaSensor key={s.node_id} s={s} />)}
      <div className="text-[10px] text-tx3 px-1">{t("gw.semaforo")}</div>
    </div>
  );
}

/** Pantalla completa del gateway (#/gateway): la de 7" del kit de la maqueta. */
export function VistaGateway() {
  const t = useT();
  const { data: b, error } = useBorde(1000);
  if (error) return <div className="p-6 text-tx3">{(error as Error).message}</div>;
  if (!b) return <div className="p-6 text-tx3">…</div>;
  if (!b.disponible || !b.sensores?.length) return <div className="p-6 text-tx2 text-lg">{b.aviso ?? t("gw.historia")}</div>;
  const peor = (b.peor ?? "GRIS") as Severidad;
  return (
    <div className="h-full overflow-auto p-4 space-y-3">
      <div className="rounded-xl p-4 flex items-center justify-between gap-4 flex-wrap"
           style={{ background: `color-mix(in srgb, ${SEV[peor].color} 28%, transparent)`, border: `2px solid ${SEV[peor].color}` }}>
        <span className="text-4xl font-black" style={{ color: SEV[peor].color }}>{t(`sev.${peor}` as ClaveTexto).toUpperCase()}</span>
        {!b.vigente && <span className="text-amarillo font-semibold">{t("gw.viejo")} ({Math.round(b.edad_s ?? 0)} s)</span>}
        <Encabezado b={b} grande />
      </div>
      {b.sensores.slice().sort((x, y) => y.node_id - x.node_id).map((s) => <FilaSensor key={s.node_id} s={s} grande />)}
      <div className="text-sm text-tx3">{t("gw.semaforo")} {t("decision.encuadre")}</div>
    </div>
  );
}
