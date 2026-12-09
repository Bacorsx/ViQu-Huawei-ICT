// Traductor de toda la interfaz al inglés (jurado de Huawei ICT Competition).
//
// En vez de envolver cada texto de 31 componentes con t(), observa el DOM: cuando el idioma es "en" reemplaza los
// textos y los atributos visibles (title, aria-label, placeholder, alt) que estén en el diccionario EN o calcen con un
// patrón. Guarda el original de cada nodo para volver al español sin recargar. React no lee el DOM para comparar, así
// que un texto traducido se queda traducido hasta que React lo cambia; ese cambio vuelve a pasar por aquí.
//
// No toca: <script>, <style>, <code>, <pre>, <textarea>, <input> ni lo marcado con translate="no".
// Los gráficos (ECharts dibuja en canvas) se traducen en Grafico.tsx con traducirOpcion().
import { DATOS_EN, useIdioma } from "./idioma";
import { EN, FRAGMENTOS, PATRONES } from "./textos_en";

type Patron = { re: RegExp; en: string };

const DIC = new Map<string, string>(Object.entries({ ...EN, ...DATOS_EN }).map(([es, en]) => [normal(es), en]));

const PAT: Patron[] = PATRONES.map(([es, en]) => ({
  re: new RegExp(
    "^" + es.split(/(\{\}|\{n\})/).map((p) => (p === "{}" ? "(.*?)" : p === "{n}" ? "([\\d.,]+)" : escapar(p))).join("") + "$",
    "s",
  ),
  en,
}));

const FRAG = FRAGMENTOS.map(([re, en]) => ({ re, en }));

function normal(s: string) {
  return s.replace(/\s+/g, " ").trim();
}

function escapar(s: string) {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/** Traduce un texto completo; null si no se conoce. Conserva los espacios de los bordes. */
export function traducir(s: string): string | null {
  const clave = normal(s);
  if (!clave || !/[A-Za-zÁÉÍÓÚáéíóúñÑ¿¡]/.test(clave)) return null;
  let en = DIC.get(clave);
  if (en === undefined && /[.:]$/.test(clave)) {
    const sin = DIC.get(clave.slice(0, -1));
    if (sin !== undefined) en = sin + clave.slice(-1);
  }
  if (en === undefined) {
    for (const p of PAT) {
      const m = clave.match(p.re);
      if (m) {
        en = p.en.replace(/\{(\d)\}/g, (_, i) => {
          const v = m[Number(i)] ?? "";
          return traducir(v) ?? v;
        });
        break;
      }
    }
  }
  if (en === undefined) {
    let x = clave;
    for (const f of FRAG) x = x.replace(f.re, f.en);
    if (x !== clave) en = x;
  }
  if (en === undefined) return null;
  const ini = s.match(/^\s*/)![0];
  const fin = s.match(/\s*$/)![0];
  return ini + en + fin;
}

/** Traduce los textos de una opción de ECharts (nombres de series, ejes, títulos, leyendas). */
export function traducirOpcion<T>(o: T): T {
  if (useIdioma.getState().idioma !== "en") return o;
  const ir = (v: unknown): unknown => {
    if (typeof v === "string") return traducir(v) ?? v;
    if (Array.isArray(v)) return v.length && typeof v[0] === "number" ? v : v.map(ir);
    if (v && typeof v === "object" && Object.getPrototypeOf(v) === Object.prototype) {
      const r: Record<string, unknown> = {};
      for (const [k, x] of Object.entries(v)) r[k] = k === "color" || k === "fontFamily" || k === "type" ? x : ir(x);
      return r;
    }
    return v;
  };
  return ir(o) as T;
}

// ---- DOM ----------------------------------------------------------------------------------------------------------

const ATRIBUTOS = ["title", "aria-label", "placeholder", "alt"];
const SALTAR = new Set(["SCRIPT", "STYLE", "CODE", "PRE", "TEXTAREA", "INPUT", "NOSCRIPT"]);

/** Texto original (es) y el que pusimos (en) de cada nodo de texto. */
const textos = new WeakMap<Text, { es: string; en: string }>();
/** Atributos originales por elemento. */
const atributos = new WeakMap<Element, Map<string, { es: string; en: string }>>();
/** Nodos que tocamos, para volver al español. */
let tocados: WeakRef<Node>[] = [];

let observador: MutationObserver | null = null;
let obsTitulo: MutationObserver | null = null;
let tituloEs: string | null = null;

function anotar(n: Node) {
  tocados.push(new WeakRef(n));
  if (tocados.length > 20000) tocados = tocados.filter((r) => r.deref()?.isConnected);
}

function excluido(el: Element | null): boolean {
  for (let e = el; e; e = e.parentElement) {
    if (SALTAR.has(e.tagName) || e.getAttribute("translate") === "no") return true;
  }
  return false;
}

function texto(n: Text) {
  const actual = n.data;
  const prev = textos.get(n);
  if (prev && actual === prev.en) return; // ya traducido por nosotros
  if (excluido(n.parentElement)) return;
  const en = traducir(actual);
  if (en === null || en === actual) {
    if (prev) textos.delete(n);
    return;
  }
  textos.set(n, { es: actual, en });
  anotar(n);
  n.data = en;
}

function atributo(el: Element, a: string) {
  const v = el.getAttribute(a);
  if (v === null) return;
  let m = atributos.get(el);
  const prev = m?.get(a);
  if (prev && v === prev.en) return;
  const en = traducir(v);
  if (en === null || en === v) return;
  if (!m) {
    m = new Map();
    atributos.set(el, m);
    anotar(el);
  }
  m.set(a, { es: v, en });
  el.setAttribute(a, en);
}

function recorrer(raiz: Node) {
  if (raiz.nodeType === Node.TEXT_NODE) {
    texto(raiz as Text);
    return;
  }
  if (raiz.nodeType !== Node.ELEMENT_NODE) return;
  const el = raiz as Element;
  if (excluido(el)) return;
  for (const a of ATRIBUTOS) if (el.hasAttribute(a)) atributo(el, a);
  const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
  for (let n = w.nextNode(); n; n = w.nextNode()) {
    if (n.nodeType === Node.TEXT_NODE) texto(n as Text);
    else for (const a of ATRIBUTOS) if ((n as Element).hasAttribute(a)) atributo(n as Element, a);
  }
}

function titulo() {
  const t = document.title;
  const en = traducir(t);
  if (en !== null && en !== t) {
    tituloEs = t;
    document.title = en;
  }
}

function activar() {
  if (observador) return;
  recorrer(document.body);
  titulo();
  observador = new MutationObserver((cambios) => {
    for (const c of cambios) {
      if (c.type === "characterData") texto(c.target as Text);
      else if (c.type === "attributes" && c.attributeName) atributo(c.target as Element, c.attributeName);
      else c.addedNodes.forEach(recorrer);
    }
  });
  observador.observe(document.body, {
    subtree: true,
    childList: true,
    characterData: true,
    attributes: true,
    attributeFilter: ATRIBUTOS,
  });
  if (!obsTitulo) {
    obsTitulo = new MutationObserver(() => observador && titulo());
    obsTitulo.observe(document.querySelector("title") ?? document.head, { childList: true, characterData: true, subtree: true });
  }
}

function desactivar() {
  observador?.disconnect();
  observador = null;
  for (const r of tocados) {
    const n = r.deref();
    if (!n) continue;
    if (n.nodeType === Node.TEXT_NODE) {
      const t = n as Text;
      const p = textos.get(t);
      if (p && t.data === p.en) t.data = p.es;
      textos.delete(t);
    } else {
      const el = n as Element;
      atributos.get(el)?.forEach((p, a) => {
        if (el.getAttribute(a) === p.en) el.setAttribute(a, p.es);
      });
      atributos.delete(el);
    }
  }
  tocados = [];
  if (tituloEs !== null) document.title = tituloEs;
  tituloEs = null;
}

/** Arranca el traductor y lo enciende o apaga según el idioma elegido. */
export function iniciarTraductor() {
  const aplicar = (i: string) => {
    document.documentElement.lang = i === "en" ? "en" : "es";
    if (i === "en") activar();
    else desactivar();
  };
  aplicar(useIdioma.getState().idioma);
  useIdioma.subscribe((s, antes) => {
    if (s.idioma !== antes.idioma) aplicar(s.idioma);
  });
}
