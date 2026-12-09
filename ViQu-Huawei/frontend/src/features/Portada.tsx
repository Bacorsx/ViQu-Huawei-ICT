// Portada: qué es ViQu e ingreso. Siempre usuario y clave: el rol lo decide el servidor (comun/usuarios.py). Las
// tarjetas de rol solo informan qué ve cada uno. En la demo de feria (sin servidor) las tarjetas sí entran.
import { ArrowRight, Languages, Lock, Presentation } from "lucide-react";
import { useState } from "react";
import { useContexto, useFuente } from "@/app/datos";
import { useIdioma } from "@/app/idioma";
import { NOMBRE_VISTA, ROLES, esDemo, irA, vistasDelRol } from "@/app/rutas";
import { Boton } from "@/components/base";
import { useUI } from "@/store/ui";
import type { Rol } from "@/types/dominio";

/** ?usuario=cogrid (en la URL o tras el #/): lo usa el iniciador para dejar el usuario escrito. */
function usuarioSugerido(): string {
  const deHash = location.hash.split("?")[1] ?? "";
  return (new URLSearchParams(location.search).get("usuario") ?? new URLSearchParams(deHash).get("usuario") ?? "")
    .slice(0, 60);
}

export function Portada() {
  const fuente = useFuente();
  const { data: ctx } = useContexto();
  const fijarRol = useUI((s) => s.fijarRol);
  const { idioma, fijar: fijarIdioma } = useIdioma();
  const demo = esDemo();
  const [usuario, setUsuario] = useState(usuarioSugerido);
  const [clave, setClave] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  const entrar = async (rol?: Rol) => {
    setError(null);
    setEnviando(true);
    try {
      const s = await fuente.sesion(demo ? { rol, nombre: "Visitante" } : { usuario: usuario.trim(), clave });
      fijarRol(s.rol, s.nombre);
      irA(s.rol);
    } catch (e) {
      setError(e instanceof Error ? e.message : "No se pudo ingresar");
      setClave("");
    } finally {
      setEnviando(false);
    }
  };

  return (
    <div className="h-full overflow-auto">
      <div className="max-w-6xl mx-auto px-6 py-10">
        <div className="flex items-center gap-4">
          <img src="./viqu.svg" alt="" className="w-16 h-16" />
          <div>
            <h1 className="text-4xl font-bold tracking-tight">ViQu <span className="text-tx3 font-normal">· Vigía de Quebrada</span></h1>
            <p className="text-tx2 mt-1">Monitoreo hidrometeorológico y alerta temprana en quebradas de respuesta rápida.</p>
          </div>
          <button
            translate="no"
            onClick={() => fijarIdioma(idioma === "en" ? "es" : "en")}
            className="ml-auto flex items-center gap-2 rounded-md border border-borde px-3 py-1.5 text-sm text-tx2 hover:text-tx cursor-pointer"
          >
            <Languages size={16} />
            {idioma === "en" ? "Español" : "English"}
          </button>
        </div>
        <div className="grid md:grid-cols-3 gap-3 mt-8 text-sm">
          <Paso n="1" t="Campo" d="Sensores de nivel, lluvia, suelo y vibración transmiten por LoRa sobre Reticulum (RNS); el gateway tiene respaldo satelital Iridium." />
          <Paso n="2" t="Servidor Medallón" d="Local o en la nube: Bronce (crudo), Plata (validado) y Oro (tasas, ETA, modelo y alertas). Integra CEAZA, Open-Meteo y referencias DGA, DMC, PROMMRA y SENAPRED." />
          <Paso n="3" t="Visualizador" d="Esta aplicación: solo presenta lo que el servidor consolidó, con la edad de cada dato y su vía de transporte siempre a la vista." />
        </div>

        {!demo && (
          <>
            <h2 className="etiqueta mt-10 mb-3">Ingresar</h2>
            <form className="panel p-4 max-w-md grid gap-2" onSubmit={(e) => { e.preventDefault(); void entrar(); }}>
              <div className="text-sm text-tx2 flex items-center gap-2"><Lock size={14} /> Tu usuario define qué vistas ves.</div>
              <input value={usuario} onChange={(e) => setUsuario(e.target.value)} placeholder="Usuario" autoComplete="username"
                autoFocus={!usuario} className="bg-sup2 border border-borde rounded-md h-11 px-3" />
              <input value={clave} onChange={(e) => setClave(e.target.value)} placeholder="Clave" type="password"
                autoComplete="current-password" autoFocus={!!usuario} className="bg-sup2 border border-borde rounded-md h-11 px-3" />
              <Boton variante="primario" type="submit" disabled={enviando || !usuario.trim() || !clave}>
                {enviando ? "Ingresando…" : "Ingresar"}
              </Boton>
              {error && <div className="text-rojo text-sm">{error}</div>}
            </form>
          </>
        )}

        <h2 className="etiqueta mt-10 mb-3">{demo ? "Elige una vista (demo de feria)" : "Qué ve cada rol"}</h2>
        <div className="grid sm:grid-cols-2 xl:grid-cols-5 gap-3">
          {ROLES.map((r) => {
            const cuerpo = (
              <>
                <div className="etiqueta">{r.corto}</div>
                <div className="text-lg font-semibold mt-1">{r.nombre}</div>
                <div className="text-sm text-tx2 mt-2 flex-1">{r.pregunta}</div>
                <div className="flex flex-wrap gap-1 mt-3">
                  {vistasDelRol(r.id).map((v) => (
                    <span key={v} className="text-xs px-2 py-0.5 rounded-full bg-sup2 border border-borde text-tx2">{NOMBRE_VISTA[v]}</span>
                  ))}
                  {r.id === "tesista" && <span className="text-xs px-2 py-0.5 text-tx3">solo lectura</span>}
                </div>
              </>
            );
            return demo ? (
              <button key={r.id} onClick={() => entrar(r.id)}
                className="panel p-5 text-left hover:border-acento focus-visible:border-acento transition group cursor-pointer min-h-44 flex flex-col">
                {cuerpo}
                <div className="text-acento text-sm mt-3 inline-flex items-center gap-1 group-hover:gap-2 transition-all">Entrar <ArrowRight size={14} /></div>
              </button>
            ) : (
              <div key={r.id} className="panel p-5 min-h-44 flex flex-col">{cuerpo}</div>
            );
          })}
        </div>
        {demo && error && <div className="text-rojo text-sm mt-3">{error}</div>}

        <div className="mt-8 flex items-center gap-3 flex-wrap">
          {!demo && (
            <Boton onClick={() => { location.href = `${location.pathname}?demo#/demo`; }}>
              <Presentation size={16} /> Modo feria (escenarios grabados, sin servidor)
            </Boton>
          )}
          {ctx && <span className="text-xs text-tx3">Servidor {ctx.despliegue} · modo {ctx.modo} · TRL {ctx.trl} · {ctx.fase_texto}</span>}
        </div>
        <p className="text-xs text-tx3 mt-6 max-w-3xl">{ctx?.encuadre ?? "Apoyo a la decisión para el COGRID / SENAPRED. No es un sistema de alerta a la población ni emite órdenes de evacuación."}</p>
      </div>
    </div>
  );
}

function Paso({ n, t, d }: { n: string; t: string; d: string }) {
  return (
    <div className="panel p-4">
      <div className="flex items-center gap-2"><span className="num w-6 h-6 grid place-items-center rounded-full bg-acento text-fondo text-xs font-bold">{n}</span><b>{t}</b></div>
      <p className="text-tx2 mt-2">{d}</p>
    </div>
  );
}
