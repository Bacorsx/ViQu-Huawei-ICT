// Markdown mínimo para los manuales de docs/ (TRAMA.md, HARDWARE.md): títulos, párrafos, listas, tablas, bloques de
// código, citas y énfasis en línea. Arma elementos de React (nada de innerHTML), así que el texto nunca se ejecuta.
import { Fragment, type ReactNode } from "react";

function enLinea(t: string, k = 0): ReactNode[] {
  const out: ReactNode[] = [];
  const re = /(`[^`]+`)|(\*\*[^*]+\*\*)|(\*[^*\s][^*]*\*)|(\[[^\]]+\]\([^)]+\))/g;
  let ultimo = 0;
  let m: RegExpExecArray | null;
  let i = 0;
  while ((m = re.exec(t))) {
    if (m.index > ultimo) out.push(t.slice(ultimo, m.index));
    const s = m[0];
    const key = `${k}-${i++}`;
    if (m[1]) out.push(<code key={key} className="text-[0.85em] px-1 rounded bg-sup3 text-acento">{s.slice(1, -1)}</code>);
    else if (m[2]) out.push(<strong key={key}>{enLinea(s.slice(2, -2), i)}</strong>);
    else if (m[3]) out.push(<em key={key}>{enLinea(s.slice(1, -1), i)}</em>);
    else {
      const [, texto = "", url = ""] = /\[([^\]]+)\]\(([^)]+)\)/.exec(s)!;
      out.push(/^https?:\/\//.test(url)
        ? <a key={key} href={url} target="_blank" rel="noreferrer" className="text-acento underline">{texto}</a>
        : <span key={key} className="text-acento" title={`docs/${url}`}>{texto}</span>);
    }
    ultimo = m.index + s.length;
  }
  if (ultimo < t.length) out.push(t.slice(ultimo));
  return out;
}

const celdas = (l: string) => l.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());

export function Markdown({ texto }: { texto: string }) {
  const lineas = texto.replace(/\r/g, "").split("\n");
  const ln = (j: number) => lineas[j] ?? "";
  const bloques: ReactNode[] = [];
  let i = 0;
  while (i < lineas.length) {
    const l = ln(i);
    const k = `b${i}`;
    if (!l.trim()) { i++; continue; }
    if (l.startsWith("```")) {
      const cuerpo: string[] = [];
      i++;
      while (i < lineas.length && !ln(i).startsWith("```")) cuerpo.push(ln(i++));
      i++;
      bloques.push(<pre key={k} className="bg-sup2 border border-borde rounded-lg p-3 overflow-x-auto text-xs num my-3">{cuerpo.join("\n")}</pre>);
      continue;
    }
    const h = /^(#{1,4})\s+(.*)$/.exec(l);
    if (h) {
      const n = h[1]!.length;
      const cls = ["", "text-xl font-semibold mt-2 mb-3", "text-lg font-semibold mt-6 mb-2 pb-1 border-b border-borde",
        "text-base font-semibold mt-4 mb-2", "text-sm font-semibold mt-3 mb-1"][n];
      bloques.push(<div key={k} role="heading" aria-level={n} className={cls}>{enLinea(h[2] ?? "")}</div>);
      i++;
      continue;
    }
    if (l.trim().startsWith("|") && i + 1 < lineas.length && /^\s*\|?\s*:?-{2,}/.test(ln(i + 1))) {
      const cab = celdas(l);
      const filas: string[][] = [];
      i += 2;
      while (i < lineas.length && ln(i).trim().startsWith("|")) filas.push(celdas(ln(i++)));
      bloques.push(
        <div key={k} className="overflow-x-auto my-3">
          <table className="w-full text-xs border-collapse">
            <thead><tr>{cab.map((c, j) => <th key={j} className="text-left font-semibold text-tx2 border-b border-borde2 py-1.5 pr-3">{enLinea(c)}</th>)}</tr></thead>
            <tbody>{filas.map((f, r) => <tr key={r} className="border-b border-borde align-top">{f.map((c, j) => <td key={j} className="py-1.5 pr-3">{enLinea(c)}</td>)}</tr>)}</tbody>
          </table>
        </div>,
      );
      continue;
    }
    if (/^\s*([-*]|\d+\.)\s+/.test(l)) {
      const ordenada = /^\s*\d+\./.test(l);
      const items: { nivel: number; texto: string }[] = [];
      while (i < lineas.length && (/^\s*([-*]|\d+\.)\s+/.test(ln(i)) || (/^\s{2,}\S/.test(ln(i)) && items.length))) {
        const m = /^(\s*)([-*]|\d+\.)\s+(.*)$/.exec(ln(i));
        if (m) items.push({ nivel: Math.min(2, Math.floor((m[1] ?? "").length / 2)), texto: m[3] ?? "" });
        else items[items.length - 1]!.texto += " " + ln(i).trim();
        i++;
      }
      const L = ordenada ? "ol" : "ul";
      bloques.push(
        <L key={k} className={`${ordenada ? "list-decimal" : "list-disc"} pl-5 my-2 text-sm space-y-1`}>
          {items.map((it, j) => <li key={j} style={{ marginLeft: it.nivel * 16 }}>{enLinea(it.texto, j)}</li>)}
        </L>,
      );
      continue;
    }
    if (l.startsWith(">")) {
      const cuerpo: string[] = [];
      while (i < lineas.length && ln(i).startsWith(">")) cuerpo.push(ln(i++).replace(/^>\s?/, ""));
      bloques.push(<blockquote key={k} className="border-l-4 border-acento pl-3 my-3 text-sm text-tx2">{enLinea(cuerpo.join(" "))}</blockquote>);
      continue;
    }
    const parrafo: string[] = [];
    while (i < lineas.length && ln(i).trim() && !/^(#{1,4}\s|```|\s*\||\s*([-*]|\d+\.)\s+|>)/.test(ln(i))) parrafo.push(ln(i++));
    if (!parrafo.length) { parrafo.push(ln(i++)); }
    bloques.push(<p key={k} className="text-sm my-2 leading-relaxed">{enLinea(parrafo.join(" "))}</p>);
  }
  return <div className="max-w-5xl">{bloques.map((b, j) => <Fragment key={j}>{b}</Fragment>)}</div>;
}
