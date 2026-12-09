// Barra de mando: siempre visible. Rol, ámbito (drill-down), modo, despliegue, enlace, conexión y EDAD DEL DATO.
// La frescura la decide el servidor (frescura.vieja); aquí solo se muestra.
import { ChevronRight, Cloud, Moon, MoreHorizontal, Radio, Satellite, Server, Sun, Unplug, Wifi, LogOut, Languages } from "lucide-react";
import { useIdioma, useT } from "@/app/idioma";
import { useState } from "react";
import { ControlVelocidad } from "./ControlVelocidad";
import { useContexto, useEstado, useFuente } from "@/app/datos";
import { PildoraSeveridad, cx, edadTexto, horaTexto } from "@/components/base";
import { useUI } from "@/store/ui";
import { ROLES, irA, puedeVer, type Ruta } from "@/app/rutas";
import type { Ambito } from "@/types/dominio";

const TRONCAL = {
  internet: { texto: "Internet", icono: Wifi, color: "var(--verde)" },
  iridium: { texto: "Iridium", icono: Satellite, color: "var(--amarillo)" },
  sin_enlace: { texto: "Sin enlace", icono: Unplug, color: "var(--rojo)" },
} as const;

export function BarraMando({ ruta }: { ruta: Ruta }) {
  const { data: ctx } = useContexto();
  const { data: e } = useEstado();
  const fuente = useFuente();
  const { tema, fijarTema, conexion, nombre, fijarRol, errorServidor, rol } = useUI();
  const { idioma, fijar: fijarIdioma } = useIdioma();
  const t = useT();
  const modo = ctx?.modo ?? (fuente.tipo === "demo" ? "demo" : undefined);
  const viejo = e ? e.estaciones.some((l) => l.frescura.vieja) || !e.hora_dato : true;
  // edad según el reloj del servidor (en simulación es el reloj del escenario): la calcula el servidor por estación
  const edades = (e?.estaciones ?? []).map((l) => l.frescura.edad_s).filter((x): x is number => x != null);
  const edad = edades.length ? Math.min(...edades) : null;
  const tr = TRONCAL[e?.troncal ?? "internet"];
  const TrI = tr.icono;
  // solo las vistas del rol de la sesión (el tesista ve todas)
  const visibles = ROLES.filter((r) => puedeVer(rol, r.id));

  return (
    <header className="shrink-0 border-b border-borde bg-sup">
      {modo && modo !== "operativo" && (
        <div className="franja-modo text-center text-xs font-bold tracking-widest py-1 text-white"
             style={{ background: modo === "demo" ? "var(--demo)" : "var(--sim)" }} role="status">
          {modo === "demo" ? t("modo.demo")
            : `${t("modo.simulacion")}${ctx?.simulacion.escenario ? ` · ${ctx.simulacion.escenario}` : ""}`}
        </div>
      )}
      {modo === "operativo" && e?.origen_datos === "terreno" && (
        <div className="franja-modo text-center text-xs font-bold tracking-widest py-1 text-white"
             style={{ background: "var(--verde)" }} role="status">
          {t("modo.terreno")}
        </div>
      )}
      {errorServidor && (
        <div className="text-center text-xs font-semibold py-1 bg-rojo text-white" role="alert">
          El servidor respondió con error: {errorServidor}. Los valores en pantalla pueden no estar al día.
        </div>
      )}
      <div className="flex items-center gap-3 px-3 h-14 min-w-0">
        <button onClick={() => irA("inicio")} className="flex items-center gap-2 shrink-0 cursor-pointer" aria-label="Inicio">
          <img src="./viqu.svg" alt="" className="w-8 h-8" />
          <div className="leading-tight text-left hidden 2xl:block">
            <div className="font-bold tracking-wide">ViQu</div>
            <div className="text-[10px] text-tx3 -mt-0.5">Vigía de Quebrada</div>
          </div>
        </button>

        <Ambitos ambitos={ctx?.ambitos ?? []} />

        <nav className="flex items-center gap-1 ml-2 shrink-0" aria-label="Vista por rol">
          {visibles.length === 1 && !puedeVer(rol, "gestion") ? (
            <span className="px-3 h-9 inline-flex items-center rounded-md text-sm bg-sup3 text-tx font-semibold ring-1 ring-borde2">
              {visibles[0]?.corto}
            </span>
          ) : visibles.map((r) => (
            <button key={r.id} onClick={() => irA(r.id)}
              className={cx("px-3 h-9 rounded-md text-sm cursor-pointer transition",
                ruta === r.id ? "bg-sup3 text-tx font-semibold ring-1 ring-borde2" : "text-tx2 hover:text-tx hover:bg-sup2")}
              aria-current={ruta === r.id ? "page" : undefined}>
              {r.corto}
            </button>
          ))}
          {puedeVer(rol, "gestion") && fuente.tipo !== "demo" && (
            <button onClick={() => irA("gestion")}
              className={cx("px-3 h-9 rounded-md text-sm cursor-pointer transition border-l border-borde ml-1",
                ruta === "gestion" ? "bg-sup3 text-tx font-semibold ring-1 ring-borde2" : "text-tx2 hover:text-tx hover:bg-sup2")}
              aria-current={ruta === "gestion" ? "page" : undefined}>
              Gestión
            </button>
          )}
          {fuente.tipo === "demo" && (
            <button onClick={() => irA("demo")}
              className={cx("px-3 h-9 rounded-md text-sm cursor-pointer", ruta === "demo" ? "bg-sup3 font-semibold" : "text-tx2 hover:bg-sup2")}>
              Feria
            </button>
          )}
        </nav>

        <div className="ml-auto flex items-center gap-2 text-xs min-w-0 justify-end">
          {e && <span className="hidden min-[1800px]:inline-flex"><PildoraSeveridad s={e.peor} senapred={e.quebradas[0]?.senapred} /></span>}
          <Indicador titulo="Último dato consolidado por el servidor"
            className={viejo ? "text-amarillo" : "text-tx2"}>
            <span className={cx("w-2 h-2 rounded-full", conexion === "conectado" && !viejo ? "bg-verde latido" : viejo ? "bg-amarillo" : "bg-gris")} />
            <span className="num">{horaTexto(e?.hora_dato, true)}</span>
            <span className={viejo ? "font-semibold" : "text-tx3"}>{viejo ? `DATO VIEJO · ${edadTexto(edad)}` : edadTexto(edad)}</span>
          </Indicador>
          <Indicador titulo="Campo: nodos → gateway por LoRa / Reticulum (RNS). Troncal: gateway → servidor.">
            <Radio size={14} className="text-acento" /><span className="hidden 2xl:inline">LoRa/RNS</span>
            <span className="text-tx3">→</span>
            <TrI size={14} style={{ color: tr.color }} /> <span style={{ color: tr.color }}>{tr.texto}</span>
          </Indicador>
          <ControlVelocidad />
          <Menu>
            <div className="px-3 py-2 text-xs text-tx3 border-b border-borde">{nombre || "Sesión"} · {rol ?? "—"}</div>
            <div className="px-3 py-2 text-sm flex items-center gap-2">
              {ctx?.despliegue === "nube" ? <Cloud size={14} /> : <Server size={14} />}
              Servidor {ctx?.despliegue === "nube" ? "en la nube" : "local"}
              <span className={cx("w-1.5 h-1.5 rounded-full", conexion === "conectado" ? "bg-verde" : conexion === "reconectando" ? "bg-amarillo" : "bg-rojo")} />
              <span className="text-tx3 text-xs">{conexion}</span>
            </div>
            {ctx && <div className="px-3 py-2 text-sm">TRL {ctx.trl} · <span className="text-tx3 text-xs">{ctx.fase_texto}</span></div>}
            <button onClick={() => fijarTema(tema === "oscuro" ? "claro" : "oscuro")} className="w-full text-left px-3 min-h-10 text-sm hover:bg-sup2 flex items-center gap-2 cursor-pointer">
              {tema === "oscuro" ? <Sun size={14} /> : <Moon size={14} />} {tema === "oscuro" ? "Modo día" : "Modo noche"}
            </button>
            <button onClick={() => fijarIdioma(idioma === "es" ? "en" : "es")} className="w-full text-left px-3 min-h-10 text-sm hover:bg-sup2 flex items-center gap-2 cursor-pointer">
              <Languages size={14} /> {idioma === "es" ? "English (jurado)" : "Español"}
            </button>
            <button onClick={() => { void fuente.salir(); fijarRol(null); irA("inicio"); }} className="w-full text-left px-3 min-h-10 text-sm hover:bg-sup2 flex items-center gap-2 cursor-pointer border-t border-borde">
              <LogOut size={14} /> Salir
            </button>
          </Menu>
        </div>
      </div>
    </header>
  );
}

function Menu({ children }: { children: React.ReactNode }) {
  const [abierto, setAbierto] = useState(false);
  return (
    <div className="relative">
      <button onClick={() => setAbierto(!abierto)} aria-expanded={abierto} aria-label="Más opciones"
        className="w-9 h-9 grid place-items-center rounded-md hover:bg-sup2 cursor-pointer"><MoreHorizontal size={18} /></button>
      {abierto && (
        <>
          <div className="fixed inset-0 z-40" onClick={() => setAbierto(false)} />
          <div className="absolute right-0 top-10 z-50 w-72 panel py-1" onClick={() => setAbierto(false)}>{children}</div>
        </>
      )}
    </div>
  );
}

function Indicador({ children, titulo, className, ancho }: { children: React.ReactNode; titulo?: string; className?: string; ancho?: boolean }) {
  return (
    <span title={titulo} className={cx(ancho ? "hidden 2xl:inline-flex" : "hidden lg:inline-flex", " items-center gap-1.5 h-8 px-2.5 rounded-md bg-sup2 border border-borde whitespace-nowrap", className)}>
      {children}
    </span>
  );
}

function Ambitos({ ambitos }: { ambitos: Ambito[] }) {
  const { quebrada, elegirQuebrada } = useUI();
  const q = ambitos.find((a) => a.id === quebrada) ?? ambitos.find((a) => a.nivel === "quebrada");
  const comuna = ambitos.find((a) => a.id === q?.padre);
  const region = ambitos.find((a) => a.nivel === "region");
  const quebradas = ambitos.filter((a) => a.nivel === "quebrada");
  return (
    <div className="flex items-center gap-1 text-sm shrink-0" aria-label="Ámbito">
      {[region, comuna].filter(Boolean).map((a) => (
        <span key={a!.id} className="hidden min-[1800px]:inline-flex items-center gap-1 text-tx3 whitespace-nowrap"
          title={a!.activo ? "" : `Disponible desde la fase ${a!.fase} del escalamiento`}>
          {a!.nombre}
          <ChevronRight size={14} />
        </span>
      ))}
      <select value={q?.id} onChange={(ev) => elegirQuebrada(ev.target.value)}
        className="bg-sup2 border border-borde rounded-md h-9 px-2 font-semibold text-tx cursor-pointer w-48">
        {quebradas.map((a) => <option key={a.id} value={a.id} disabled={!a.activo}>{a.nombre}</option>)}
      </select>
    </div>
  );
}
