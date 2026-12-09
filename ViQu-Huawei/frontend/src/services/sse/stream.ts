// Suscripción al flujo en vivo del servidor (SSE). Si el flujo se corta, cae a consultar /estado cada 10 s
// y reintenta el SSE: el visualizador nunca se queda mostrando un valor viejo como si fuera actual (la frescura la
// calcula el servidor y la barra de mando la muestra).
import type { Estado } from "@/types/dominio";

export function abrirStream(
  url: string,
  alEstado: (e: Estado) => void,
  alConexion: (c: "conectado" | "reconectando" | "sin_conexion") => void,
  respaldo: () => Promise<Estado>,
  alError: (mensaje: string | null) => void = () => {},
): () => void {
  let es: EventSource | null = null;
  let sondeo: number | null = null;
  let reintento: number | null = null;
  let cerrado = false;
  let fallos = 0;

  const sondear = () => {
    if (sondeo != null) return;
    sondeo = window.setInterval(() => {
      respaldo()
        .then((e) => {
          alEstado(e);
          alError(null);
          alConexion("reconectando");
        })
        .catch((err: unknown) => {
          alError(err instanceof Error ? err.message : String(err));
          alConexion("sin_conexion");
        });
    }, 10_000);
  };

  const abrir = () => {
    if (cerrado) return;
    es = new EventSource(url);
    es.addEventListener("estado", (m) => {
      fallos = 0;
      if (sondeo != null) {
        clearInterval(sondeo);
        sondeo = null;
      }
      alConexion("conectado");
      alError(null);
      alEstado(JSON.parse((m as MessageEvent).data) as Estado);
    });
    // «fallo» (no «error»: un evento llamado error dispara onerror y cerraría la conexión)
    es.addEventListener("fallo", (m) => {
      const d = (m as MessageEvent).data;
      if (typeof d === "string" && d) {
        try {
          alError((JSON.parse(d) as { error: string }).error);
        } catch {
          alError(d);
        }
      }
    });
    es.onopen = () => alConexion("conectado");
    es.onerror = () => {
      es?.close();
      fallos += 1;
      alConexion(fallos > 2 ? "sin_conexion" : "reconectando");
      sondear();
      reintento = window.setTimeout(abrir, Math.min(30_000, 2_000 * fallos));
    };
  };
  abrir();

  return () => {
    cerrado = true;
    es?.close();
    if (sondeo != null) clearInterval(sondeo);
    if (reintento != null) clearTimeout(reintento);
  };
}
