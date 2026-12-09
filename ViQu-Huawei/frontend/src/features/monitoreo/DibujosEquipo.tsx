// Dibujos de cada equipo, como en prototipo_crea (visualizacion/equipos.py): cómo está montado, por qué bus se conecta
// cada pieza a la placa y lo que mide en este momento. Son esquemas, no planos de obra. Usan los tokens del tema
// (claro y oscuro). Un equipo desconectado se atenúa; una falla provocada se marca en rojo. El agua del cauce sube
// con el nivel real del simulador y la lluvia cae según los mm/h del momento.
import type { ReactNode } from "react";
import type { NodoVivo, Vivo } from "./tipos";

type Clase = "t" | "s" | "v";
function T({ x, y, c = "s", a = "start", rojo, children }: { x: number; y: number; c?: Clase; a?: "start" | "middle" | "end"; rojo?: boolean; children: ReactNode }) {
  return <text className={c} x={x} y={y} textAnchor={a} style={rojo ? { fill: "var(--rojo)" } : undefined}>{children}</text>;
}

function Ondas({ x, y, token = "acento" }: { x: number; y: number; token?: string }) {
  return (
    <g className="ondas">
      {[0, 1, 2].map((k) => (
        <path key={k} d={`M${x + 8 * k},${y - 6 * k} q${6 + 4 * k},${6 + 6 * k} 0,${12 + 12 * k}`}
          style={{ stroke: `var(--${token})`, fill: "none", strokeWidth: 1.6, opacity: 1 - 0.25 * k, animationDelay: `${k * 0.25}s` }} />
      ))}
    </g>
  );
}

function Svg({ w, h, etiqueta, children }: { w: number; h: number; etiqueta: string; children: ReactNode }) {
  return <svg className="equipo-dibujo" viewBox={`0 0 ${w} ${h}`} role="img" aria-label={etiqueta} width="100%">{children}</svg>;
}

const f1 = (v: number | null | undefined, d = 0) => (v == null ? "—" : v.toLocaleString("es-CL", { maximumFractionDigits: d, minimumFractionDigits: d }));

/** Gotas que caen sobre el terreno; cuántas, según la intensidad (mm/h). */
function Lluvia({ mm_h, ancho }: { mm_h: number; ancho: number }) {
  const n = mm_h <= 0.05 ? 0 : Math.min(40, Math.round(4 + mm_h * 2.2));
  return (
    <g aria-hidden>
      {Array.from({ length: n }, (_, k) => {
        const x = ((k * 97) % ancho) + 6;
        return <line key={k} className="gota" x1={x} y1={0} x2={x - 3} y2={10}
          style={{ animationDelay: `${((k * 37) % 100) / 100}s`, animationDuration: `${0.7 + ((k * 13) % 5) / 10}s` }} />;
      })}
    </g>
  );
}

export function DibujoSensor({ n }: { n: Partial<NodoVivo> }) {
  const r = n.real;
  const u = n.ultimo;
  const altura = n.config?.altura_sensor_cm ?? 250;
  const nivel = r?.nivel_cm ?? 0;
  const falla = !!n.falla_radar;
  const cortado = !!n.cable_cortado;
  const [fondo, bi, bd] = [330, 450, 690];
  const agua = Math.max(2, (Math.min(nivel, altura) / altura) * 150);
  const sup = fondo - agua;
  const anchoSup = bd - bi + 2 * agua * 0.55;
  const tokRadar = falla ? "rojo" : "acento";
  const buses: [string, string, number, number][] = [
    ["M356,170 C440,170 470,120 528,112", "UART", 455, 148], ["M300,200 C250,200 210,207 184,207", "interrupción", 196, 236],
    ["M300,222 C220,236 130,240 106,262", "ADC", 150, 258], ["M328,228 L330,336", "I2C", 336, 286],
    ["M356,214 C420,230 430,262 450,262", "GPIO", 420, 252]];
  return (
    <Svg w={820} h={380} etiqueta={`Esquema del ${n.nombre ?? "nodo sensor"}`}>
      <Lluvia mm_h={r?.lluvia_mm_h ?? 0} ancho={810} />
      <path d={`M0,250 L300,250 L${bi},${fondo} L${bd},${fondo} L760,240 L820,240 L820,380 L0,380 Z`} style={{ fill: "var(--tierra)", opacity: 0.22 }} />
      <path d={`M0,250 L300,250 L${bi},${fondo} L${bd},${fondo} L760,240 L820,240`} className="linea" />
      <path className="agua" d={`M${(bi - agua * 0.55).toFixed(0)},${sup.toFixed(0)} L${(bi - agua * 0.55 + anchoSup).toFixed(0)},${sup.toFixed(0)} L${bd},${fondo} L${bi},${fondo} Z`}
        style={{ fill: "var(--agua)", opacity: 0.45 }} />
      <T x={570} y={Math.min(sup + 18, fondo - 4)} c="v" a="middle">agua: {f1(nivel)} cm</T>
      <T x={570} y={372} a="middle">lecho de la quebrada</T>
      <g className={n.apagado ? "equipo off" : "equipo"}>
        <line x1={360} y1={250} x2={360} y2={70} style={{ stroke: "var(--texto)", strokeWidth: 5 }} />
        <line x1={360} y1={96} x2={560} y2={96} style={{ stroke: "var(--texto)", strokeWidth: 4 }} />
        <path d="M322,66 L396,66 L408,48 L334,48 Z" style={{ fill: "var(--acento)", opacity: 0.75 }} />
        <T x={415} y={52}>panel solar</T>
        <line x1={372} y1={48} x2={372} y2={14} style={{ stroke: "var(--texto)", strokeWidth: 2 }} />
        {!n.apagado && <Ondas x={380} y={20} />}
        <T x={410} y={18}>LoRa 915 MHz · Reticulum → gateway o repetidor</T>
        <rect x={300} y={150} width={56} height={78} rx={6} className="caja" />
        <T x={328} y={172} a="middle">caja</T><T x={328} y={186} a="middle">IP67</T>
        <T x={14} y={96} c="t">En la caja: T-Beam Supreme (ESP32-S3 + LoRa)</T>
        <T x={14} y={112}>powerTimer RV-3028 (reposo ~50 nA)</T>
        <T x={14} y={128}>batería LiFePO4 6 Ah</T>
        <T x={14} y={144} c="v">batería {u?.bateria_mv ?? "—"} mV · {n.soc != null ? Math.round(n.soc * 100) : "—"} %</T>
        <rect x={528} y={100} width={38} height={18} rx={3} style={{ fill: "var(--superficie-2)", stroke: `var(--${tokRadar})`, strokeWidth: 2 }} />
        <line x1={547} y1={118} x2={547} y2={sup - 2} className="haz" style={{ stroke: `var(--${tokRadar})` }} />
        <T x={575} y={108} c="t" rojo={falla}>radar HLK-LD2413 (nivel){falla ? " · FALLA: ecos falsos" : ""}</T>
        <T x={575} y={122}>respaldo: ultrasónico JSN-SR04T</T>
        <T x={575} y={136}>DS18B20: corrige el radar por temperatura</T>
        <T x={575} y={152} c="v">aire {r?.temp_c != null ? f1(r.temp_c, 1) : "—"} °C</T>
        <rect x={156} y={196} width={28} height={22} rx={2} className="caja" />
        <line x1={170} y1={218} x2={170} y2={250} style={{ stroke: "var(--texto)", strokeWidth: 2 }} />
        <T x={170} y={172} a="middle">pluviómetro (0,2 mm/pulso)</T>
        <T x={170} y={188} c="v" a="middle">{f1(r?.lluvia_mm_h, 1)} mm/h</T>
        <rect x={96} y={262} width={10} height={34} style={{ fill: "var(--acento-2)", opacity: 0.85 }} />
        <T x={30} y={318}>humedad del suelo (SEN0193): {f1(r?.humedad_pct)} %</T>
        <circle cx={330} cy={345} r={9} className={(r?.vib_um_s ?? 0) > 40 ? "caja vibra" : "caja"} />
        <T x={345} y={362}>geófono SM-24 + ADS1115: {f1(r?.vib_um_s)} µm/s</T>
        <line x1={bi - 30} y1={262} x2={bd + 40} y2={262}
          style={{ stroke: `var(--${cortado ? "rojo" : "amarillo"})`, strokeWidth: 2.2, strokeDasharray: cortado ? "10 8" : undefined }} />
        <T x={(bi + bd) / 2} y={254} c={cortado ? "t" : "s"} a="middle" rojo={cortado}>cable de ruptura{cortado ? " · CORTADO" : ""}</T>
        {buses.map(([d, e, x, y]) => <g key={e}><path d={d} className="bus" /><T x={x} y={y}>{e}</T></g>)}
      </g>
      {n.apagado && <T x={410} y={210} c="t" a="middle" rojo>EQUIPO DESCONECTADO</T>}
    </Svg>
  );
}

export function DibujoRepetidor({ n }: { n: Partial<NodoVivo> }) {
  const u = n.ultimo;
  return (
    <Svg w={820} h={300} etiqueta="Esquema del repetidor">
      <path d="M0,300 L260,140 L330,110 L420,150 L820,300 Z" style={{ fill: "var(--tierra)", opacity: 0.22 }} />
      <path d="M0,300 L260,140 L330,110 L420,150 L820,300" className="linea" />
      <T x={330} y={290} a="middle">Cumbre con vista a las quebradas y al gateway</T>
      <g className={n.apagado ? "equipo off" : "equipo"}>
        <line x1={330} y1={112} x2={330} y2={30} style={{ stroke: "var(--texto)", strokeWidth: 5 }} />
        <path d="M296,64 L368,64 L380,46 L308,46 Z" style={{ fill: "var(--acento)", opacity: 0.75 }} />
        <line x1={342} y1={30} x2={342} y2={6} style={{ stroke: "var(--texto)", strokeWidth: 2 }} />
        {!n.apagado && <Ondas x={350} y={12} token="sim" />}
        <rect x={350} y={72} width={52} height={40} rx={5} className="caja" />
        <T x={410} y={66} c="t">T-Beam Supreme · nodo de transporte Reticulum</T>
        <T x={410} y={80}>reenvía las tramas cifradas sin poder leerlas</T>
        <T x={410} y={94}>escucha siempre · latido cada 15 min</T>
        <T x={410} y={108} c="v">LiFePO4 12 Ah · batería {u?.bateria_mv ?? "—"} mV · {n.soc != null ? Math.round(n.soc * 100) : "—"} %</T>
        <path d="M40,250 C120,210 220,150 300,112" className="bus flujo" /><T x={40} y={270}>← tramas de los sensores (LoRa)</T>
        <path d="M380,114 C470,190 640,220 790,236" className="bus flujo" /><T x={790} y={256} a="end">→ gateway (LoRa)</T>
      </g>
      {n.apagado && <T x={410} y={180} c="t" a="middle" rojo>EQUIPO DESCONECTADO</T>}
    </Svg>
  );
}

export function DibujoGateway({ v }: { v: Pick<Vivo, "gateway" | "enlace"> }) {
  const g = v.gateway ?? {};
  const c = v.enlace ?? {};
  const corte = !!c.sin_enlace;
  return (
    <Svg w={820} h={330} etiqueta="Esquema del gateway">
      <rect x={40} y={110} width={330} height={170} className="caja" />
      <path d="M30,110 L205,60 L380,110 Z" style={{ fill: "var(--superficie-3)", stroke: "var(--texto)", strokeWidth: 2 }} />
      <T x={205} y={300} a="middle">Caseta del gateway edge, con panel solar</T>
      <line x1={300} y1={78} x2={300} y2={34} style={{ stroke: "var(--texto)", strokeWidth: 2 }} />
      <Ondas x={308} y={40} token="sim" />
      <T x={320} y={30}>RNode (T-Beam) en el mástil ← LoRa de sensores y repetidores</T>
      <rect x={90} y={170} width={120} height={70} rx={4} style={{ fill: "var(--superficie-3)", stroke: "var(--texto)", strokeWidth: 1.6 }} />
      <T x={150} y={200} c="t" a="middle">mini-PC</T><T x={150} y={216} a="middle">gateway edge</T>
      <path d="M300,80 C300,140 240,170 210,190" className="bus" /><T x={250} y={150}>USB</T>
      <T x={392} y={150} c="t">1 · verifica cada trama: MAC (HMAC) y seq</T>
      <T x={392} y={168} c="t">2 · Kalman + reglas → semáforo en &lt; 1 ms, sin Internet</T>
      <T x={392} y={186} c="t">3 · registro firmado de alertas (HMAC encadenado)</T>
      <T x={392} y={204} c="t">4 · Bronce local (Parquet) y cola hacia la central</T>
      <T x={392} y={226} c="v">aceptadas {g.recibidos ?? 0} · perdidas en el aire {g.perdidas_en_el_aire ?? 0} · rechazadas {g.rechazados ?? 0}</T>
      <path d="M210,230 C320,300 560,300 700,262" className={corte ? "" : "flujo"}
        style={{ stroke: `var(--${corte ? "rojo" : "amarillo"})`, strokeWidth: 2, fill: "none", strokeDasharray: "7 5" }} />
      <rect x={700} y={232} width={100} height={52} rx={6} className="caja" />
      <T x={750} y={254} c="t" a="middle">central</T><T x={750} y={270} a="middle">(ViQu)</T>
      <T x={560} y={314} a="middle" rojo={corte}>{corte ? "enlace CORTADO: guarda todo en la cola" : "HTTPS con mTLS · almacenar y reenviar"} · en cola {c.pendientes ?? 0}</T>
    </Svg>
  );
}

export function DibujoCentral({ c }: { c: Vivo["central"] }) {
  const etapas: [string, string, string][] = [["Bronce", "cada trama tal como llegó", "tierra"], ["Plata", "válidas, sin duplicados, Kalman", "gris"],
    ["Oro", "serie de 5 min con semáforo", "amarillo"], ["Modelo", "nivel a 15–120 min + SHAP", "rojo"], ["ViQu", "vistas por rol", "acento"]];
  return (
    <Svg w={830} h={175} etiqueta="Esquema de la central">
      <rect x={20} y={30} width={150} height={110} rx={8} className="caja" />
      <T x={95} y={70} c="t" a="middle">API HTTPS (mTLS)</T><T x={95} y={88} a="middle">recibe la cola</T><T x={95} y={104} a="middle">del gateway</T>
      {etapas.map(([nombre, que, tok], k) => {
        const x = 200 + 124 * k;
        const partes = que.length > 18 ? [que.slice(0, que.lastIndexOf(" ", 18)), que.slice(que.lastIndexOf(" ", 18) + 1)] : [que];
        return (
          <g key={nombre}>
            <line x1={x - 28} y1={85} x2={x - 4} y2={85} className="linea flujo" />
            <rect x={x} y={45} width={112} height={80} rx={8} style={{ fill: "var(--superficie-2)", stroke: `var(--${tok})`, strokeWidth: 3 }} />
            <T x={x + 56} y={78} c="t" a="middle">{nombre}</T>
            {partes.map((p, j) => <T key={j} x={x + 56} y={96 + 14 * j} a="middle">{p}</T>)}
          </g>
        );
      })}
      <T x={410} y={160} c="v" a="middle">PostgreSQL (única base) · ciclo cada 10 s · ciclos {c?.ciclo ?? 0} · tramas de la corrida {c?.bronze_vivo ?? 0}</T>
    </Svg>
  );
}
