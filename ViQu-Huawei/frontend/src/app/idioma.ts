// Idioma de la interfaz (rama ViQu-Huawei): español por omisión; inglés para la regional y la final global de Huawei
// ICT Competition. Las pantallas del jurado usan TEXTOS/useT; el resto de la app la traduce app/traductor.ts sobre el
// DOM con el diccionario de app/textos_en.ts.
import { create } from "zustand";

export type Idioma = "es" | "en";

const leer = (): Idioma => {
  try {
    return (localStorage.getItem("viqu.idioma") as Idioma) || "es";
  } catch {
    return "es";
  }
};

export const useIdioma = create<{ idioma: Idioma; fijar: (i: Idioma) => void }>((set) => ({
  idioma: leer(),
  fijar: (idioma) => {
    try { localStorage.setItem("viqu.idioma", idioma); } catch { /* sin almacenamiento */ }
    set({ idioma });
  },
}));

const TEXTOS = {
  "decision.titulo": { es: "¿Qué pasa ahora y en los próximos minutos?", en: "What is happening now and in the next minutes?" },
  "decision.ahora": { es: "AHORA", en: "NOW" },
  "decision.terreno": { es: "Equipos en terreno", en: "Field devices" },
  "decision.simulado": { es: "Datos simulados", en: "Simulated data" },
  "decision.umbrales": { es: "umbrales", en: "thresholds" },
  "decision.tendencia": { es: "Solo tendencia: a 2 h el nivel depende de lluvia que aún no cae (detección baja)",
                          en: "Trend only: at 2 h the level depends on rain that has not fallen yet (low detection)" },
  "decision.sinsenal": { es: "SIN SEÑAL desde", en: "NO SIGNAL since" },
  "decision.encuadre": { es: "Apoyo a la decisión del COGRID / SENAPRED (Ley 21.364): el sistema no avisa a la población ni ordena evacuar.",
                         en: "Decision support for the municipal emergency committee and SENAPRED (Chilean Law 21.364): the system does not alert the public nor order evacuations." },
  "sev.VERDE": { es: "Normal", en: "Normal" },
  "sev.AMARILLO": { es: "Atención", en: "Watch" },
  "sev.ROJO": { es: "Peligro", en: "Danger" },
  "sev.ROJO_SC": { es: "Peligro sin confirmar", en: "Unconfirmed danger" },
  "sev.GRIS": { es: "Sin dato", en: "No data" },
  "modo.terreno": { es: "TERRENO · EQUIPOS REALES · MODELO EXPERIMENTAL HASTA VALIDARLO EN VARIAS TEMPORADAS",
                    en: "FIELD · REAL DEVICES · EXPERIMENTAL MODEL UNTIL VALIDATED OVER SEVERAL SEASONS" },
  "modo.demo": { es: "DEMO · ESCENARIO GRABADO, NO SON DATOS EN VIVO", en: "DEMO · RECORDED SCENARIO, NOT LIVE DATA" },
  "modo.simulacion": { es: "SIMULACIÓN · DATOS SIMULADOS, NO REALES", en: "SIMULATION · SIMULATED DATA, NOT REAL" },
  "pitch.boton": { es: "Pitch 5 min", en: "5-min pitch" },
  "pitch.detener": { es: "Detener pitch", en: "Stop pitch" },
  "pitch.actuar": { es: "¿Hay que actuar?", en: "Act now?" },
  "pitch.si": { es: "Sí", en: "Yes" },
  "pitch.no": { es: "No", en: "No" },
  "gw.titulo": { es: "Gateway en el borde", en: "Edge gateway" },
  "gw.ia": { es: "IA en el borde", en: "Edge AI" },
  "gw.ia_rojo": { es: "Peligro previsto", en: "Danger forecast" },
  "gw.ia_normal": { es: "Sin peligro previsto", en: "No danger forecast" },
  "gw.historia": { es: "Juntando historia para pronosticar…", en: "Collecting history to forecast…" },
  "gw.porque": { es: "Por qué", en: "Why" },
  "gw.nivel": { es: "Nivel", en: "Level" },
  "gw.subida": { es: "Subida", en: "Rise" },
  "gw.lluvia": { es: "Lluvia 1 h", en: "Rain 1 h" },
  "gw.perfil": { es: "Perfil del modelo", en: "Model profile" },
  "gw.regional": { es: "Umbral regional", en: "Regional threshold" },
  "gw.isoterma": { es: "Isoterma", en: "Freezing level" },
  "gw.iso_pronostico": { es: "pronóstico", en: "forecast" },
  "gw.iso_conservadora": { es: "conservadora, sin pronóstico", en: "conservative, no forecast" },
  "gw.iso_fija": { es: "escenario", en: "scenario" },
  "gw.viejo": { es: "Sin dato reciente del gateway", en: "No recent data from the gateway" },
  "gw.semaforo": { es: "El semáforo lo deciden las reglas del gateway; la IA anticipa y explica.",
                   en: "The traffic light is set by the gateway rules; the AI anticipates and explains." },
  "demo.escenario": { es: "Escenario", en: "Scenario" },
  "demo.sensores": { es: "Sensores", en: "Sensors" },
  "demo.prevision": { es: "Previsión del modelo (peor sensor)", en: "Model forecast (worst sensor)" },
  "demo.peligro": { es: "peligro", en: "danger" },
  "demo.normal": { es: "normal", en: "normal" },
} as const;

export type ClaveTexto = keyof typeof TEXTOS;

export function useT() {
  const idioma = useIdioma((s) => s.idioma);
  return (clave: ClaveTexto) => TEXTOS[clave][idioma];
}

/** Guion del modo pitch: qué decir en cada escenario (evaluación externa, P15), en el idioma elegido. */
export const GUION: Record<string, { es: string; en: string }> = {
  normal: {
    es: "Tiempo seco: los nodos miden cada 5 min con energía solar y LoRa en malla, sin red celular. Todo en verde.",
    en: "Dry weather: solar LoRa mesh nodes report every 5 min with no cellular network. Everything is green.",
  },
  intermedio: {
    es: "Llueve sobre la cabecera: el umbral regional de Coquimbo y el modelo en el borde (MindSpore, preparado para Ascend) anticipan la subida 15–60 min antes, y explican por qué.",
    en: "Rain over the headwaters: the regional Coquimbo threshold and the edge model (MindSpore, built for Ascend) forecast the rise 15–60 min ahead and explain why.",
  },
  catastrofico: {
    es: "Aluvión como el del 18-07-2026 en Santa Gracia: el gateway decide en menos de un segundo; si el aluvión arrastra un sensor, la pérdida de señal con riesgo se trata como evidencia. La decisión es del COGRID.",
    en: "Debris flow like Santa Gracia on 18 July 2026: the gateway decides in under a second; if the flow destroys a sensor, signal loss under risk is treated as evidence. The municipal committee decides.",
  },
};

// Textos que vienen en los DATOS grabados de la feria (escenarios, acción sugerida, nivel SENAPRED, origen). Se traducen
// por coincidencia exacta; lo que no esté aquí se muestra tal cual.
export const DATOS_EN: Record<string, string> = {
  "Catastrófico": "Catastrophic",
  "Intermedio": "Intermediate",
  "Normal": "Normal",
  "Tormenta intensa con aluvión: peligro en la quebrada. Se informa al COGRID.":
    "Intense storm with a debris flow: danger in the ravine. The municipal committee (COGRID) is informed.",
  "Lluvia moderada: la quebrada pasa a atención. El equipo de turno vigila.":
    "Moderate rain: the ravine goes to watch. The duty team keeps an eye on it.",
  "Lluvia débil: la quebrada sube unos centímetros y vuelve. Nada que hacer.":
    "Light rain: the ravine rises a few centimetres and goes back down. Nothing to do.",
  "ninguna; seguimiento de rutina": "none; routine monitoring",
  "vigilar la quebrada y verificar el estado de los sensores": "watch the ravine and check the sensors",
  "informar al encargado comunal de emergencias (COGRID): evaluar la activación del protocolo del Plan Comunal de Emergencia":
    "inform the municipal emergency officer (COGRID): consider activating the municipal emergency plan protocol",
  "Sin alerta": "No alert",
  "Alerta temprana preventiva": "Preventive early warning",
  "Alerta amarilla": "Yellow alert",
  "Alerta roja": "Red alert",
};

export function useDato() {
  const idioma = useIdioma((s) => s.idioma);
  return (texto: string | undefined | null) => {
    if (!texto || idioma === "es") return texto ?? "";
    if (DATOS_EN[texto]) return DATOS_EN[texto]!;
    if (texto.startsWith("Historia de entrenamiento")) {
      return "Training history: simulated level driven by synthetic or real CEAZA-Met rain; forecast = out-of-fold model prediction.";
    }
    return texto;
  };
}
