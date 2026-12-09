"""Arma diseno/index.html: la página de diseño de ViQu-Huawei (contexto, dirección del dato, procesos, estados,
roles, arquitectura con Huawei y decisiones a cerrar). Los diagramas se dibujan aquí en SVG; la tabla de procesos
sale de bpmn/index.json.

Uso:  python bpmn/_generar_bpmn.py && python _pagina.py      (desde ViQu-Huawei/diseno)
"""
import json
import math
from html import escape as e
from pathlib import Path

AQUI = Path(__file__).resolve().parent
EST = {"implementado": ("Implementado", "done"), "parcial": ("Parcial", "part"), "propuesto": ("Propuesto", "prop"),
       "hipotesis": ("Hipótesis a validar", "hip")}


# ------------------------------------------------------------------ dibujo

def caja(x, y, w, h, titulo, sub="", cls="box", tcls="t"):
    s = f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="8"/>'
    lineas = [titulo] if isinstance(titulo, str) else titulo
    ty = y + h / 2 - (len(lineas) - 1) * 8 + (-6 if sub else 4)
    for i, l in enumerate(lineas):
        s += f'<text class="{tcls}" x="{x + w / 2}" y="{ty + i * 16}" text-anchor="middle">{e(l)}</text>'
    if sub:
        s += f'<text class="s" x="{x + w / 2}" y="{ty + len(lineas) * 16}" text-anchor="middle">{e(sub)}</text>'
    return s


def flecha(x1, y1, x2, y2, texto="", cls="ln", dy=-6, ancla="middle", tx=None, ty=None):
    s = f'<line class="{cls}" x1="{x1:.0f}" y1="{y1:.0f}" x2="{x2:.0f}" y2="{y2:.0f}" marker-end="url(#fl)"/>'
    if texto:
        mx, my = (tx if tx is not None else (x1 + x2) / 2), (ty if ty is not None else (y1 + y2) / 2 + dy)
        s += f'<text class="lbl" x="{mx:.0f}" y="{my:.0f}" text-anchor="{ancla}">{e(texto)}</text>'
    return s


DEFS = ('<defs><marker id="fl" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
        'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="currentColor"/></marker>'
        '<marker id="flh" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
        'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="var(--acc)"/></marker></defs>')


def dfd0() -> str:
    """Contexto: el sistema al centro; a la izquierda quien entrega datos, a la derecha quien los recibe."""
    W, H, cx, cy, r = 1080, 600, 540, 300, 92
    izq = [("Quebrada", "nivel · lluvia · vibración", "mediciones firmadas (LoRa)", None, True),
           ("Fuentes oficiales", "CEAZA-Met · DGA · DMC", "lluvia y caudal", None, False),
           ("Técnico de terreno", "", "sitio, nodos, verificación", "estado de nodos y enlaces", False),
           ("Huawei Cloud", "IoTDA · ModelArts · OBS", "sombra del sitio, borde.mindir", "copia de estados y respaldos", False),
           ("Otra institución", "API con clave", None, "series y alertas, sin datos personales", False)]
    der = [("Operador COGRID", "", "acciones en el acta", "semáforo, pronóstico, explicación", True),
           ("Jefatura", "encargado comunal", "decisión, escenarios", "resumen y decisión pendiente", True),
           ("SENAPRED", "vía COGRID", None, "registro del operador", False),
           ("Científico · analista", "", None, "series, calidad, auditoría, métricas", False)]
    s = [f'<svg class="dg" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t-dfd0">',
         '<title id="t-dfd0">Diagrama de contexto de ViQu-Huawei</title>', DEFS]
    s.append(f'<circle class="proc" cx="{cx}" cy="{cy}" r="{r}"/>')
    s.append(f'<text class="s" x="{cx}" y="{cy - 26}" text-anchor="middle">proceso 0</text>')
    s.append(f'<text class="t" x="{cx}" y="{cy}" text-anchor="middle" style="font-size:17px">ViQu-Huawei</text>')
    s.append(f'<text class="s" x="{cx}" y="{cy + 20}" text-anchor="middle">apoyo a la decisión</text>')
    s.append(f'<text class="s" x="{cx}" y="{cy + 36}" text-anchor="middle">(Ley 21.364)</text>')
    bw, bh = 190, 56
    for lado, lista in (("i", izq), ("d", der)):
        n = len(lista)
        for k, (tit, sub, entra, sale, hot) in enumerate(lista):
            by = 30 + k * (H - 60 - bh) / max(n - 1, 1)
            bx = 20 if lado == "i" else W - 20 - bw
            s.append(caja(bx, by, bw, bh, tit, sub, "hotb" if hot else "box", "t hott" if hot else "t"))
            ey = by + bh / 2
            ex = bx + bw if lado == "i" else bx
            ang = math.atan2(ey - cy, ex - cx)
            px, py = cx + r * math.cos(ang), cy + r * math.sin(ang)
            # dato que entra al sistema: desde la entidad al círculo; dato que sale: del círculo a la entidad
            off = 7
            if entra:
                cls = "hot" if hot else "ln"
                s.append(flecha(ex, ey - off, px, py - off, "", cls).replace('url(#fl)', 'url(#flh)' if hot else 'url(#fl)'))
                s.append(f'<text class="lbl{" hott" if hot else ""}" x="{(ex + px) / 2:.0f}" y="{(ey + py) / 2 - off - 6:.0f}" '
                         f'text-anchor="middle">{e(entra)}</text>')
            if sale:
                s.append(flecha(px, py + off, ex, ey + off, "", "ln"))
                s.append(f'<text class="lbl" x="{(ex + px) / 2:.0f}" y="{(ey + py) / 2 + off + 14:.0f}" '
                         f'text-anchor="middle">{e(sale)}</text>')
    s.append('</svg>')
    return "".join(s)


def dfd1() -> str:
    """Dirección del dato: siete procesos en columnas; arriba quién entrega, abajo dónde queda guardado."""
    procs = [("1", ["Medir y", "firmar"], "nodo", "Nodos sensores", "nivel, lluvia,", "vibración, cable", None),
             ("2", ["Verificar y", "decidir semáforo"], "gateway", None, None, None, "D1 Bronce y alertas"),
             ("3", ["Pronosticar y", "explicar"], "borde · Ascend", "IoTDA (sombra)", "variables", "del sitio", None),
             ("4", ["Consolidar", "Bronce → Oro"], "central", "Fuentes oficiales", "lluvia", "y caudal", "D2 Base Medallón"),
             ("5", ["Predecir", "XGBoost + SHAP"], "central", None, None, None, "D2 Base Medallón"),
             ("6", ["Presentar por rol", "y sugerir pasos"], "visualizador", None, None, None, None),
             ("7", ["Registrar", "en el acta"], "central", "Operador COGRID", "acción", "tomada", "D3 Acta (HMAC)")]
    W, H = 1120, 430
    cw, pw, ph, py = W / len(procs), 136, 70, 170
    s = [f'<svg class="dg" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t-dfd1">',
         '<title id="t-dfd1">Dirección del dato en ViQu-Huawei, de la lluvia al acta</title>', DEFS]
    flujo = ["trama 24 B firmada", "variables", "estado (mTLS)", "serie 5 min", "previsión", "decisión del operador"]
    for i, (num, tit, donde, fuente, f1, f2, alm) in enumerate(procs):
        x = cw * i + (cw - pw) / 2
        hot = i in (0, 1, 2)
        s.append(f'<rect class="{"hotb" if hot else "proc"}" x="{x:.0f}" y="{py}" width="{pw}" height="{ph}" rx="14"/>')
        s.append(f'<text class="t{" hott" if hot else ""}" x="{x + pw / 2:.0f}" y="{py + 24}" text-anchor="middle">{num} · {e(tit[0])}</text>')
        s.append(f'<text class="t{" hott" if hot else ""}" x="{x + pw / 2:.0f}" y="{py + 40}" text-anchor="middle">{e(tit[1])}</text>')
        s.append(f'<text class="s" x="{x + pw / 2:.0f}" y="{py + 58}" text-anchor="middle">{e(donde)}</text>')
        if fuente:
            s.append(caja(x + 4, 22, pw - 8, 44, fuente))
            s.append(flecha(x + pw / 2, 66, x + pw / 2, py))
            s.append(f'<text class="lbl" x="{x + pw / 2 + 6:.0f}" y="{108}">{e(f1)}</text>')
            s.append(f'<text class="lbl" x="{x + pw / 2 + 6:.0f}" y="{122}">{e(f2)}</text>')
        if alm:
            ay = 330
            s.append(f'<line class="ln" x1="{x + 4:.0f}" y1="{ay}" x2="{x + pw - 4:.0f}" y2="{ay}"/>')
            s.append(f'<line class="ln" x1="{x + 4:.0f}" y1="{ay + 34}" x2="{x + pw - 4:.0f}" y2="{ay + 34}"/>')
            s.append(f'<text x="{x + pw / 2:.0f}" y="{ay + 22}" text-anchor="middle">{e(alm)}</text>')
            s.append(flecha(x + pw / 2, py + ph, x + pw / 2, ay))
        if i < len(procs) - 1:
            x2 = cw * (i + 1) + (cw - pw) / 2
            s.append(flecha(x + pw, py + ph / 2, x2, py + ph / 2, "", "hot" if i < 2 else "ln")
                     .replace('url(#fl)', 'url(#flh)' if i < 2 else 'url(#fl)'))
            s.append(f'<text class="lbl" x="{(x + pw + x2) / 2:.0f}" y="{py - 8}" text-anchor="middle">{e(flujo[i])}</text>')
    s.append(f'<text class="s" x="{W / 2:.0f}" y="{H - 12}" text-anchor="middle">En azul, lo que pasa en la quebrada '
             'y sigue funcionando sin enlace con la central.</text>')
    s.append('</svg>')
    return "".join(s)


# ------------------------------------------------------------------ contenido

ROLES = [  # rol, vista, ve, puede, exporta, acceso, territorio hoy, territorio propuesto
    ("Operador COGRID", "Interna (web)", "Semáforo, mapa, pronóstico con explicación, protocolo", "Registrar acciones en el acta",
     "—", "Usuario y clave", "Todas las quebradas", "Quebradas de su comuna"),
    ("Jefatura", "Interna (web)", "Lo del COGRID, resumen y gestión", "Registrar la decisión; guardar escenarios",
     "—", "Usuario y clave", "Todas", "Su comuna"),
    ("Científico", "Interna (web)", "Series, calidad, auditoría, trazabilidad, modelo de borde", "Solo lectura",
     "—", "Usuario y clave", "Todas", "Su región"),
    ("Analista", "Interna (web)", "Auditoría, accesos, trazabilidad, gestión en lectura", "Solo lectura",
     "—", "Usuario y clave", "Todas", "Su región"),
    ("Tesista", "Interna (web)", "Todas las vistas", "Solo lectura", "—", "Usuario y clave", "Todas", "Todas (equipo de tesis)"),
    ("Técnico de terreno", "Interna (web y terreno)", "Estado de nodos, enlaces y tramas", "Sitio y nodos; verificación con foto y GPS",
     "—", "Hoy entra como Analista", "Todas", "Quebradas asignadas"),
    ("Cliente privado", "Interna (web)", "Solo sus sensores", "Consultar", "—", "Usuario y clave", "Sus sensores", "Sus sensores"),
    ("Administrador del equipo", "Iniciador local", "Servidor, base, usuarios, simulación", "Crear usuarios, claves nuevas, encender y apagar",
     "—", "Solo desde 127.0.0.1", "—", "—"),
    ("Otra institución", "API", "Estaciones, estado, series y alertas sin acta", "Consultar", "CSV / JSON",
     "Clave de API con límite por minuto", "Todas", "Según convenio"),
    ("Gateway de borde", "Máquina", "—", "Enviar tramas a /central/bronze", "—", "Certificado de cliente (mTLS)",
     "Su quebrada", "Su quebrada"),
]

DECISIONES = [
    ("Quién recibe el registro del operador", "COGRID comunal, SENAPRED Coquimbo o ambos; canal y tiempo de respuesta",
     "Convenio o protocolo firmado con el COGRID de La Serena antes del piloto (pendiente en NORMATIVA.md §5)"),
    ("Quién opera el turno en temporada de lluvias", "Municipio, INACAP o turno mixto",
     "Turno municipal con apoyo técnico de INACAP; el sistema no reemplaza al operador"),
    ("Dónde corre la central", "PC de INACAP, servidor municipal o Huawei Cloud",
     "Huawei Cloud a nombre de la institución dueña de los datos para la demo y el piloto; PC local como respaldo"),
    ("Umbrales del sitio", "Los de referencia o los medidos",
     "Medir la sección del cauce y la cota de daño (MANUAL_SITIOS.md §4) antes de operar"),
    ("Uso del pronóstico", "Decidir con él o solo mirarlo",
     "Primera temporada en modo observación: decide la capa crítica; el pronóstico se compara con lo que pasó"),
    ("Ubicación y permiso del gateway", "Cerro Grande u otro punto con línea de vista y 4G",
     "Permiso del dueño del terreno, energía solar y recinto cerrado"),
    ("Espectro radioeléctrico", "Banda 915 MHz con o sin certificación del módulo",
     "Test Report del módulo y antena certificada (NORMATIVA.md §2)"),
    ("Uso de datos de CEAZA", "Uso académico o convenio", "Acuerdo escrito con CEAZA para el uso en la app y en la competencia"),
    ("Conservación del acta y de las alertas", "Meses o años",
     "Definir con asesoría jurídica: el acta guarda nombres de usuario (Ley 21.719)"),
    ("Mantención después del piloto", "Convenio INACAP, equipo municipal o empresa del equipo",
     "Compra Ágil (hasta 100 UTM) para 2 o 3 quebradas, con un responsable técnico nombrado"),
    ("Proceso actual (AS-IS)", "Supuesto o levantado",
     "Validar el proceso 00 en una reunión con el municipio, SENAPRED y vecinos de Santa Gracia"),
]

TOMADO = [
    ("Proceso actual antes del nuevo (AS-IS)", "Planilla Excel de la unidad municipal", "Proceso 00: cómo se avisa hoy una crecida", "hip"),
    ("BPMN generado por script, con visor", "22 procesos", "23 procesos en bpmn/, visor bpmn.html", "done"),
    ("Pantalla principal por rol y CRUD por entidad", "Vecino a Auditor; Categoría, Sector…", "Jefatura a Administrador; Usuario, Sitio, Nodo, Escenario", "done"),
    ("Contexto y dirección del dato (DFD 0 y 1)", "De la foto al indicador", "De la lluvia al acta", "done"),
    ("Matriz de roles con territorio", "Supervisor ve solo su sector", "Hoy todos ven todas las quebradas; se propone filtrar por comuna", "part"),
    ("Vistas 4+1 que describan el mismo sistema", "Lección de su proyecto anterior", "Se agregaron las piezas de Huawei a componentes y despliegue", "done"),
    ("Decisiones a cerrar con el cliente", "Municipio", "COGRID, SENAPRED, CEAZA y municipio", "done"),
    ("Captura con foto, GPS, hora y hash; cola sin conexión", "Reporte del vecino y check-in del inspector", "Proceso 05: verificación en terreno de un ROJO sin confirmar", "prop"),
]


def tabla_procesos() -> str:
    idx = json.loads((AQUI / "bpmn" / "index.json").read_text(encoding="utf-8"))
    filas = []
    for it in idx:
        n = it["file"][:2]
        nombre, cls = EST[it["estado"]]
        filas.append(f'<tr><td data-l="N.º">{n}</td><td data-l="Proceso"><a href="bpmn.html#bpmn-{n}">{e(it["title"])}</a></td>'
                     f'<td data-l="Estado"><span class="tag {cls}">{nombre}</span></td><td data-l="Nota">{e(it.get("nota", ""))}</td></tr>')
    cuenta = {k: sum(1 for it in idx if it["estado"] == k) for k in EST}
    resumen = " · ".join(f"{v[0]}: {cuenta[k]}" for k, v in EST.items())
    return (f'<p class="note">{len(idx)} procesos · {resumen}</p><div class="scroll"><table class="stack"><thead><tr><th>N.º</th>'
            '<th>Proceso</th><th>Estado</th><th>Nota</th></tr></thead><tbody>' + "".join(filas) + "</tbody></table></div>")


def tabla(cab, filas, cls="stack") -> str:
    h = "".join(f"<th>{e(c)}</th>" for c in cab)
    cuerpo = "".join("<tr>" + "".join(f'<td data-l="{e(c)}">{e(v)}</td>' for c, v in zip(cab, f)) + "</tr>" for f in filas)
    return f'<div class="scroll"><table class="{cls}"><thead><tr>{h}</tr></thead><tbody>{cuerpo}</tbody></table></div>'


ESTADOS = [("VERDE", "Sin alerta", "Seguimiento de rutina"),
           ("AMARILLO", "Alerta temprana preventiva", "Vigilar la quebrada y la previsión a 1 h"),
           ("ROJO", "Alerta roja", "Informar al encargado comunal; evaluar el Plan Comunal de Emergencia"),
           ("ROJO sin confirmar", "Alerta roja (sin confirmar)", "Verificar el sensor en terreno o por cámara antes de escalar"),
           ("GRIS", "Sin dato", "Revisar el enlace; usar las estaciones oficiales mientras tanto")]

ARQ = [("Quebrada", ["Nodos ESP32-S3 + SX1262", "Repetidor Reticulum", "Trama de 24 B firmada por nodo"]),
       ("Gateway de borde", ["Orange Pi AIpro · Ascend 310B", "Capa crítica: Kalman, reglas, pérdida de señal",
                             "Pronóstico MindSpore Lite (respaldo numpy)", "Semáforo LED local, cola e Iridium"]),
       ("Huawei Cloud · LA-Santiago", ["IoTDA: copia de estados y sombra del sitio", "ECS + RDS for PostgreSQL",
                                       "DCS for Redis · OBS", "ModelArts: entrena con MindSpore"]),
       ("Central y visualizador", ["FastAPI: /api/v1 y /api/datos/v1", "Bronce → Plata → Oro, XGBoost + SHAP",
                                   "React por rol, español e inglés", "Acta del COGRID encadenada con HMAC"])]


def pagina() -> str:
    css = (AQUI / "_estilo.css").read_text(encoding="utf-8")
    arq = "".join(f'<div class="cls"><h4>{e(t)}</h4><ul>' + "".join(f"<li>{e(x)}</li>" for x in xs) + "</ul></div>"
                  for t, xs in ARQ)
    tomado = "".join(f'<tr><td data-l="Artefacto">{e(a)}</td><td data-l="En FichaDelVecino">{e(b)}</td>'
                     f'<td data-l="En ViQu-Huawei">{e(c)}</td><td data-l="Estado"><span class="tag {k}">'
                     f'{ {"done": "Hecho", "part": "Parcial", "prop": "Propuesto", "hip": "Hipótesis"}[k] }</span></td></tr>'
                     for a, b, c, k in TOMADO)
    return f'''<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ViQu-Huawei: diseño</title>
<style>
{css}</style>
</head>
<body>
<header class="band">
<h1>ViQu-Huawei: diseño del sistema</h1>
<p class="lead">Cómo fluye el dato desde la quebrada hasta el acta del COGRID, quién hace cada paso, qué ve cada rol y
qué falta acordar con el municipio antes de instalar en terreno. ViQu sugiere y registra: no declara alertas ni avisa
a la población (Ley 21.364).</p>
<p class="note">Método tomado del diseño de FichaDelVecino: proceso actual, procesos BPMN por rol y por entidad,
dirección del dato y decisiones a cerrar. Cada proceso indica si está implementado, si es parcial, si es una
propuesta o si es una hipótesis a validar.</p>
</header>
<nav class="scroll" aria-label="Secciones">
<a href="#tomado">Qué se tomó</a><a href="#contexto">Contexto</a><a href="#dato">Dirección del dato</a>
<a href="#procesos">Procesos BPMN</a><a href="#estados">Estados</a><a href="#roles">Roles</a>
<a href="#arquitectura">Arquitectura</a><a href="#decisiones">Decisiones</a><a href="#archivos">Archivos</a>
</nav>
<main>
<section id="tomado" class="band">
<h2>Qué se tomó de FichaDelVecino</h2>
<p>FichaDelVecino diseñó todo antes de programar. ViQu-Huawei ya está programado, así que aquí el método sirve para
revisar lo hecho y dejar claro qué falta.</p>
<div class="scroll"><table class="stack"><thead><tr><th>Artefacto</th><th>En FichaDelVecino</th><th>En ViQu-Huawei</th><th>Estado</th></tr></thead><tbody>{tomado}</tbody></table></div>
</section>
<section id="contexto" class="band">
<h2>Contexto (nivel 0): quién entrega y quién recibe datos</h2>
<p>El sistema es una sola caja. A la izquierda, quien le entrega datos; a la derecha, quien los recibe. En azul, el
camino que lleva a una alerta.</p>
<figure class="wide">{dfd0()}<figcaption>No hay flecha hacia la población: los avisos oficiales los da SENAPRED. La fuente
editable es <code>diagramas/contexto_dfd0.puml</code>.</figcaption></figure>
</section>
<section id="dato" class="band">
<h2>Dirección del dato (nivel 1): de la lluvia al acta</h2>
<p>Cada columna es un proceso. Arriba, quién le entrega el dato; abajo, dónde queda guardado.</p>
<figure class="wide">{dfd1()}<figcaption>Los procesos 1 a 3 corren en la quebrada y siguen funcionando si se corta el
enlace. Fuente editable: <code>diagramas/flujo_dfd1.puml</code>.</figcaption></figure>
</section>
<section id="procesos" class="band">
<h2>Procesos BPMN</h2>
<p>Ábrelos en el <a href="bpmn.html">visor de procesos</a>. Los archivos son BPMN 2.0 estándar: también se abren en
bpmn.io o Camunda Modeler y se importan en Bizagi Modeler.</p>
{tabla_procesos()}
</section>
<section id="estados" class="band">
<h2>Estados de la alerta</h2>
<p>Los decide la capa crítica del gateway con reglas deterministas. El pronóstico de borde no cambia el estado: lo
anticipa y lo explica. Diagrama: <code>diagramas/estados_alerta.puml</code>.</p>
{tabla(["Estado", "Nombre en SENAPRED", "Acción sugerida al operador"], ESTADOS)}
</section>
<section id="roles" class="band">
<h2>Roles, vistas y permisos</h2>
<p>Hoy cada rol ve todas las quebradas. Para más de una comuna o un gateway con varias quebradas, se propone sumar el
territorio a cada permiso: un operador del COGRID de La Serena no ve las quebradas de otra comuna.</p>
{tabla(["Rol", "Vista", "Ve", "Puede", "Exporta", "Acceso", "Territorio hoy", "Territorio propuesto"], ROLES)}
<p class="note">Fuente del rol y sus vistas: <code>comun/usuarios.py</code> (VISTAS_POR_ROL) y
<code>central/api_v1.py</code> (exige). No hay rol público: la ley reserva el aviso a la población a SENAPRED.
Propuesto también: segundo factor para Jefatura y COGRID.</p>
</section>
<section id="arquitectura" class="band">
<h2>Arquitectura con las piezas de Huawei</h2>
<p>La nube es opcional: el gateway decide sin ella y la central también corre en un PC.</p>
<div class="grid">{arq}</div>
<p class="note">Diagramas: <code>diagramas/componentes_huawei.puml</code> y <code>diagramas/despliegue_huawei.puml</code>.
Las mismas piezas se agregaron a <code>docs/ingenieria/02_DISENO_UML.md</code> (§1, §2 y §7). La ruta Ascend no se
ha probado en una placa.</p>
</section>
<section id="decisiones" class="band">
<h2>Decisiones a cerrar antes de instalar en terreno</h2>
{tabla(["Decisión", "Opciones", "Recomendación"], DECISIONES)}
</section>
<section id="archivos" class="band">
<h2>Archivos de esta carpeta</h2>
<ul>
<li><code>index.html</code>: esta página (la arma <code>_pagina.py</code>).</li>
<li><code>bpmn.html</code> y <code>bpmn/</code>: visor y 23 procesos BPMN 2.0 (los arma <code>bpmn/_generar_bpmn.py</code>).</li>
<li><code>diagramas/</code>: fuentes PlantUML de contexto, dirección del dato, casos de uso, estados, componentes y despliegue.</li>
</ul>
<p>Para verla con el visor de procesos: <code>python -m http.server 4181 --directory diseno</code> y abrir
<code>http://localhost:4181</code> (el visor carga bpmn-js desde unpkg.com: necesita Internet).</p>
</section>
</main>
</body>
</html>
'''


if __name__ == "__main__":
    (AQUI / "index.html").write_text(pagina(), encoding="utf-8", newline="\n")
    print("index.html listo")
