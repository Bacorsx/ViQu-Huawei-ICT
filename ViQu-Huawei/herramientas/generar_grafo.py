"""Genera la bóveda de Obsidian con el mapa completo del proyecto (grafo de la app).

  python -m herramientas.generar_grafo            → ../grafo_crea/
  python -m herramientas.generar_grafo --abrir    → además la registra y la abre en Obsidian

Qué escribe:
  grafo/00 Inicio.md                 punto de partida, con los mapas
  grafo/mapas/                       flujo de datos, arquitectura, capas de la app, compilación (escritos aquí)
  grafo/codigo/<carpeta>/<archivo>.md una nota por archivo: qué hace, funciones, qué usa y quién lo usa
  grafo/conceptos/<término>.md       una nota por término del glosario de docs/DICCIONARIO.md, con los
                                     archivos donde aparece
  grafo/parametros.md                parámetros de config.py
  grafo/.obsidian/                   colores del grafo por capa

Las notas de codigo/, conceptos/ y mapas/ se REGENERAN cada vez: para notas propias usar grafo/notas/
(no se toca). Volver a correrlo después de cambiar el código, junto con docs/DICCIONARIO.md.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
import shutil
import sys
import time
import urllib.parse
from collections import defaultdict
from pathlib import Path

import config as C
from comun.abrir import abrir

RAIZ = C.RAIZ
GRAFO = RAIZ.parent / "grafo_crea"
CARPETAS_PY = ["comun", "gateway", "simulacion", "central", "visualizacion", "herramientas", "lanzador", "pruebas"]
CAPAS = {   # carpeta → capa (color en el grafo)
    "firmware": "firmware", "comun": "nucleo", "config": "nucleo", "gateway": "gateway", "simulacion": "simulacion",
    "central": "central", "visualizacion": "visualizacion", "herramientas": "herramientas", "pruebas": "pruebas",
}
COLORES = {"firmware": 0xE8820C, "nucleo": 0x0B6BCB, "gateway": 0x1F9D5A, "simulacion": 0x8E44AD,
           "central": 0x0E9AA7, "visualizacion": 0xD99A06, "herramientas": 0x7F8C8D,
           "pruebas": 0x95A5A6, "concepto": 0x5D6D7E, "mapa": 0x111111}


def nombre_nota(ruta: Path) -> str:
    """Nombre de la nota (único) de un archivo de código: ruta relativa sin extensión, con '.' en vez de '/'."""
    rel = ruta.relative_to(RAIZ).with_suffix("")
    return ".".join(rel.parts) + ({".cpp": " (cpp)", ".h": " (h)", ".js": " (js)", ".html": " (html)", ".css": " (css)",
                                   ".ini": " (ini)", ".txt": " (txt)", ".cs": " (cs)", ".ps1": " (ps1)", ".json": " (json)",
                                   ".go": " (go)", ".R": " (R)", ".sh": " (sh)", ".service": " (service)"}.get(ruta.suffix, ""))


def capa(ruta: Path) -> str:
    return CAPAS.get(ruta.relative_to(RAIZ).parts[0].replace(".py", ""), "nucleo")


def primer_parrafo(doc: str | None) -> str:
    if not doc:
        return ""
    return doc.strip().split("\n\n")[0].replace("\n", " ").replace("[[", "[ [").strip()   # sin enlaces falsos


# ----------------------------------------------------------------------- análisis de código
def archivos() -> list[Path]:
    lista = [RAIZ / "config.py", RAIZ / "central/pipeline.py"]
    for c in CARPETAS_PY:
        lista += sorted(p for p in (RAIZ / c).rglob("*.py") if p.name != "__init__.py")
    fw = RAIZ / "firmware"
    lista += sorted(p for p in fw.rglob("*") if p.suffix in (".cpp", ".h") and "build" not in p.parts and ".pio" not in p.parts)
    lista += [fw / "platformio.ini", fw / "CMakeLists.txt"]
    lista += [fw / "boards" / "t-beams3-supreme.json", RAIZ / "lanzador" / "Abrir en consola.cmd", RAIZ / "abrir_app.sh",
              RAIZ / "central" / "sql" / "010_base.sql", RAIZ / "central" / "sql" / "011_postgis.sql"]
    return [p for p in lista if p.exists()]


def modulo_de(ruta: Path) -> str:
    return ".".join(ruta.relative_to(RAIZ).with_suffix("").parts)


def analizar_py(ruta: Path, modulos: dict[str, Path]) -> dict:
    texto = ruta.read_text(encoding="utf-8")
    arbol = ast.parse(texto)
    usa = set()
    for n in ast.walk(arbol):
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name in modulos:
                    usa.add(a.name)
        elif isinstance(n, ast.ImportFrom) and n.module:
            if n.module in modulos:
                usa.add(n.module)
            for a in n.names:                         # from regional import despliegue
                m = f"{n.module}.{a.name}"
                if m in modulos:
                    usa.add(m)
    funciones = []
    for n in arbol.body:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and not n.name.startswith("_"):
            funciones.append((("clase " if isinstance(n, ast.ClassDef) else "") + n.name, primer_parrafo(ast.get_docstring(n))))
            if isinstance(n, ast.ClassDef):
                for m in n.body:
                    if isinstance(m, ast.FunctionDef) and not m.name.startswith("_"):
                        funciones.append((f"{n.name}.{m.name}", primer_parrafo(ast.get_docstring(m))))
    return {"doc": primer_parrafo(ast.get_docstring(arbol)), "doc_completo": ast.get_docstring(arbol) or "",
            "usa": {modulos[m] for m in usa if modulos[m] != ruta}, "funciones": funciones, "texto": texto}


def analizar_c(ruta: Path, por_nombre: dict[str, Path]) -> dict:
    texto = ruta.read_text(encoding="utf-8", errors="replace")
    usa = set()
    for inc in re.findall(r'#include\s+"([^"]+)"', texto):
        cand = (ruta.parent / inc).resolve()
        if cand.exists():
            usa.add(cand)
        elif Path(inc).name in por_nombre:
            usa.add(por_nombre[Path(inc).name])
    comentario = []
    for linea in texto.splitlines():
        if linea.startswith("//"):
            comentario.append(linea.lstrip("/ ").strip())
        elif comentario or linea.strip():
            if not linea.startswith("//"):
                break
    funciones = sorted(set(re.findall(r"^\s*(?:[\w:<>]+\s+)+(\w+(?:::\w+)?)\s*\([^;]*\)\s*(?:const)?\s*\{", texto, re.M)) - {"if", "for", "while", "switch"})
    return {"doc": " ".join(comentario[:4]), "doc_completo": "\n".join(comentario), "usa": {u for u in usa if u != ruta},
            "funciones": [(f, "") for f in funciones[:25]], "texto": texto}


def analizar_otro(ruta: Path) -> dict:
    texto = ruta.read_text(encoding="utf-8", errors="replace")
    m = (re.search(r"/\*(.*?)\*/", texto, re.S) or re.search(r"<!--(.*?)-->", texto, re.S)
         or re.search(r"((?:^//.*\n)+)", texto, re.M) or re.search(r"((?:^#.*\n)+)", texto, re.M))
    if ruta.suffix == ".json":
        m = None
    doc = re.sub(r"^\s*(\*|//|#)\s?", "", m.group(1), flags=re.M).strip() if m else ""
    funciones = [(f, "") for f in re.findall(r"^(?:export\s+)?(?:async\s+)?function\s+(\w+)", texto, re.M)] if ruta.suffix == ".js" else []
    return {"doc": primer_parrafo(doc), "doc_completo": doc, "usa": set(), "funciones": funciones, "texto": texto}


# ----------------------------------------------------------------------- glosario
def glosario() -> list[tuple[str, str]]:
    texto = (RAIZ / "docs" / "DICCIONARIO.md").read_text(encoding="utf-8")
    bloque = texto.split("## Glosario", 1)[1].split("\n## ", 1)[0]
    salida = []
    for fila in bloque.splitlines():
        m = re.match(r"\|\s*\*\*(.+?)\*\*\s*\|\s*(.+?)\s*\|\s*$", fila)
        if m:
            salida.append((m.group(1), m.group(2)))
    return salida


def claves_de(termino: str) -> list[str]:
    """Palabras que, si aparecen en un archivo, lo relacionan con el término."""
    partes = [p.strip() for p in re.split(r"[/,]", re.sub(r"\(.*?\)", "", termino)) if p.strip()]
    extra = {"Aluvión": ["aluvion", "detritos"], "Filtro de Kalman": ["kalman"], "Trama": ["telemetria", "trama"],
             "MAC": ["hmac", "mac"], "Geófono": ["geofono", "geófono", "vib_nivel"], "Semáforo": ["semaforo", "semáforo", "evaluar("],
             "Histéresis": ["histeresis"], "Capa crítica": ["capa_critica", "CapaCritica"], "Central": ["central"],
             "Gateway Edge": ["gateway"], "Repetidor": ["repetidor"], "Nodo sensor": ["NodoApp", "medir"],
             "Reticulum": ["reticulum", "RNS"], "Bronze": ["bronze", "silver", "gold"], "SHAP": ["shap"],
             "Almacenar y reenviar": ["Cola", "reenvio"], "Modo rápido": ["modo_rapido", "rapido"],
             "Cable de ruptura": ["trip"], "PDR": ["pdr"], "RSSI": ["rssi"], "Tiempo en el aire": ["tiempo_aire"],
             "LoRa": ["lora"], "RNode": ["rnode"], "seq": ["seq"], "Quebrada": ["quebrada"], "powerTimer": ["powertimer", "RV3028", "rtc"],
             "ROJO sin confirmar": ["sin confirmar", "confirmado"], "Registro firmado": ["auditoria", "RegistroFirmado"],
             "mTLS": ["mtls", "ssl"], "Horizonte": ["HORIZONTES_MIN", "horizonte"], "Pre-alerta roja": ["alerta_roja"],
             "Persistencia": ["persistencia"], "Validación por eventos": ["GroupKFold"], "NSE": ["nse", "kge"],
             "Capa (de la app)": ["ui.cabecera", "CAPAS"], "Apoyo a la decisión": ["ENCUADRE"], "p.i.r.e.": ["pire", "verificar_potencia"],
             "Banderas": ["FLAG_", "flags"], "Precisión": ["precision", "deteccion"]}
    for k, v in extra.items():
        if termino.startswith(k):
            return v
    return [p.lower() for p in partes if len(p) > 3]


def slug(t: str) -> str:
    return re.sub(r'[\\/:*?"<>|#^\[\]]', "-", t).strip()


# ----------------------------------------------------------------------- escritura
MAPAS = {
    "Flujo de datos": """Cómo viaja un dato desde la quebrada hasta la pantalla. Cada paso enlaza a su código.

1. **Medición** — [[firmware.src.NodoApp (cpp)]] mide con [[firmware.lib.hal_esp32.HalEsp32 (cpp)]] (en el PC:
   [[firmware.lib.hal_sim.HalSim (cpp)]]): radar, respaldo, lluvia, humedad, [[Geófono]] y [[Cable de ruptura]]; la
   [[powerTimer]] apaga el nodo entre mediciones.
2. **Trama de 24 B** — [[firmware.lib.telemetria.Telemetria (cpp)]] = [[comun.telemetria]] ([[Trama]], [[MAC]], [[seq]]).
3. **Malla LoRa** — [[Reticulum (RNS), microReticulum]] a través del [[Repetidor]].
4. **Gateway** — [[gateway.rns_gateway]] recibe; [[gateway.ingesta]] verifica MAC y seq; [[gateway.capa_critica]] aplica
   [[Filtro de Kalman (K, P)]] y [[comun.reglas]] ([[Semáforo]], [[ROJO sin confirmar]]) y firma el registro
   ([[comun.auditoria]]).
5. **Hacia la central** — [[gateway.reenvio]] ([[Almacenar y reenviar]], [[mTLS]]) → `POST /central/bronze` en [[central.api]].
6. **Central** — [[central.carga]] → [[central.silver]] → [[central.gold]] → [[central.modelo]] (todo en PostgreSQL:
   [[comun.almacen]]), orquestado por [[central.pipeline]].
7. **App** — [[visualizacion.app]] con sus capas: [[visualizacion.red_trama]], [[visualizacion.datos]],
   [[visualizacion.operativo]], [[visualizacion.autoridad]] y [[visualizacion.costos]].

Mientras no hay hardware, los pasos 1 a 5 corren simulados en vivo ([[simulacion.en_vivo]] con [[simulacion.lote]]) y
el 6 corre de verdad en este equipo ([[central.pipeline]] `vivo --desde`); los maneja [[simulacion.control]].
""",
    "Arquitectura": """Partes del sistema (colores del grafo):

- **Firmware (naranjo)**: [[firmware.src.NodoApp (cpp)]], [[firmware.lib.hal.Hal (h)]], sensores y radio.
- **Núcleo (azul)**: [[config]], [[comun.telemetria]], [[comun.reglas]], [[comun.kalman]], [[comun.auditoria]], [[comun.almacen]].
- **Gateway (verde)**: [[gateway.rns_gateway]], [[gateway.ingesta]], [[gateway.capa_critica]], [[gateway.reenvio]].
- **Central (turquesa)**: [[central.carga]], [[central.silver]], [[central.gold]], [[central.modelo]], [[central.validacion]],
  [[central.api]], [[central.pipeline]], [[central.costos]].
- **Visualización (amarillo)**: [[visualizacion.app]], [[visualizacion.ui]], [[visualizacion.inicio]] y las capas;
  lanzador [[visualizacion.abrir]].
- **Simulación (morado)**: [[simulacion.escenario]], [[simulacion.hidrologia]], [[simulacion.red]],
  [[simulacion.lote]], [[simulacion.en_vivo]], [[simulacion.control]], [[simulacion.lanzar]], [[simulacion.medio_lora]].
- **Herramientas (gris)**: [[herramientas.historial_lluvia]], [[herramientas.generar_qr_subtel]].

Ver también [[Flujo de datos]], [[Capas de la app]] y [[parametros]].
""",
    "Capas de la app": """La app ([[visualizacion.app]]) se organiza por público, del equipo en terreno a la decisión.
Pautas comunes en [[visualizacion.ui]]: color y número por capa, estado con icono y texto, aviso de uso restringido.

| Capa | Público | Código |
|---|---|---|
| Inicio | todos | [[visualizacion.inicio]] |
| 1 · Red y equipos | equipo técnico | [[visualizacion.red_trama]] |
| 2 · Datos y modelo | ingeniería de datos | [[visualizacion.datos]] |
| 3 · Operación | operadores COGRID / SENAPRED | [[visualizacion.operativo]] |
| 4 · Resumen para la autoridad | jefatura del COGRID | [[visualizacion.autoridad]] |
| Costos y gasto | gestión y financiamiento | [[visualizacion.costos]] ([[central.costos]]) |

Diseño y orden tomados del visor anterior (edge_iot_prototipo/visor). Nodos nuevos: [[gateway.aprovisionar]].

Se abre con «Abrir app.exe» → [[lanzador.ventana]] → [[visualizacion.abrir]]. [[Apoyo a la decisión]]: no avisa a la población.
""",
    "Compilación y entorno": """| Qué | Herramienta | Comando |
|---|---|---|
| Firmware del nodo para PC | GCC + CMake en WSL Ubuntu | `cmake -S firmware -B firmware/build && cmake --build firmware/build -j` |
| Firmware para el T-Beam Supreme | PlatformIO | `pio run -e sensor_supreme -t upload` |
| Gateway, central y app | Python 3.12+ en `%LOCALAPPDATA%/AlertaCrecidas/venv` (enlace `prototipo_crea/.venv`) | primera vez «Instalar primero.cmd»; luego «Abrir app.exe» |
| Base de datos | PostgreSQL 17 (servicio `postgresql-17`) | la instala y prepara [[lanzador.instalar]] («Instalar.cmd» / «instalar.sh» de la raíz, con la revisión previa [[lanzador.verificar]]) |

- Firmware: [[firmware.src.NodoApp (cpp)]], [[firmware.src.main_native (cpp)]] (PC), [[firmware.src.main_esp32 (cpp)]] (placa).
- Prueba cruzada C++ ↔ Python de la [[Trama]]: [[pruebas.test_telemetria]].
""",
}

def escribir(notas: dict[Path, dict], glos: list[tuple[str, str]]):
    for sub in ("codigo", "conceptos", "mapas"):
        shutil.rmtree(GRAFO / sub, ignore_errors=True)
    (GRAFO / "notas").mkdir(parents=True, exist_ok=True)
    usado_por = defaultdict(set)
    for ruta, d in notas.items():
        for u in d["usa"]:
            usado_por[u].add(ruta)
    # conceptos ↔ archivos por palabras clave
    conceptos = {}
    for termino, definicion in glos:
        claves = claves_de(termino)
        archivos_c = sorted((r for r, d in notas.items() if any(k.lower() in d["texto"].lower() for k in claves)),
                            key=lambda r: -sum(notas[r]["texto"].lower().count(k.lower()) for k in claves))[:12]
        conceptos[termino] = (definicion, archivos_c)
    menciona = defaultdict(list)
    for termino, (_, archivos_c) in conceptos.items():
        for r in archivos_c:
            menciona[r].append(termino)

    for ruta, d in notas.items():
        nombre = nombre_nota(ruta)
        rel = ruta.relative_to(RAIZ)
        destino = GRAFO / "codigo" / rel.parts[0].replace(".py", "") / f"{nombre}.md"
        destino.parent.mkdir(parents=True, exist_ok=True)
        lineas = ["---", f"tags: [codigo, {capa(ruta)}]", f"archivo: prototipo_crea/{rel.as_posix()}", "---",
                  f"# {rel.as_posix()}", "", d["doc"] or "_(sin descripción)_", "",
                  f"[Abrir el archivo](<file:///{ruta.as_posix()}>)", ""]
        if d["funciones"]:
            lineas += ["## Contiene", ""] + [f"- `{f}`" + (f" — {doc}" if doc else "") for f, doc in d["funciones"][:30]] + [""]
        if d["usa"]:
            lineas += ["## Usa", ""] + [f"- [[{nombre_nota(u)}]]" for u in sorted(d["usa"])] + [""]
        if usado_por[ruta]:
            lineas += ["## Lo usan", ""] + [f"- [[{nombre_nota(u)}]]" for u in sorted(usado_por[ruta])] + [""]
        if menciona[ruta]:
            lineas += ["## Conceptos", "", " · ".join(f"[[{slug(t)}]]" for t in menciona[ruta]), ""]
        lineas += [f"Capa: [[Arquitectura]] · {capa(ruta)}", ""]
        destino.write_text("\n".join(lineas), encoding="utf-8")

    (GRAFO / "conceptos").mkdir(parents=True, exist_ok=True)
    for termino, (definicion, archivos_c) in conceptos.items():
        cuerpo = ["---", "tags: [concepto]", "---", f"# {termino}", "", definicion.replace("`", ""), ""]
        if archivos_c:
            cuerpo += ["## Dónde aparece en el código", ""] + [f"- [[{nombre_nota(r)}]]" for r in archivos_c] + [""]
        cuerpo += ["Ver [[Flujo de datos]] · [[Diccionario]]", ""]
        (GRAFO / "conceptos" / f"{slug(termino)}.md").write_text("\n".join(cuerpo), encoding="utf-8")

    (GRAFO / "mapas").mkdir(parents=True, exist_ok=True)
    for titulo, texto in MAPAS.items():
        (GRAFO / "mapas" / f"{titulo}.md").write_text(f"---\ntags: [mapa]\n---\n# {titulo}\n\n{texto}", encoding="utf-8")
    (GRAFO / "mapas" / "Diccionario.md").write_text(
        "---\ntags: [mapa]\n---\n# Diccionario\n\nEl diccionario completo está en "
        f"[docs/DICCIONARIO.md](<file:///{(RAIZ / 'docs' / 'DICCIONARIO.md').as_posix()}>).\n\n"
        "Conceptos:\n\n" + "\n".join(f"- [[{slug(t)}]]" for t, _ in glos) + "\n", encoding="utf-8")

    # parámetros de config.py
    texto = (RAIZ / "config.py").read_text(encoding="utf-8")
    params = re.findall(r"^([A-Z_]+)\s*=", texto, re.M)
    (GRAFO / "parametros.md").write_text(
        "---\ntags: [mapa]\n---\n# Parámetros\n\nDefinidos en [[config]] (ver la tabla completa en [[Diccionario]]):\n\n" +
        "\n".join(f"- `{p}`" for p in params) + "\n", encoding="utf-8")

    n_cod = len(notas)
    (GRAFO / "00 Inicio.md").write_text(f"""---
tags: [mapa]
---
# Red de alerta temprana de crecidas · mapa del proyecto

Bóveda generada desde el código con `python -m herramientas.generar_grafo` ({time.strftime('%Y-%m-%d %H:%M')}).
Abre la **vista de grafo** (Ctrl+G) para ver cómo se conecta todo; los colores son las capas.

## Mapas
- [[Flujo de datos]] — de la quebrada a la pantalla, paso a paso
- [[Arquitectura]] — capas y sus archivos
- [[Capas de la app]] — qué ve cada público
- [[Compilación y entorno]]
- [[Pendientes]] — lo que falta (datos, lectores, permisos, pruebas); nota propia en `notas/`
- [[Diccionario]] — conceptos · [[parametros]]

## Contenido
- `codigo/`: {n_cod} notas, una por archivo (qué hace, qué usa, quién lo usa, conceptos)
- `conceptos/`: {len(glos)} conceptos del glosario
- `notas/`: tus notas (el generador no las toca)

> `codigo/`, `conceptos/` y `mapas/` se regeneran: no edites ahí.
""", encoding="utf-8")
    configurar_obsidian()
    return n_cod, len(glos)


def configurar_obsidian():
    cfg = GRAFO / ".obsidian"
    cfg.mkdir(parents=True, exist_ok=True)
    grupos = [{"query": f"tag:#{c}", "color": {"a": 1, "rgb": rgb}} for c, rgb in COLORES.items() if c not in ("concepto", "mapa")]
    grupos += [{"query": "path:conceptos", "color": {"a": 1, "rgb": COLORES["concepto"]}},
               {"query": "path:mapas", "color": {"a": 1, "rgb": COLORES["mapa"]}}]
    grafo = cfg / "graph.json"
    actual = json.loads(grafo.read_text(encoding="utf-8")) if grafo.exists() else {}
    actual.update({"colorGroups": grupos, "showTags": False, "showAttachments": False, "showOrphans": True,
                   "nodeSizeMultiplier": 1.2, "lineSizeMultiplier": 1, "repelStrength": 12, "linkDistance": 180})
    grafo.write_text(json.dumps(actual, indent=1), encoding="utf-8")
    app = cfg / "app.json"
    if not app.exists():
        app.write_text(json.dumps({"newFileFolderPath": "notas", "newFileLocation": "folder",
                                   "userIgnoreFilters": []}, indent=1), encoding="utf-8")


def registrar_y_abrir():
    """Registra la bóveda en Obsidian (obsidian.json) y la abre."""
    base = Path(os.environ["APPDATA"]) if sys.platform == "win32" else Path.home() / ".config"
    cfg = base / "obsidian" / "obsidian.json"
    cfg.parent.mkdir(parents=True, exist_ok=True)
    datos = json.loads(cfg.read_text(encoding="utf-8")) if cfg.exists() else {}
    bovedas = datos.setdefault("vaults", {})
    ruta = str(GRAFO.resolve())
    if not any(v.get("path") == ruta for v in bovedas.values()):
        bovedas[os.urandom(8).hex()] = {"path": ruta, "ts": int(time.time() * 1000), "open": True}
        cfg.write_text(json.dumps(datos), encoding="utf-8")
    abrir("obsidian://open?path=" + urllib.parse.quote(str((GRAFO / "00 Inicio.md").resolve())))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--abrir", action="store_true")
    a = ap.parse_args()
    lista = archivos()
    modulos = {modulo_de(p): p for p in lista if p.suffix == ".py"}
    por_nombre = {p.name: p for p in lista if p.suffix in (".h", ".cpp")}
    notas = {}
    for p in lista:
        if p.suffix == ".py":
            notas[p] = analizar_py(p, modulos)
        elif p.suffix in (".cpp", ".h"):
            notas[p] = analizar_c(p, por_nombre)
        else:
            notas[p] = analizar_otro(p)
    # vínculos que no son import: el visor habla con el servidor, el servidor sirve el visor
    for vis in (RAIZ / "visor" / "js").glob("*.js"):
        if vis in notas:
            notas[vis]["usa"] |= {RAIZ / "demo" / "servidor.py", RAIZ / "visor" / (vis.stem.split("_")[0] + ".html")}
    nat = RAIZ / "firmware" / "src" / "main_native.cpp"
    if nat in notas:
        notas[RAIZ / "simulacion" / "lanzar.py"]["usa"].add(nat)
    n, g = escribir(notas, glosario())
    print(f"Grafo en {GRAFO}: {n} notas de código, {g} conceptos, {len(MAPAS) + 1} mapas")
    if a.abrir:
        registrar_y_abrir()


if __name__ == "__main__":
    main()
