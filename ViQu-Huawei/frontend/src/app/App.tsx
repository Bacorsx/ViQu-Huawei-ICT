import { lazy, Suspense, useEffect } from "react";
import { BarraMando } from "@/features/command-bar/BarraMando";
import { Portada } from "@/features/Portada";
import { Vacio } from "@/components/base";
import { useUI } from "@/store/ui";
import { ProveedorDatos } from "./datos";
import { hayToken } from "@/services/api/apiFuente";
import { VISTAS, esDemo, irA, puedeVer, useRuta, vistasDe } from "./rutas";

const VistaJefatura = lazy(() => import("@/features/role-jefatura/VistaJefatura").then((m) => ({ default: m.VistaJefatura })));
const VistaCogrid = lazy(() => import("@/features/role-cogrid/VistaCogrid").then((m) => ({ default: m.VistaCogrid })));
const VistaCientifico = lazy(() => import("@/features/role-cientifico/VistaCientifico").then((m) => ({ default: m.VistaCientifico })));
const VistaAnalista = lazy(() => import("@/features/role-analista/VistaAnalista").then((m) => ({ default: m.VistaAnalista })));
const VistaTesista = lazy(() => import("@/features/role-tesista/VistaTesista").then((m) => ({ default: m.VistaTesista })));
const VistaGestion = lazy(() => import("@/features/gestion/VistaGestion").then((m) => ({ default: m.VistaGestion })));
const VistaDemo = lazy(() => import("@/features/demo/VistaDemo").then((m) => ({ default: m.VistaDemo })));
const Iniciador = lazy(() => import("@/features/iniciador/Iniciador").then((m) => ({ default: m.Iniciador })));
const VistaGateway = lazy(() => import("@/features/borde/PanelBorde").then((m) => ({ default: m.VistaGateway })));

const DEMO = esDemo();

export function App() {
  const ruta = useRuta();
  const { tema, rol } = useUI();
  useEffect(() => {
    document.documentElement.dataset.theme = tema === "claro" ? "light" : "dark";
  }, [tema]);
  useEffect(() => {
    const t = { inicio: "Inicio", jefatura: "Jefatura", cogrid: "COGRID", cientifico: "Científico", analista: "Analista", tesista: "Tesista", gestion: "Gestión", demo: "Feria", iniciador: "Iniciador", gateway: "Gateway" }[ruta];
    document.title = `${t} · ViQu`;
  }, [ruta]);
  // sesión vencida o revocada (401 del servidor): de vuelta a la portada
  useEffect(() => {
    const f = () => {
      useUI.getState().fijarRol(null);
      irA("inicio");
    };
    window.addEventListener("viqu:sesion-vencida", f);
    return () => window.removeEventListener("viqu:sesion-vencida", f);
  }, []);
  // rol guardado de una sesión anterior pero sin token (p. ej. se cerró y reabrió la ventana): de vuelta a la portada,
  // en vez de quedar en «Inicia sesión»
  useEffect(() => {
    if (!DEMO && useUI.getState().rol && !hayToken()) {
      useUI.getState().fijarRol(null);
      irA("inicio");
    }
  }, []);
  // cada rol entra solo a sus vistas (el tesista a todas); sin sesión, a ninguna (salvo en la demo)
  useEffect(() => {
    if (VISTAS.includes(ruta) && !puedeVer(rol, ruta)) irA(vistasDe(rol)[0] ?? "inicio");
  }, [rol, ruta]);

  if (ruta === "iniciador") {
    return <Suspense fallback={null}><Iniciador /></Suspense>;
  }
  if (ruta === "gateway") {           // pantalla de 7" del kit: sin barra de mando ni sesión (en el mismo equipo)
    return (
      <ProveedorDatos demo={DEMO}>
        <Suspense fallback={<Vacio titulo="Cargando…" />}><VistaGateway /></Suspense>
      </ProveedorDatos>
    );
  }
  return (
    <ProveedorDatos demo={DEMO}>
      <div className="h-full flex flex-col">
        {ruta !== "inicio" && <BarraMando ruta={ruta} />}
        <main className="flex-1 min-h-0">
          <Suspense fallback={<Vacio titulo="Cargando vista…" />}>
            {ruta === "inicio" && <Portada />}
            {ruta === "jefatura" && <VistaJefatura />}
            {ruta === "cogrid" && <VistaCogrid />}
            {ruta === "cientifico" && <VistaCientifico />}
            {ruta === "analista" && <VistaAnalista />}
            {ruta === "tesista" && <VistaTesista />}
            {ruta === "gestion" && <VistaGestion />}
            {ruta === "demo" && <VistaDemo />}
          </Suspense>
        </main>
      </div>
    </ProveedorDatos>
  );
}
