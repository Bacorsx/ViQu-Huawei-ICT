// Área Gestión (Jefatura y Analista): Costos y mantención · Beneficio · Calculadora en vivo.
// Todo el cálculo lo hace el servidor (central/gestion.py); aquí solo se edita la configuración y se presenta.
import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import { useFuente } from "@/app/datos";
import { Vacio, cx } from "@/components/base";
import type { ConfigGestion } from "@/types/gestion";
import { Beneficio } from "./Beneficio";
import { Calculadora } from "./Calculadora";
import { CostosMantencion } from "./CostosMantencion";

type Sub = "costos" | "beneficio" | "calculadora";
const SUBS: { id: Sub; nombre: string; pregunta: string }[] = [
  { id: "costos", nombre: "Costos y mantención", pregunta: "¿Cuánto cuesta instalar y mantener ViQu por fase, y cuándo se reponen las piezas?" },
  { id: "beneficio", nombre: "Beneficio", pregunta: "¿Cuánto cuesta proteger a cada habitante y cada activo crítico expuesto?" },
  { id: "calculadora", nombre: "Calculadora", pregunta: "¿Y si cambio piezas, nodos, quebradas o fases? Resultado en vivo a 1, 3, 5 y 10 años." },
];

export function VistaGestion() {
  const fuente = useFuente();
  const { data: cat, error } = useQuery({ queryKey: ["gestion", "catalogo"], queryFn: () => fuente.gestionCatalogo(), staleTime: Infinity });
  const [sub, setSub] = useState<Sub>(() => {
    try {
      return (localStorage.getItem("viqu.gestion.sub") as Sub) || "costos";
    } catch {
      return "costos";
    }
  });
  // la configuración editada en la calculadora alimenta también Costos y Beneficio
  const [cfg, setCfg] = useState<ConfigGestion | null>(null);
  useEffect(() => {
    if (cat && !cfg) setCfg(structuredClone(cat.config));
  }, [cat, cfg]);
  useEffect(() => {
    try {
      localStorage.setItem("viqu.gestion.sub", sub);
    } catch {
      /* sin almacenamiento */
    }
  }, [sub]);
  const actual = useMemo(() => SUBS.find((s) => s.id === sub)!, [sub]);

  if (error) return <Vacio titulo="Gestión no disponible" texto={(error as Error).message} />;
  if (!cat || !cfg) return <Vacio titulo="Cargando gestión…" />;
  return (
    <div className="h-full flex flex-col min-h-0">
      <div className="flex items-center gap-2 px-3 pt-3 flex-wrap">
        {SUBS.map((s) => (
          <button key={s.id} onClick={() => setSub(s.id)}
            className={cx("px-4 min-h-11 rounded-lg text-sm cursor-pointer border", sub === s.id ? "bg-sup3 border-acento font-semibold" : "border-borde text-tx2 hover:bg-sup2")}>
            {s.nombre}
          </button>
        ))}
        <span className="text-sm text-tx3 ml-2">{actual.pregunta}</span>
        <span className="ml-auto text-xs text-tx3">Cotización {cat.cotizacion.fecha} · dólar ${cat.cotizacion.dolar.toLocaleString("es-CL")}</span>
      </div>
      <div className="flex-1 min-h-0 overflow-auto p-3">
        {sub === "costos" && <CostosMantencion cat={cat} cfg={cfg} />}
        {sub === "beneficio" && <Beneficio cfg={cfg} />}
        {sub === "calculadora" && <Calculadora cat={cat} cfg={cfg} setCfg={setCfg} />}
      </div>
    </div>
  );
}

export const clp = (v: number | null | undefined) =>
  v == null ? "—" : `$${Math.round(v).toLocaleString("es-CL")}`;
export const millones = (v: number | null | undefined) =>
  v == null ? "—" : `$${(v / 1e6).toLocaleString("es-CL", { maximumFractionDigits: 1 })} M`;
