// Sección plegable: lo secundario queda cerrado por omisión para que cada ventana muestre primero lo esencial.
// Recuerda si el usuario la abrió (por clave, en este navegador).
import { ChevronDown } from "lucide-react";
import { useState, type ReactNode } from "react";
import { cx } from "./base";

export function Plegable({ titulo, resumen, clave, abierta = false, children, className }: {
  titulo: string; resumen?: ReactNode; clave: string; abierta?: boolean; children: ReactNode; className?: string;
}) {
  const [a, setA] = useState<boolean>(() => {
    try {
      const v = localStorage.getItem(`viqu.plegable.${clave}`);
      return v == null ? abierta : v === "1";
    } catch {
      return abierta;
    }
  });
  const alternar = () => {
    setA(!a);
    try {
      localStorage.setItem(`viqu.plegable.${clave}`, a ? "0" : "1");
    } catch {
      /* sin almacenamiento */
    }
  };
  return (
    <section className={cx("panel", className)}>
      <button onClick={alternar} aria-expanded={a}
        className="w-full flex items-center gap-2 px-4 min-h-11 text-left cursor-pointer hover:bg-sup2 rounded-[10px]">
        <ChevronDown size={16} className={cx("transition-transform text-tx3", !a && "-rotate-90")} />
        <span className="etiqueta">{titulo}</span>
        {!a && resumen && <span className="text-xs text-tx3 truncate ml-2">{resumen}</span>}
      </button>
      {a && <div className="px-4 pb-4">{children}</div>}
    </section>
  );
}

/** Pestañas simples para repartir una vista densa (Analista, Tesista). */
export function Pestanas<T extends string>({ opciones, valor, onCambio }: {
  opciones: { id: T; nombre: string }[]; valor: T; onCambio: (v: T) => void;
}) {
  return (
    <div className="flex gap-1 flex-wrap" role="tablist">
      {opciones.map((o) => (
        <button key={o.id} role="tab" aria-selected={valor === o.id} onClick={() => onCambio(o.id)}
          className={cx("px-4 min-h-11 rounded-lg text-sm cursor-pointer border",
            valor === o.id ? "bg-sup3 border-acento font-semibold" : "border-borde text-tx2 hover:bg-sup2")}>
          {o.nombre}
        </button>
      ))}
    </div>
  );
}

export function usePestana<T extends string>(clave: string, defecto: T): [T, (v: T) => void] {
  const [v, setV] = useState<T>(() => {
    try {
      return (localStorage.getItem(`viqu.pestana.${clave}`) as T) || defecto;
    } catch {
      return defecto;
    }
  });
  return [v, (x: T) => {
    setV(x);
    try {
      localStorage.setItem(`viqu.pestana.${clave}`, x);
    } catch {
      /* sin almacenamiento */
    }
  }];
}
