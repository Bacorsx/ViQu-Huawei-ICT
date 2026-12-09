// Rutas por hash (#/cogrid): funcionan igual servidas por FastAPI, desde la ventana del iniciador (pywebview) o
// abriendo dist/index.html sin servidor (demo de feria).
import { useEffect, useState } from "react";
import type { Rol } from "@/types/dominio";

export type Ruta = "inicio" | Rol | "gestion" | "demo" | "iniciador" | "gateway";

export const ROLES: { id: Rol; corto: string; nombre: string; pregunta: string }[] = [
  { id: "jefatura", corto: "Jefatura", nombre: "Jefatura institucional",
    pregunta: "¿Hay que actuar? Estado, tasa de ascenso y tiempo de llegada a lo que importa." },
  { id: "cogrid", corto: "COGRID", nombre: "COGRID · coordinación",
    pregunta: "¿Dónde y cómo evoluciona? Mapa operativo, capas, línea de tiempo y protocolo." },
  { id: "cientifico", corto: "Científico", nombre: "Climatólogo / hidrólogo",
    pregunta: "¿Qué está pasando físicamente? Hidrogramas sincronizados, desfases y perfil." },
  { id: "analista", corto: "Analista", nombre: "Analista de datos",
    pregunta: "¿Se puede confiar en el dato? Fuentes, simulación en vivo, transporte, calidad y trazabilidad Medallón." },
  { id: "tesista", corto: "Tesista", nombre: "Tesista · cómo funciona por dentro",
    pregunta: "¿Qué hace cada parte? Camino del dato, red y equipos, trama y el Medallón por dentro, en vivo." },
];

// «gateway»: pantalla del gateway (7" del kit). No es una vista de rol: en el mismo equipo se ve sin sesión y desde
// otro equipo el servidor la pide (central/seguridad.py).
const VALIDAS: Ruta[] = ["inicio", "jefatura", "cogrid", "cientifico", "analista", "tesista", "gestion", "demo", "iniciador", "gateway"];
/** Vistas protegidas (requieren sesión). */
export const VISTAS: Ruta[] = ["jefatura", "cogrid", "cientifico", "analista", "tesista", "gestion"];

/** Vistas que ve cada rol. Debe coincidir con comun/usuarios.py → VISTAS_POR_ROL (lo revisa
 *  pruebas/test_permisos_roles.py). El tesista ve todas, en solo lectura. */
const MATRIZ: Record<Rol, Ruta[]> = {
  jefatura: ["jefatura", "cogrid", "gestion"],
  cogrid: ["cogrid", "jefatura"],
  cientifico: ["cientifico"],
  analista: ["analista"],
  tesista: VISTAS,
};

/** En la demo de feria (datos grabados, sin servidor) se ve todo. */
export function vistasDe(rol: Rol | null): Ruta[] {
  if (esDemo()) return VISTAS;
  return vistasDelRol(rol);
}

/** La matriz sin la excepción de la demo (para mostrar en la portada qué ve cada rol). */
export function vistasDelRol(rol: Rol | null): Ruta[] {
  return rol ? MATRIZ[rol] ?? [] : [];
}

export const NOMBRE_VISTA: Record<string, string> = {
  jefatura: "Jefatura", cogrid: "COGRID", cientifico: "Científico", analista: "Analista", tesista: "Tesista",
  gestion: "Gestión",
};

export function puedeVer(rol: Rol | null, ruta: Ruta): boolean {
  return !VISTAS.includes(ruta) || vistasDe(rol).includes(ruta);
}

export function rutaActual(): Ruta {
  const h = location.hash.replace(/^#\/?/, "").split("?")[0] as Ruta;
  return VALIDAS.includes(h) ? h : "inicio";
}

export function irA(r: Ruta) {
  location.hash = `#/${r === "inicio" ? "" : r}`;
}

export function useRuta(): Ruta {
  const [r, setR] = useState<Ruta>(rutaActual());
  useEffect(() => {
    const f = () => setR(rutaActual());
    window.addEventListener("hashchange", f);
    return () => window.removeEventListener("hashchange", f);
  }, []);
  return r;
}

/** ¿Arrancar con la fuente de demo (sin servidor)? Por la ruta #/demo o por ?demo en la URL. */
export function esDemo(): boolean {
  return rutaActual() === "demo" || new URLSearchParams(location.search).has("demo") || location.protocol === "file:";
}
