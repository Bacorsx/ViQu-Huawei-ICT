// Mapa 2D vectorial de la quebrada (MapLibre GL). La geometría llega una vez (/capas); el estado se aplica con
// setFeatureState / setPaintProperty en cada ciclo, sin recrear el mapa ni perder la vista del usuario.
// Ningún color se decide aquí por reglas propias: la severidad viene del servidor y cada bajada/tramo trae del
// servidor la estación que la gobierna (node_id).
import maplibregl, { type ExpressionSpecification, type GeoJSONSource, type StyleSpecification } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import bbox from "@turf/bbox";
import { useEffect, useMemo, useRef } from "react";
import { useCapas, useEstado, useFuente, usePerfil } from "@/app/datos";
import { SEV, edadTexto } from "@/components/base";
import { useUI, type CapaMapa } from "@/store/ui";
import type { Capas, Estado, Severidad } from "@/types/dominio";

const TERRARIUM = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png";
// Mapa base gris de Esri (sin clave). Sin Internet queda el sombreado propio del relieve (geo/sombra.png).
const BASE = (claro: boolean) =>
  [`https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/${claro ? "World_Light_Gray_Base" : "World_Dark_Gray_Base"}/MapServer/tile/{z}/{y}/{x}`];

const css = (v: string) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
const colSev = (s: Severidad) => css(SEV[s].color.slice(4, -1));

// Capas de MapLibre que controla cada interruptor del panel
const GRUPOS: Record<CapaMapa, string[]> = {
  relieve: ["sombra", "relieve"],
  pendiente: [],
  cuencas: ["cuencas-relleno", "cuencas-borde"],
  subcuencas: ["subcuencas-borde"],
  rio: ["rio"],
  bajadas: ["bajadas"],
  cauce: ["cauce-halo", "tramos"],
  enlaces: ["enlaces"],
  ceaza: ["ceaza"],
  impacto: ["impacto"],
  estaciones: ["est-anillo", "est-punto", "frente"],
};

function estilo(claro: boolean): StyleSpecification {
  return {
    version: 8,
    sources: {
      base: { type: "raster", tiles: BASE(claro), tileSize: 256, maxzoom: 16,
              attribution: "Base: Esri, HERE, Garmin, © OpenStreetMap" },
      dem: { type: "raster-dem", tiles: [TERRARIUM], tileSize: 256, encoding: "terrarium", maxzoom: 13,
             attribution: "Terreno: Mapzen/AWS" },
    },
    layers: [
      { id: "fondo", type: "background", paint: { "background-color": css("--fondo") } },
      { id: "base", type: "raster", source: "base", paint: { "raster-opacity": claro ? 0.5 : 0.75, "raster-saturation": claro ? -0.4 : 0 } },
      { id: "relieve", type: "hillshade", source: "dem",
        paint: { "hillshade-exaggeration": 0.55, "hillshade-shadow-color": claro ? "#475569" : "#000000",
                 "hillshade-highlight-color": claro ? "#e3e9f0" : "#5b6b85", "hillshade-accent-color": "#0b1220" } },
    ],
  };
}

function colorPorNodo(e: Estado | undefined, defecto: string): ExpressionSpecification | string {
  if (!e || !e.estaciones.length) return defecto;
  const pares = e.estaciones.flatMap((l) => [l.node_id, colSev(l.severidad)]);
  return ["match", ["get", "node_id"], ...pares, defecto] as unknown as ExpressionSpecification;
}

export function Mapa({ alto = "100%", compacto = false }: { alto?: number | string; compacto?: boolean }) {
  const div = useRef<HTMLDivElement>(null);
  const mapa = useRef<maplibregl.Map | null>(null);
  const listo = useRef(false);
  const fuente = useFuente();
  const { quebrada, capas: visibles, tema, elegirEstacion, resaltarKm } = useUI();
  const { data: capas } = useCapas(quebrada);
  const { data: estado } = useEstado();
  const { data: perfil } = usePerfil(quebrada);
  const estadoRef = useRef<Estado | undefined>(estado);
  estadoRef.current = estado;

  const sombraUrl = useMemo(
    () => (capas?.sombra ? (fuente.tipo === "demo" ? "./geo/sombra.png" : capas.sombra.url.replace(/^\//, "./")) : null),
    [capas, fuente.tipo],
  );

  // crear el mapa (una vez por quebrada y tema)
  useEffect(() => {
    if (!div.current || !capas) return;
    const claro = tema === "claro";
    const m = new maplibregl.Map({
      container: div.current, style: estilo(claro), attributionControl: { compact: true },
      bounds: bbox(capas.capas.cuencas.features.find((f) => f.properties?.principal) ?? capas.capas.cauce) as [number, number, number, number],
      fitBoundsOptions: { padding: compacto ? 20 : 48 }, maxPitch: 0, dragRotate: false,
    });
    mapa.current = m;
    m.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    m.addControl(new maplibregl.ScaleControl({ unit: "metric" }), "bottom-left");
    m.on("load", () => {
      agregarCapas(m, capas, sombraUrl, claro);
      listo.current = true;
      aplicarVisibilidad(m, useUI.getState().capas);
      if (estadoRef.current) aplicarEstado(m, estadoRef.current);
    });
    m.on("error", () => { /* teselas externas sin red: queda el sombreado propio */ });
    const clic = (ev: maplibregl.MapLayerMouseEvent) => {
      const f = ev.features?.[0];
      if (f?.properties?.id != null && f.properties.rol === "sensor") elegirEstacion(Number(f.properties.id));
    };
    m.on("click", "est-punto", clic);
    for (const capa of ["est-punto", "impacto", "ceaza"]) {
      m.on("mouseenter", capa, () => (m.getCanvas().style.cursor = "pointer"));
      m.on("mouseleave", capa, () => (m.getCanvas().style.cursor = ""));
    }
    const pop = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 10, maxWidth: "280px" });
    const mostrar = (ev: maplibregl.MapLayerMouseEvent) => {
      const p = ev.features?.[0]?.properties;
      if (!p) return;
      const linea = p.tipo
        ? `<div style="font-weight:600">${p.nombre}</div><div style="color:var(--texto-2);font-size:12px">${p.tipo} · km ${p.km_desembocadura} · ${p.distancia_cauce_m} m del cauce</div><div style="color:var(--texto-3);font-size:11px">${p.fuente}</div>`
        : `<div style="font-weight:600">${p.nombre}</div><div style="color:var(--texto-2);font-size:12px">CEAZA-Met ${p.codigo} · ${p.cota_m ?? "—"} m</div>`;
      pop.setLngLat(ev.lngLat).setHTML(linea).addTo(m);
    };
    for (const capa of ["impacto", "ceaza"]) {
      m.on("mousemove", capa, mostrar);
      m.on("mouseleave", capa, () => pop.remove());
    }
    // vista previa al pasar el mouse por una estación: lo esencial; el clic abre el detalle completo
    const previa = (ev: maplibregl.MapLayerMouseEvent) => {
      const f = ev.features?.[0];
      const p = f?.properties;
      if (!f || !p) return;
      const coord = (f.geometry as GeoJSON.Point).coordinates as [number, number];
      pop.setLngLat(coord).setHTML(htmlPrevia(p, estadoRef.current)).addTo(m);
    };
    m.on("mousemove", "est-punto", previa);
    m.on("mouseleave", "est-punto", () => pop.remove());
    return () => {
      listo.current = false;
      m.remove();
      mapa.current = null;
    };
  }, [capas, tema, sombraUrl, compacto, elegirEstacion]);

  // visibilidad de capas
  useEffect(() => {
    if (mapa.current && listo.current) aplicarVisibilidad(mapa.current, visibles);
  }, [visibles]);

  // estado en vivo → colores (sin recrear nada)
  useEffect(() => {
    const m = mapa.current;
    if (m && estado && listo.current) aplicarEstado(m, estado);
  }, [estado]);

  // frente de la onda (posición estimada por el servidor) y resaltado desde el perfil
  useEffect(() => {
    const m = mapa.current;
    if (!m || !capas) return;
    const pts = capas.capas.cauce.features[0]?.geometry;
    const coords = pts && pts.type === "LineString" ? pts.coordinates : [];
    const largo = Number(capas.capas.cauce.features[0]?.properties?.largo_km ?? 0);
    const en = (km: number | null | undefined) => {
      if (km == null || !coords.length || !largo) return null;
      const i = Math.round((km / largo) * (coords.length - 1));
      return coords[Math.max(0, Math.min(coords.length - 1, i))];
    };
    const fijar = () => {
      const src = m.getSource("frente") as GeoJSONSource | undefined;
      if (!src) return;
      const feats: GeoJSON.Feature[] = [];
      const f = en(perfil?.frente_km);
      if (f) feats.push({ type: "Feature", geometry: { type: "Point", coordinates: f }, properties: { tipo: "frente" } });
      const r = en(resaltarKm);
      if (r) feats.push({ type: "Feature", geometry: { type: "Point", coordinates: r }, properties: { tipo: "cursor" } });
      src.setData({ type: "FeatureCollection", features: feats });
    };
    if (listo.current) fijar();
    else m.once("load", fijar);
  }, [perfil?.frente_km, resaltarKm, capas]);

  return <div ref={div} style={{ height: alto, width: "100%" }} className="rounded-[inherit] overflow-hidden" />;
}

const ROL_EQUIPO: Record<string, string> = { sensor: "Sensor", repetidor: "Repetidor", gateway: "Gateway", servidor: "Servidor" };
const TRONCAL_TXT: Record<string, string> = { internet: "Internet", iridium: "Iridium", sin_enlace: "Sin enlace" };

const fmt = (v: number | null | undefined, dec = 1) =>
  v == null ? "—" : v.toLocaleString("es-CL", { minimumFractionDigits: dec, maximumFractionDigits: dec });

/** Tarjeta pequeña de la vista previa (HTML para el Popup de MapLibre). */
function htmlPrevia(p: Record<string, unknown>, estado: Estado | undefined): string {
  const nombre = String(p.nombre ?? p.codigo ?? "");
  const rol = String(p.rol ?? "");
  const cab = `<div style="font-size:11px;color:var(--texto-3);letter-spacing:.04em">${p.codigo ?? ""} · ${(ROL_EQUIPO[rol] ?? rol).toUpperCase()}</div>
    <div style="font-weight:600;margin:1px 0 6px">${nombre}</div>`;
  if (rol !== "sensor") {
    const extra = rol === "gateway" && estado
      ? `<div style="font-size:12px;color:var(--texto-2)">Troncal: <b>${TRONCAL_TXT[estado.troncal] ?? estado.troncal}</b></div>` : "";
    return `${cab}${extra}`;
  }
  const l = estado?.estaciones.find((x) => x.node_id === Number(p.id));
  if (!l) return `${cab}<div style="font-size:12px;color:var(--texto-3)">Sin dato todavía</div>`;
  const sev = SEV[l.severidad];
  const celda = (et: string, v: string, u: string) =>
    `<div><div style="font-size:10px;color:var(--texto-3);text-transform:uppercase">${et}</div>
      <div style="font-variant-numeric:tabular-nums;font-weight:600">${v}<span style="font-size:10px;color:var(--texto-3);font-weight:400"> ${u}</span></div></div>`;
  return `${cab}
    <div style="display:flex;align-items:center;gap:6px;margin-bottom:6px">
      <span style="display:inline-block;padding:1px 8px;border-radius:999px;border:1px solid ${sev.color};color:${sev.color};font-size:11px;font-weight:600">${sev.texto}</span>
      <span style="font-size:11px;color:var(--texto-3)">${edadTexto(l.frescura.edad_s)}</span>
    </div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:4px 14px;${l.frescura.vieja ? "opacity:.55" : ""}">
      ${celda("Nivel", fmt(l.nivel_cm), "cm")}${celda("Δh/Δt", fmt(l.tasa_cm_min, 2), "cm/min")}
      ${celda("Lluvia 1 h", fmt(l.lluvia_1h_mm), "mm")}${celda("Saturación", fmt(l.saturacion_pct, 0), "%")}
    </div>
    <div style="font-size:10px;color:var(--texto-3);margin-top:6px">Clic para ver el detalle</div>`;
}

function aplicarEstado(m: maplibregl.Map, estado: Estado) {
  if (!m.getLayer("tramos")) return;
  const gris = css("--gris");
  m.setPaintProperty("tramos", "line-color", colorPorNodo(estado, gris));
  m.setPaintProperty("bajadas", "line-color", colorPorNodo(estado, css("--agua")));
  for (const l of estado.estaciones) {
    const roja = l.prevision.some((p) => p.alerta_roja);
    m.setFeatureState({ source: "estaciones", id: l.node_id },
      { color: colSev(l.severidad), anillo: roja ? css("--rojo") : colSev(l.severidad), viejo: l.frescura.vieja });
  }
  const q = estado.quebradas[0];
  m.setPaintProperty("cuencas-relleno", "fill-color",
    ["case", ["boolean", ["get", "principal"], false], q ? colSev(q.severidad) : gris, "rgba(0,0,0,0)"]);
}

function aplicarVisibilidad(m: maplibregl.Map, v: Record<CapaMapa, boolean>) {
  (Object.keys(GRUPOS) as CapaMapa[]).forEach((g) =>
    GRUPOS[g].forEach((id) => m.getLayer(id) && m.setLayoutProperty(id, "visibility", v[g] ? "visible" : "none")),
  );
}

function agregarCapas(m: maplibregl.Map, c: Capas, sombra: string | null, claro: boolean) {
  const agua = css("--agua");
  const tx = css("--texto");
  const halo = css("--fondo");
  if (sombra && c.sombra?.limites) {
    const [o, s, e, n] = c.sombra.limites;
    m.addSource("sombra", { type: "image", url: sombra, coordinates: [[o, n], [e, n], [e, s], [o, s]] });
    m.addLayer({ id: "sombra", type: "raster", source: "sombra", paint: { "raster-opacity": claro ? 0.25 : 0.35 } }, "relieve");
  }
  for (const [k, d] of Object.entries(c.capas)) m.addSource(k, { type: "geojson", data: d, promoteId: k === "estaciones" ? "id" : undefined });
  m.addSource("frente", { type: "geojson", data: { type: "FeatureCollection", features: [] } });

  m.addLayer({ id: "cuencas-relleno", type: "fill", source: "cuencas", paint: { "fill-color": "rgba(0,0,0,0)", "fill-opacity": 0.08 } });
  m.addLayer({ id: "cuencas-borde", type: "line", source: "cuencas",
    paint: { "line-color": ["case", ["boolean", ["get", "principal"], false], css("--acento"), css("--borde-fuerte")],
             "line-width": ["case", ["boolean", ["get", "principal"], false], 1.6, 0.8], "line-dasharray": [3, 2] } });
  m.addLayer({ id: "subcuencas-borde", type: "line", source: "subcuencas",
    paint: { "line-color": css("--texto-3"), "line-width": 1, "line-dasharray": [1, 2] } });
  m.addLayer({ id: "rio", type: "line", source: "rio", paint: { "line-color": agua, "line-width": 2.2, "line-opacity": 0.55 } });
  // bajadas de cerro: ancho según el orden de Strahler, color de calor según la estación aguas abajo
  m.addLayer({ id: "bajadas", type: "line", source: "bajadas", layout: { "line-cap": "round" },
    paint: { "line-color": agua,
             "line-width": ["interpolate", ["linear"], ["get", "orden"], 1, 0.5, 2, 0.9, 3, 1.5, 4, 2.2, 5, 3],
             "line-opacity": ["interpolate", ["linear"], ["get", "orden"], 1, 0.45, 3, 0.75, 5, 0.9] } });
  m.addLayer({ id: "cauce-halo", type: "line", source: "cauce", layout: { "line-cap": "round" },
    paint: { "line-color": agua, "line-width": 9, "line-opacity": 0.18, "line-blur": 3 } });
  m.addLayer({ id: "tramos", type: "line", source: "tramos", layout: { "line-cap": "round", "line-join": "round" },
    paint: { "line-color": css("--gris"), "line-width": 4 } });
  m.addLayer({ id: "enlaces", type: "line", source: "enlaces",
    paint: { "line-color": ["case", ["<", ["get", "margen_db"], 10], css("--rojo"), ["<", ["get", "margen_db"], 20], css("--amarillo"), css("--acento-2")],
             "line-width": 1.4, "line-dasharray": ["case", ["get", "usado"], ["literal", [1]], ["literal", [2, 2]]] as unknown as number[], "line-opacity": 0.85 } });
  m.addLayer({ id: "ceaza", type: "circle", source: "ceaza",
    paint: { "circle-radius": 4, "circle-color": css("--superficie"), "circle-stroke-color": css("--acento-2"), "circle-stroke-width": 1.5 } });
  const colImp: ExpressionSpecification = ["match", ["get", "tipo"],
    "poblado", "#e2e8f0", "vado", "#fb923c", "puente", "#fbbf24", "camino", "#94a3b8", "industria", "#c084fc",
    "bocatoma", "#38bdf8", "infraestructura", "#f472b6", "#94a3b8"] as unknown as ExpressionSpecification;
  m.addLayer({ id: "impacto", type: "circle", source: "impacto",
    paint: { "circle-radius": ["match", ["get", "tipo"], "poblado", 5, 3.5], "circle-color": colImp,
             "circle-stroke-color": halo, "circle-stroke-width": 1.2, "circle-opacity": 0.95 } });
  // estaciones: anillo = estado previsto (rojo si el modelo prevé alerta roja), centro = estado observado
  m.addLayer({ id: "est-anillo", type: "circle", source: "estaciones", filter: ["==", ["get", "rol"], "sensor"],
    paint: { "circle-radius": 15, "circle-color": "rgba(0,0,0,0)", "circle-stroke-width": 3,
             "circle-stroke-color": ["coalesce", ["feature-state", "anillo"], css("--gris")],
             "circle-stroke-opacity": ["case", ["boolean", ["feature-state", "viejo"], false], 0.35, 0.9] } });
  m.addLayer({ id: "est-punto", type: "circle", source: "estaciones",
    paint: { "circle-radius": ["match", ["get", "rol"], "sensor", 9, "gateway", 7, "servidor", 6, 5],
             "circle-color": ["match", ["get", "rol"], "sensor", ["coalesce", ["feature-state", "color"], css("--gris")],
                              "gateway", css("--acento"), "servidor", css("--texto-2"), css("--acento-2")],
             "circle-stroke-color": halo, "circle-stroke-width": 2,
             "circle-opacity": ["case", ["boolean", ["feature-state", "viejo"], false], 0.45, 1] } });
  // etiquetas de las estaciones como marcadores HTML (no dependen de fuentes remotas: sirven sin Internet)
  for (const f of c.capas.estaciones.features) {
    const p = f.properties as { codigo: string; rol: string };
    if (f.geometry.type !== "Point") continue;
    const el = document.createElement("div");
    el.textContent = p.codigo;
    el.style.cssText = `font:700 12px Consolas,monospace;color:${tx};text-shadow:0 0 3px ${halo},0 0 3px ${halo},0 0 2px ${halo};` +
      `pointer-events:none;margin-top:${p.rol === "sensor" ? 34 : 26}px`;
    new maplibregl.Marker({ element: el }).setLngLat(f.geometry.coordinates as [number, number]).addTo(m);
  }
  m.addLayer({ id: "frente", type: "circle", source: "frente",
    paint: { "circle-radius": ["match", ["get", "tipo"], "frente", 10, 6],
             "circle-color": ["match", ["get", "tipo"], "frente", css("--rojo"), css("--acento")],
             "circle-opacity": 0.85, "circle-stroke-color": "#fff", "circle-stroke-width": 2 } });
}
