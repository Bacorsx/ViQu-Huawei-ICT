"""Variables de SITIO: lo que cambia de un ambiente a otro se configura, no se programa ni se reentrena.

Chile tiene muchos climas: desierto, altiplano, valles semiáridos, Andes con nieve, sur volcánico y lagos glaciares.
ViQu usa el mismo programa en todos; cada sitio es un archivo `sitios/<id>.json` con:

  tipo_fenomeno     qué desencadena las crecidas del lugar (TIPOS_FENOMENO): decide qué evidencia confirma un rojo.
                    En Coquimbo es la lluvia; en un lago glaciar o en un volcán una crecida llega SIN lluvia, y exigir
                    lluvia la marcaría como «sensor dañado» (gateway/capa_critica.py).
  umbral_regional   id de UMBRALES_REGIONALES (ecuación de lluvia del día y del anterior publicada para esa región) o
                    null si la región no tiene uno: entonces esa regla del semáforo queda apagada.
  isoterma          parámetros de la isoterma del umbral regional (config.ISOTERMA_OPERACION).
  celeridad_m_s     velocidad supuesta del frente por el cauce, hasta medirla (herramientas/desfase.py).
  alerta            umbrales de nivel, subida y lluvia de referencia, hasta medir la sección (herramientas/umbrales_sitio.py).

Lo MEDIDO en terreno (datos/sitio/umbrales.json, datos/sitio/onda.json) manda sobre lo que diga el archivo del sitio.
El sitio activo es VIQU_SITIO (por omisión «santa-gracia»: los mismos valores de siempre). Manual: docs/MANUAL_SITIOS.md.

    python -m comun.sitio                         # sitio activo y valores aplicados
    python -m comun.sitio --validar sitios/x.json # revisa un archivo antes de usarlo
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DIR_SITIOS = RAIZ / "sitios"

# Evidencia que puede confirmar un ROJO además del nivel del propio sensor (la vibración y el cable siempre cuentan:
# comun/kalman.hay_respaldo). «lluvia»: lluvia propia o del vecino en la última hora; «vecino»: un sensor de la misma
# quebrada en amarillo o más; «subida»: el nivel subió al ritmo del rojo (no es un valor fijo espurio).
TIPOS_FENOMENO = {
    "pluvial": {"evidencias": ("lluvia", "vecino"),
                "descripcion": "Crecidas y aluviones por lluvia intensa (Norte Chico, zona central, desierto)."},
    "nival": {"evidencias": ("lluvia", "vecino", "subida"),
              "descripcion": "Lluvia sobre nieve y deshielo (Andes): el agua de deshielo sube el nivel con poca lluvia."},
    "glaciar": {"evidencias": ("vecino", "subida"),
                "descripcion": "Vaciamiento de lagos glaciares (Patagonia): crecida súbita sin lluvia."},
    "volcanico": {"evidencias": ("vecino", "subida"),
                  "descripcion": "Lahares y flujos por erupción o por lluvia sobre ceniza (sur volcánico)."},
}

# Umbrales regionales de lluvia publicados: logit(P) = constante + b_isoterma·I0 + b_lluvia_dia·Pd + b_ant·Pac1.
# Para sumar una región, agregar su ecuación con la fuente (y no inventar coeficientes: sin estudio, null).
UMBRALES_REGIONALES = {
    "coquimbo-mardones-2019": {
        "constante": -17.094, "b_isoterma": 0.005, "b_lluvia_dia": 0.072, "b_lluvia_dia_anterior": 0.209,
        "isoterma_ref_m": 2500.0, "corte": 0.5, "corte_extremo": 0.9,
        "fuente": "Mardones (2019), Memoria de Geología, Universidad de Chile, ec. 5.2",
    },
}

CAMPOS = {"id", "nombre", "region", "tipo_fenomeno", "umbral_regional", "isoterma", "celeridad_m_s", "alerta",
          "descripcion", "fuente"}
CAMPOS_ISOTERMA = {"conservadora_m", "max_valida_m", "banda_sin_pronostico_m", "lluvia_min_mm"}
CAMPOS_ALERTA = {"nivel_cm", "subida_15min_cm", "lluvia_1h_mm"}


def validar(d: dict) -> list[str]:
    """Errores del archivo de un sitio (lista vacía = se puede usar)."""
    e = []
    if not isinstance(d, dict):
        return ["el archivo no es un objeto JSON"]
    for k in d:
        if k not in CAMPOS:
            e.append(f"campo desconocido: {k}")
    if not str(d.get("id", "")).replace("-", "").isalnum():
        e.append("id: solo letras, números y guiones")
    if d.get("tipo_fenomeno") not in TIPOS_FENOMENO:
        e.append(f"tipo_fenomeno debe ser uno de {sorted(TIPOS_FENOMENO)}")
    u = d.get("umbral_regional")
    if u is not None and u not in UMBRALES_REGIONALES:
        e.append(f"umbral_regional «{u}» no está en comun/sitio.UMBRALES_REGIONALES (o usar null)")
    iso = d.get("isoterma") or {}
    for k, v in iso.items():
        if k not in CAMPOS_ISOTERMA:
            e.append(f"isoterma.{k}: campo desconocido")
        elif k == "banda_sin_pronostico_m":
            if not (isinstance(v, list) and len(v) == 2 and all(isinstance(x, (int, float)) for x in v) and v[0] <= v[1]):
                e.append("isoterma.banda_sin_pronostico_m: [baja, alta] en metros")
        elif not isinstance(v, (int, float)) or v < 0:
            e.append(f"isoterma.{k}: número ≥ 0")
    c = d.get("celeridad_m_s")
    if c is not None and not (isinstance(c, (int, float)) and 0.2 <= c <= 15):
        e.append("celeridad_m_s: entre 0,2 y 15 m/s")
    for estado, vals in (d.get("alerta") or {}).items():
        if estado not in ("amarillo", "rojo") or not isinstance(vals, dict):
            e.append(f"alerta.{estado}: solo «amarillo» y «rojo», cada uno con {sorted(CAMPOS_ALERTA)}")
            continue
        for k, v in vals.items():
            if k not in CAMPOS_ALERTA or not isinstance(v, (int, float)) or v <= 0:
                e.append(f"alerta.{estado}.{k}: campo de {sorted(CAMPOS_ALERTA)} con número > 0")
    a = d.get("alerta") or {}
    for k in CAMPOS_ALERTA:
        if k in (a.get("amarillo") or {}) and k in (a.get("rojo") or {}) and a["amarillo"][k] > a["rojo"][k]:
            e.append(f"alerta: {k} del amarillo mayor que el del rojo")
    return e


def cargar(sitio_id: str) -> dict:
    """Lee y valida sitios/<id>.json. Lanza ValueError con los errores si no sirve."""
    ruta = DIR_SITIOS / f"{sitio_id}.json"
    d = json.loads(ruta.read_text(encoding="utf-8"))
    err = validar(d)
    if err:
        raise ValueError(f"{ruta.name}: " + "; ".join(err))
    return d


def listar() -> list[dict]:
    out = []
    for r in sorted(DIR_SITIOS.glob("*.json")):
        try:
            d = json.loads(r.read_text(encoding="utf-8"))
            out.append({"id": d.get("id"), "nombre": d.get("nombre"), "region": d.get("region"),
                        "tipo_fenomeno": d.get("tipo_fenomeno"), "errores": validar(d)})
        except ValueError as ex:
            out.append({"id": r.stem, "errores": [f"JSON inválido: {ex}"]})
    return out


# Propiedades que el gateway acepta desde la nube (sombra de IoTDA, gateway/huawei_iotda.py). Cualquier otra se rechaza.
PROPIEDADES_REMOTAS = {"sitio", "isoterma"}


def aplicar_remoto(props: dict, capa=None) -> tuple[bool, list[str]]:
    """Configuración que bajó la nube como propiedades deseadas:
      sitio     el contenido completo de un sitios/<id>.json (se valida igual que --validar y se aplica al vuelo);
      isoterma  {"serie": [[t_unix, cota_m], ...], "fuente": str}: pronóstico para el umbral regional.
    Devuelve (todo aplicado, errores). Lo que no pasa la validación no se aplica."""
    import config as C
    if not isinstance(props, dict):
        return False, ["las propiedades no son un objeto"]
    err = [f"propiedad no permitida: {k}" for k in props if k not in PROPIEDADES_REMOTAS]
    if "sitio" in props:
        e = validar(props["sitio"])
        if e:
            err += [f"sitio: {x}" for x in e]
        else:
            C.aplicar_sitio(props["sitio"])
    if "isoterma" in props:
        if capa is None or not capa.isoterma.actualizar(props["isoterma"]):
            err.append("isoterma: serie inválida o sin capa crítica")
    return not err, err


def _main(args: list[str]) -> int:
    if args[:1] == ["--validar"] and len(args) == 2:
        d = json.loads(Path(args[1]).read_text(encoding="utf-8"))
        err = validar(d)
        print("\n".join(err) if err else f"{args[1]}: correcto")
        return 1 if err else 0
    sys.path.insert(0, str(RAIZ))
    import config as C
    print(f"Sitio activo: {C.SITIO['id']} · {C.SITIO.get('nombre')} · fenómeno {C.SITIO['tipo_fenomeno']}")
    print(f"  evidencias que confirman un rojo: {', '.join(C.SITIO_EVIDENCIAS)} (+ vibración y cable)")
    print(f"  umbral regional: {C.SITIO.get('umbral_regional') or 'ninguno (regla apagada)'}")
    print(f"  isoterma: {C.ISOTERMA_OPERACION}")
    print(f"  celeridad: {C.ONDA['celeridad_m_s']} m/s ({C.ONDA['etiqueta']})")
    print(f"  umbrales: {C.ALERTA} ({C.FUENTE_UMBRALES})")
    for s in listar():
        print(f"  · {s['id']}: {'correcto' if not s['errores'] else '; '.join(s['errores'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv[1:]))
