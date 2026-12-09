"""Motor de dibujo BPMN 2.0 con diagrama (DI): arma el XML y la posición de cada figura.

Tomado del diseño del proyecto FichaDelVecino (bpmn/_generar_bpmn.py), sin cambios en el
dibujo. Los procesos de ViQu están en _generar_bpmn.py.

Especificación de nodos: (id, tipo, nombre, carril, columna, fila)
  tipos: start, starttimer, startmsg, end, user, service, sub, gw, timer, msg
Especificación de flujos: (origen, destino, etiqueta, opciones)
  opciones: "h" = salir horizontal desde la compuerta; "up" = volver por el
  canal superior del carril destino.
"""
import os
from xml.sax.saxutils import escape

COLW, ROWH, PAD, BOT = 170, 100, 40, 20
X0 = 195  # centro x de la columna 0
SIZE = {"start": (36, 36), "starttimer": (36, 36), "startmsg": (36, 36), "end": (36, 36),
        "timer": (36, 36), "msg": (36, 36), "gw": (50, 50),
        "user": (120, 60), "service": (120, 60), "sub": (120, 60)}


def build(pid, title, lanes, nodes, flows):
    nd = {}
    for n in nodes:
        nid, typ, name, lane, col = n[:5]
        row = n[5] if len(n) > 5 else 0
        nd[nid] = dict(id=nid, typ=typ, name=name, lane=lane, col=col, row=row)
    # alturas de carril
    tops, cur = [], 20
    lane_rows = []
    for li, _ in enumerate(lanes):
        rows = [n["row"] for n in nd.values() if n["lane"] == li] or [0]
        lane_rows.append((min(rows), max(rows)))
        tops.append(cur)
        cur += PAD + (max(rows) - min(rows) + 1) * ROWH + BOT
    total_h = cur - 20
    maxcol = max(n["col"] for n in nd.values())
    total_w = 60 + (maxcol + 1) * COLW + 40
    for n in nd.values():
        mn = lane_rows[n["lane"]][0]
        n["cx"] = X0 + n["col"] * COLW
        n["cy"] = tops[n["lane"]] + PAD + (n["row"] - mn) * ROWH + ROWH // 2
        n["w"], n["h"] = SIZE[n["typ"]]

    def L(n): return (n["cx"] - n["w"] // 2, n["cy"])
    def R(n): return (n["cx"] + n["w"] // 2, n["cy"])
    def T(n): return (n["cx"], n["cy"] - n["h"] // 2)
    def B(n): return (n["cx"], n["cy"] + n["h"] // 2)

    edges = []
    for i, f in enumerate(flows):
        s, t = nd[f[0]], nd[f[1]]
        label = f[2] if len(f) > 2 else ""
        opt = f[3] if len(f) > 3 else ""
        if t["col"] > s["col"] and s["cy"] == t["cy"]:
            pts = [R(s), L(t)]
        elif t["col"] == s["col"]:
            pts = [B(s), T(t)] if t["cy"] > s["cy"] else [T(s), B(t)]
        elif t["col"] > s["col"]:
            if s["typ"] == "gw" and "h" not in opt:
                p0 = B(s) if t["cy"] > s["cy"] else T(s)
                pts = [p0, (s["cx"], t["cy"]), L(t)]
            else:
                x1 = t["cx"] - 85  # centro del pasillo entre columnas
                pts = [R(s), (x1, s["cy"]), (x1, t["cy"]), L(t)]
        else:  # vuelve hacia atrás
            if "up" in opt or t["lane"] == s["lane"]:
                ch = tops[t["lane"]] + 15
                pts = [T(s), (s["cx"], ch), (t["cx"], ch), T(t)]
            elif t["lane"] < s["lane"]:
                ch = tops[s["lane"]] + 15
                pts = [T(s), (s["cx"], ch), (t["cx"], ch), B(t)]
            else:
                ch = tops[t["lane"]] + 15
                pts = [B(s), (s["cx"], ch), (t["cx"], ch), T(t)]
        edges.append(dict(id=f"{pid}_f{i+1}", s=s["id"], t=t["id"], name=label, pts=pts))

    for n in nd.values():
        n["in"] = [e["id"] for e in edges if e["t"] == n["id"]]
        n["out"] = [e["id"] for e in edges if e["s"] == n["id"]]

    tag = {"start": "startEvent", "starttimer": "startEvent", "startmsg": "startEvent",
           "end": "endEvent", "user": "userTask", "service": "serviceTask", "sub": "subProcess",
           "gw": "exclusiveGateway", "timer": "intermediateCatchEvent", "msg": "intermediateCatchEvent"}
    x = []
    a = x.append
    a('<?xml version="1.0" encoding="UTF-8"?>')
    a('<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL" '
      'xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI" '
      'xmlns:dc="http://www.omg.org/spec/DD/20100524/DC" '
      'xmlns:di="http://www.omg.org/spec/DD/20100524/DI" '
      f'id="def_{pid}" targetNamespace="http://inacap.cl/ficha-del-vecino" '
      'exporter="Ficha del Vecino - generador" exporterVersion="1.0">')
    a(f'  <bpmn:collaboration id="col_{pid}">')
    a(f'    <bpmn:participant id="pool_{pid}" name="{escape(title)}" processRef="proc_{pid}" />')
    a('  </bpmn:collaboration>')
    a(f'  <bpmn:process id="proc_{pid}" name="{escape(title)}" isExecutable="false">')
    a(f'    <bpmn:laneSet id="ls_{pid}">')
    for li, ln in enumerate(lanes):
        a(f'      <bpmn:lane id="{pid}_lane{li}" name="{escape(ln)}">')
        for n in nd.values():
            if n["lane"] == li:
                a(f'        <bpmn:flowNodeRef>{n["id"]}</bpmn:flowNodeRef>')
        a('      </bpmn:lane>')
    a('    </bpmn:laneSet>')
    for n in nd.values():
        tg = tag[n["typ"]]
        a(f'    <bpmn:{tg} id="{n["id"]}" name="{escape(n["name"])}">')
        for e in n["in"]:
            a(f'      <bpmn:incoming>{e}</bpmn:incoming>')
        for e in n["out"]:
            a(f'      <bpmn:outgoing>{e}</bpmn:outgoing>')
        if n["typ"] in ("starttimer", "timer"):
            a(f'      <bpmn:timerEventDefinition id="{n["id"]}_def" />')
        if n["typ"] in ("startmsg", "msg"):
            a(f'      <bpmn:messageEventDefinition id="{n["id"]}_def" />')
        a(f'    </bpmn:{tg}>')
    for e in edges:
        a(f'    <bpmn:sequenceFlow id="{e["id"]}" name="{escape(e["name"])}" sourceRef="{e["s"]}" targetRef="{e["t"]}" />')
    a('  </bpmn:process>')
    a(f'  <bpmndi:BPMNDiagram id="dia_{pid}">')
    a(f'    <bpmndi:BPMNPlane id="pl_{pid}" bpmnElement="col_{pid}">')
    a(f'      <bpmndi:BPMNShape id="pool_{pid}_di" bpmnElement="pool_{pid}" isHorizontal="true">')
    a(f'        <dc:Bounds x="20" y="20" width="{total_w}" height="{total_h}" />')
    a('      </bpmndi:BPMNShape>')
    for li, _ in enumerate(lanes):
        lh = (tops[li + 1] if li + 1 < len(lanes) else 20 + total_h) - tops[li]
        a(f'      <bpmndi:BPMNShape id="{pid}_lane{li}_di" bpmnElement="{pid}_lane{li}" isHorizontal="true">')
        a(f'        <dc:Bounds x="50" y="{tops[li]}" width="{total_w - 30}" height="{lh}" />')
        a('      </bpmndi:BPMNShape>')
    for n in nd.values():
        extra = ' isExpanded="false"' if n["typ"] == "sub" else (' isMarkerVisible="true"' if n["typ"] == "gw" else "")
        bx, by = n["cx"] - n["w"] // 2, n["cy"] - n["h"] // 2
        a(f'      <bpmndi:BPMNShape id="{n["id"]}_di" bpmnElement="{n["id"]}"{extra}>')
        a(f'        <dc:Bounds x="{bx}" y="{by}" width="{n["w"]}" height="{n["h"]}" />')
        if n["typ"] == "gw" and n["name"]:
            a(f'        <bpmndi:BPMNLabel><dc:Bounds x="{n["cx"] - 105}" y="{n["cy"] - 66}" width="80" height="34" /></bpmndi:BPMNLabel>')
        elif SIZE[n["typ"]][0] == 36 and n["name"]:
            a(f'        <bpmndi:BPMNLabel><dc:Bounds x="{n["cx"] - 50}" y="{n["cy"] + 22}" width="100" height="28" /></bpmndi:BPMNLabel>')
        a('      </bpmndi:BPMNShape>')
    for e in edges:
        a(f'      <bpmndi:BPMNEdge id="{e["id"]}_di" bpmnElement="{e["id"]}">')
        for (px, py) in e["pts"]:
            a(f'        <di:waypoint x="{px}" y="{py}" />')
        if e["name"]:
            (x1, y1), (x2, y2) = e["pts"][-2], e["pts"][-1]
            if y1 == y2:
                lx, ly = min(x1, x2) + 6, y1 - 18
            else:
                lx, ly = x1 + 5, (y1 + y2) // 2 - 7
            a(f'        <bpmndi:BPMNLabel><dc:Bounds x="{lx}" y="{ly}" width="60" height="14" /></bpmndi:BPMNLabel>')
        a('      </bpmndi:BPMNEdge>')
    a('    </bpmndi:BPMNPlane>')
    a('  </bpmndi:BPMNDiagram>')
    a('</bpmn:definitions>')
    return "\n".join(x)


# ---------------------------------------------------------------- patrones

def principal(pid, rol, login, inicio, opciones):
    nodes = [("s", "start", "", 0, 0), ("t1", "user", "Ingresar a la aplicación", 0, 1),
             ("login", "sub", login, 0, 2), ("t2", "service", inicio, 0, 3),
             ("g1", "gw", "¿Qué desea hacer?", 0, 4)]
    flows = [("s", "t1"), ("t1", "login"), ("login", "t2"), ("t2", "g1")]
    for i, op in enumerate(opciones):
        nodes.append((f"o{i}", "sub", op, 0, 5, i))
        flows.append(("g1", f"o{i}"))
    nodes += [("g2", "gw", "¿Otra acción?", 0, 6), ("logout", "sub", "Cerrar sesión", 0, 7),
              ("e", "end", "", 0, 8)]
    for i, _ in enumerate(opciones):
        flows.append((f"o{i}", "g2"))
    flows += [("g2", "g1", "Sí"), ("g2", "logout", "No"), ("logout", "e")]
    return (pid, f"Principal {rol}", [rol], nodes, flows)


def crud(pid, entidad, formulario, validar, regla, bloqueo, actor="Administrador"):
    nodes = [
        ("s", "start", "", 0, 0), ("t1", "user", f"Abrir CRUD {entidad}", 0, 1),
        ("t2", "service", f"Listar {entidad.lower()} con filtros", 1, 2),
        ("g1", "gw", "¿Qué acción?", 0, 3), ("ev", "end", "", 0, 3, -1),
        ("t3", "user", f"Crear: {formulario}", 0, 4, 0),
        ("t4", "user", "Modificar: seleccionar y editar", 0, 4, 1),
        ("t5", "user", "Seleccionar y pedir desactivar", 0, 4, 2),
        ("t6", "service", validar, 1, 5, 0),
        ("g2", "gw", "¿Datos válidos?", 1, 6, 0),
        ("t8", "service", "Guardar y registrar en bitácora", 1, 7, 0),
        ("t9", "service", "Mostrar confirmación", 1, 8, 0),
        ("e2", "end", "", 0, 9),
        ("g3", "gw", regla, 1, 6, 2),
        ("t10", "service", bloqueo, 1, 7, 2), ("e3", "end", "", 1, 8, 2),
        ("t11", "service", "Desactivar (no se borra) y registrar en bitácora", 1, 7, 3),
        ("e4", "end", "", 1, 8, 3),
    ]
    flows = [("s", "t1"), ("t1", "t2"), ("t2", "g1"), ("g1", "ev", "Salir"),
             ("g1", "t3", "Crear"), ("g1", "t4", "Modificar"), ("g1", "t5", "Desactivar"),
             ("t3", "t6"), ("t4", "t6"), ("t6", "g2"), ("g2", "t3", "No", "up"),
             ("g2", "t8", "Sí"), ("t8", "t9"), ("t9", "e2"), ("t5", "g3"),
             ("g3", "t10", "Sí"), ("t10", "e3"), ("g3", "t11", "No"), ("t11", "e4")]
    return (pid, f"CRUD {entidad}", [actor, "Sistema"], nodes, flows)


# ---------------------------------------------------------------- procesos
