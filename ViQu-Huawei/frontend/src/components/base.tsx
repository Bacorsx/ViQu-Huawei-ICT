// Componentes base al estilo shadcn/ui (propios, sin dependencias): severidad, tarjeta, valor con frescura, botón.
import { AlertOctagon, AlertTriangle, CheckCircle2, HelpCircle, WifiOff, type LucideIcon } from "lucide-react";
import { type ClaveTexto, useDato, useIdioma, useT } from "@/app/idioma";
import type { ButtonHTMLAttributes, ReactNode } from "react";
import type { Severidad } from "@/types/dominio";

export const SEV: Record<Severidad, { texto: string; color: string; icono: LucideIcon; orden: number }> = {
  VERDE: { texto: "Normal", color: "var(--verde)", icono: CheckCircle2, orden: 1 },
  AMARILLO: { texto: "Atención", color: "var(--amarillo)", icono: AlertTriangle, orden: 2 },
  ROJO_SC: { texto: "Peligro sin confirmar", color: "var(--rojo-sc)", icono: HelpCircle, orden: 3 },
  ROJO: { texto: "Peligro", color: "var(--rojo)", icono: AlertOctagon, orden: 4 },
  GRIS: { texto: "Sin dato", color: "var(--gris)", icono: WifiOff, orden: 0 },
};

export function cx(...c: (string | false | null | undefined)[]) {
  return c.filter(Boolean).join(" ");
}

export function PildoraSeveridad({ s, senapred, grande = false }: { s: Severidad; senapred?: string; grande?: boolean }) {
  const d = SEV[s];
  const I = d.icono;
  const t = useT();
  const dato = useDato();
  return (
    <span
      className={cx("inline-flex items-center gap-1.5 rounded-full font-semibold whitespace-nowrap shrink-0", grande ? "px-3 py-1.5 text-base" : "px-2 py-0.5 text-xs")}
      style={{ color: d.color, background: `color-mix(in srgb, ${d.color} 14%, transparent)`, border: `1px solid color-mix(in srgb, ${d.color} 40%, transparent)` }}
      title={dato(senapred)}
    >
      <I size={grande ? 18 : 13} aria-hidden />
      {t(`sev.${s}` as ClaveTexto)}
      {senapred && grande && <span className="font-normal opacity-80">· {dato(senapred)}</span>}
    </span>
  );
}

export function Tarjeta({ titulo, accion, children, className, pie }: {
  titulo?: ReactNode; accion?: ReactNode; children: ReactNode; className?: string; pie?: ReactNode;
}) {
  return (
    <section className={cx("panel flex flex-col min-h-0", className)}>
      {(titulo || accion) && (
        <header className="flex items-center justify-between gap-2 px-4 pt-3 pb-2">
          <h2 className="etiqueta">{titulo}</h2>
          {accion}
        </header>
      )}
      <div className="px-4 pb-4 min-h-0 flex-1">{children}</div>
      {pie && <footer className="px-4 py-2 border-t border-borde text-xs text-tx3">{pie}</footer>}
    </section>
  );
}

export function Metrica({ etiqueta, valor, unidad, viejo, tono, pista }: {
  etiqueta: string; valor: number | null | undefined; unidad?: string; viejo?: boolean; tono?: string; pista?: string;
}) {
  const vacio = valor == null || Number.isNaN(valor);
  return (
    <div className={cx("min-w-0", viejo && "viejo")} title={pista}>
      <div className="etiqueta truncate">{etiqueta}</div>
      <div className="flex items-baseline gap-1 mt-0.5">
        <span className="num text-2xl font-semibold" style={{ color: vacio ? "var(--texto-3)" : tono }}>
          {vacio ? "—" : formato(valor)}
        </span>
        {unidad && !vacio && <span className="text-tx3 text-xs">{unidad}</span>}
      </div>
    </div>
  );
}

export function formato(v: number, dec?: number) {
  const d = dec ?? (Math.abs(v) >= 100 ? 0 : Math.abs(v) >= 10 ? 1 : 2);
  return v.toLocaleString("es-CL", { minimumFractionDigits: d, maximumFractionDigits: d });
}

export function Boton({ variante = "secundario", className, ...p }: ButtonHTMLAttributes<HTMLButtonElement> & {
  variante?: "primario" | "secundario" | "fantasma" | "peligro";
}) {
  const estilos = {
    primario: "bg-acento text-fondo hover:brightness-110 font-semibold",
    secundario: "bg-sup2 border border-borde2 text-tx hover:bg-sup3",
    fantasma: "text-tx2 hover:text-tx hover:bg-sup2",
    peligro: "bg-rojo text-white hover:brightness-110 font-semibold",
  }[variante];
  return (
    <button
      {...p}
      className={cx("inline-flex items-center justify-center gap-2 rounded-lg px-3 min-h-11 text-sm transition disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer", estilos, className)}
    />
  );
}

export function Vacio({ titulo, texto, accion }: { titulo: string; texto?: string; accion?: ReactNode }) {
  return (
    <div className="h-full min-h-32 flex flex-col items-center justify-center text-center gap-2 p-6">
      <div className="text-tx2 font-medium">{titulo}</div>
      {texto && <div className="text-tx3 text-sm max-w-md">{texto}</div>}
      {accion}
    </div>
  );
}

export function edadTexto(seg: number | null | undefined): string {
  if (seg == null) return "sin dato";
  if (seg < 90) return `hace ${Math.round(seg)} s`;
  if (seg < 5400) return `hace ${Math.round(seg / 60)} min`;
  if (seg < 172800) return `hace ${Math.round(seg / 3600)} h`;
  return `hace ${Math.round(seg / 86400)} días`;
}

export function horaTexto(iso: string | null | undefined, conFecha = false): string {
  if (!iso) return "—";
  const d = new Date(iso);
  return d.toLocaleString(useIdioma.getState().idioma === "en" ? "en-GB" : "es-CL", conFecha
    ? { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }
    : { hour: "2-digit", minute: "2-digit" });
}
