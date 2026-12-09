"""Genera los diagramas BPMN 2.0 de ViQu-Huawei (uno por proceso) y su índice.

Uso:  python _generar_bpmn.py        (desde esta carpeta o con la ruta completa)
Crea un .bpmn por proceso en esta carpeta e index.json con el título y el estado de cada uno. Son BPMN 2.0 estándar:
se abren en ../bpmn.html, en bpmn.io o en Camunda Modeler y se pueden importar en Bizagi Modeler. Para cambiar un
proceso, edite su especificación abajo y vuelva a ejecutar el script.

Estado de cada proceso (se muestra en el visor):
  hipotesis    describe cómo se trabaja hoy, sin ViQu: validar con el municipio, SENAPRED y los vecinos
  implementado lo hace el código de ViQu-Huawei hoy
  parcial      una parte existe en el código; el resto es la propuesta
  propuesto    diseño para después de la competencia; no hay código
"""
import json
import os

from _motor_bpmn import build, crud, principal

P = []          # (pid, título, carriles, nodos, flujos, estado, nota)


def agregar(proc, estado, nota=""):
    P.append((*proc, estado, nota))


# ------------------------------------------------------------------ 00 · cómo es hoy

agregar(("00_aviso_hoy_sin_viqu", "Aviso de crecida hoy, sin ViQu (hipótesis a validar)",
         ["Vecinos de la quebrada", "DMC / DGA", "SENAPRED regional", "Municipio (encargado de emergencias / COGRID)",
          "Bomberos / Carabineros"],
         [("s", "start", "Sistema frontal pronosticado", 1, 0), ("t1", "service", "Emitir aviso o alerta meteorológica regional", 1, 1),
          ("t2", "user", "Declarar alerta temprana preventiva para la región", 2, 2),
          ("t3", "user", "Activar el turno y recorrer las quebradas conocidas", 3, 3),
          ("s2", "start", "Llueve en la cabecera", 0, 3),
          ("v1", "user", "Ver u oír la crecida (sin instrumentos)", 0, 4),
          ("v2", "user", "Llamar al 132 / 133 o al municipio, o avisar por chat", 0, 5),
          ("b1", "user", "Acudir y verificar en terreno", 4, 6),
          ("g1", "gw", "¿Hay daño o riesgo para personas?", 3, 7),
          ("m1", "user", "Pedir a SENAPRED alerta roja o evacuación", 3, 8),
          ("x1", "user", "Declarar alerta roja y enviar mensaje SAE", 2, 9), ("e1", "end", "Respuesta en curso", 2, 10),
          ("m2", "user", "Seguimiento por llamadas", 3, 8, 1), ("e2", "end", "", 3, 9, 1)],
         [("s", "t1"), ("t1", "t2"), ("t2", "t3"), ("t3", "g1"), ("s2", "v1"), ("v1", "v2"), ("v2", "b1"), ("b1", "g1"),
          ("g1", "m1", "Sí", "h"), ("g1", "m2", "No"), ("m1", "x1"), ("x1", "e1"), ("m2", "e2")]),
        "hipotesis", "El aviso llega cuando alguien ve el agua. Entre la lluvia en la cabecera y la verificación no hay "
                     "datos de la quebrada: ese es el hueco que cubre ViQu.")

# ------------------------------------------------------------------ 01 · ciclo de la alerta (proceso propuesto)

agregar(("01_ciclo_de_la_alerta", "Ciclo de la alerta con ViQu (de la medición al cierre del evento)",
         ["Nodos sensores", "Gateway de borde (Orange Pi AIpro)", "Central ViQu", "Operador COGRID",
          "Jefatura / encargado comunal", "SENAPRED", "Técnico de terreno"],
         [("s", "starttimer", "Cada 5 min, o al instante si hay evento", 0, 0),
          ("n1", "service", "Medir nivel, lluvia, vibración y cable", 0, 1),
          ("n2", "service", "Enviar trama firmada por LoRa (Reticulum)", 0, 2),
          ("w1", "service", "Verificar firma y secuencia", 1, 3),
          ("w2", "service", "Capa crítica: Kalman, reglas y pérdida de señal", 1, 4),
          ("w3", "service", "Pronóstico de borde 15–120 min con explicación (Ascend)", 1, 5),
          ("w4", "gw", "¿Cambió el estado?", 1, 6), ("e0", "end", "Sigue la vigilancia", 1, 7, 1),
          ("w5", "service", "Semáforo local y reenvío mTLS (copia a IoTDA)", 1, 7),
          ("c1", "service", "Registrar la alerta encadenada y mostrar el protocolo", 2, 8),
          ("o1", "user", "Revisar estado, pronóstico y explicación", 3, 9),
          ("o2", "gw", "¿ROJO sin confirmar?", 3, 10),
          ("t1", "sub", "Verificación en terreno o por cámara", 6, 11),
          ("o3", "gw", "¿Crecida confirmada?", 3, 12),
          ("o4", "user", "Registrar falsa alarma en el acta", 3, 13, 1), ("e1", "end", "", 3, 14, 1),
          ("j1", "user", "Evaluar el Plan Comunal de Emergencia y anotar la decisión", 4, 13),
          ("x1", "user", "Declarar la alerta oficial y, si corresponde, evacuar", 5, 14),
          ("c2", "service", "Seguir nivel y pronóstico hasta volver a VERDE", 2, 15),
          ("j2", "user", "Cerrar el evento en el acta e informar", 4, 16), ("e2", "end", "Evento cerrado", 4, 17)],
         [("s", "n1"), ("n1", "n2"), ("n2", "w1"), ("w1", "w2"), ("w2", "w3"), ("w3", "w4"),
          ("w4", "e0", "No"), ("w4", "w5", "Sí", "h"), ("w5", "c1"), ("c1", "o1"), ("o1", "o2"),
          ("o2", "t1", "Sí"), ("o2", "o3", "No", "h"), ("t1", "o3"),
          ("o3", "o4", "No"), ("o4", "e1"), ("o3", "j1", "Sí"), ("j1", "x1"), ("x1", "c2"), ("c2", "j2"), ("j2", "e2")]),
        "parcial", "ViQu sugiere y registra; no declara alertas ni ordena evacuaciones (Ley 21.364). Hasta el registro "
                   "en el acta está implementado; la coordinación con SENAPRED y el cierre formal deben acordarse con "
                   "el COGRID comunal.")

# ------------------------------------------------------------------ 02 a 05 · procesos del campo

agregar(("02_envio_de_trama", "Envío de una trama del nodo a la central (con y sin enlace)",
         ["Nodo sensor", "Gateway de borde", "Central ViQu"],
         [("s", "start", "", 0, 0), ("n1", "service", "Leer sensores y armar la trama de 24 B", 0, 1),
          ("n2", "service", "Firmar con la clave del nodo y número de secuencia", 0, 2),
          ("n3", "service", "Transmitir por LoRa (directo o por repetidor)", 0, 3),
          ("g1", "gw", "¿Firma y secuencia válidas?", 1, 4),
          ("q1", "service", "Dejar en cuarentena con el motivo", 1, 5, 1), ("e1", "end", "", 1, 6, 1),
          ("w1", "service", "Guardar en Bronce local (Parquet)", 1, 5),
          ("g2", "gw", "¿Hay enlace con la central?", 1, 6),
          ("w2", "service", "Acumular en la cola (estado por Iridium si es urgente)", 1, 7, 1),
          ("i1", "msg", "Enlace recuperado", 1, 8, 1),
          ("w3", "service", "Reenviar por HTTPS con mTLS 1.3", 1, 9),
          ("c1", "service", "Recibir en /central/bronze con certificado de cliente", 2, 10),
          ("c2", "service", "Plata y Oro: validar, filtrar y serie de 5 min", 2, 11), ("e2", "end", "", 2, 12)],
         [("s", "n1"), ("n1", "n2"), ("n2", "n3"), ("n3", "g1"), ("g1", "q1", "No"), ("q1", "e1"),
          ("g1", "w1", "Sí", "h"), ("w1", "g2"), ("g2", "w2", "No"), ("w2", "i1"), ("i1", "w3"),
          ("g2", "w3", "Sí", "h"), ("w3", "c1"), ("c1", "c2"), ("c2", "e2")]),
        "implementado", "gateway/ingesta.py, gateway/reenvio.py, gateway/enlace.py y central/carga.py.")

agregar(("03_pronostico_de_borde", "Pronóstico en el borde con Ascend (y respaldo sin NPU)",
         ["Gateway de borde", "Motor de inferencia", "Huawei Cloud IoTDA"],
         [("s", "start", "Al iniciar el gateway", 0, 0), ("t1", "service", "Cargar el perfil y la calibración del sitio", 0, 1),
          ("g1", "gw", "¿NPU Ascend y borde.mindir?", 1, 2),
          ("a1", "service", "MindSpore Lite sobre Ascend (CANN)", 1, 3),
          ("g2", "gw", "¿MindSpore Lite para CPU?", 1, 3, 1),
          ("a2", "service", "MindSpore Lite en CPU", 1, 4, 1),
          ("a3", "service", "numpy con borde.npz (misma salida)", 1, 4, 2),
          ("t2", "service", "Por cada trama: variables del sitio", 0, 5),
          ("t3", "service", "Inferir 15, 30, 60 y 120 min", 1, 6),
          ("t4", "service", "Explicar con gradientes integrados", 1, 7),
          ("t5", "service", "Adjuntar al estado (no cambia el semáforo)", 0, 8),
          ("g3", "gw", "¿IoTDA configurado?", 0, 9),
          ("h1", "service", "Publicar propiedades del dispositivo", 2, 10), ("e1", "end", "", 2, 11),
          ("e2", "end", "", 0, 10, 1)],
         [("s", "t1"), ("t1", "g1"), ("g1", "a1", "Sí", "h"), ("g1", "g2", "No"), ("g2", "a2", "Sí", "h"),
          ("g2", "a3", "No"), ("a1", "t2"), ("a2", "t2"), ("a3", "t2"), ("t2", "t3"), ("t3", "t4"), ("t4", "t5"),
          ("t5", "g3"), ("g3", "h1", "Sí"), ("h1", "e1"), ("g3", "e2", "No")]),
        "parcial", "gateway/inferencia_borde.py y gateway/huawei_iotda.py. La ruta Ascend no se ha probado en una placa: "
                   "si falla, vuelve a numpy.")

agregar(("04_perdida_de_senal", "Pérdida de señal como evidencia",
         ["Gateway de borde", "Operador COGRID"],
         [("s", "starttimer", "Revisión periódica de nodos", 0, 0),
          ("t1", "service", "Detectar un nodo sin tramas más allá de su plazo", 0, 1),
          ("g1", "gw", "¿Llovía o el pronóstico daba rojo?", 0, 2),
          ("t2", "service", "Marcar GRIS: sin dato confiable", 0, 3, 2),
          ("o1", "user", "Pedir revisión técnica del enlace", 1, 4, 2), ("e1", "end", "", 1, 5, 2),
          ("g2", "gw", "¿El repetidor o el nodo vecino también calla?", 0, 3),
          ("t3", "service", "ROJO por pérdida de señal, sin confirmar (posible corte por tormenta)", 0, 4),
          ("o2", "sub", "Verificar en terreno antes de escalar", 1, 5), ("e2", "end", "", 1, 6),
          ("t4", "service", "ROJO por pérdida de señal: el flujo pudo destruir el sensor", 0, 5, 1),
          ("o3", "user", "Seguir los pasos de alerta roja", 1, 6, 1), ("e3", "end", "", 1, 7, 1)],
         [("s", "t1"), ("t1", "g1"), ("g1", "t2", "No"), ("t2", "o1"), ("o1", "e1"), ("g1", "g2", "Sí", "h"),
          ("g2", "t3", "Sí", "h"), ("t3", "o2"), ("o2", "e2"), ("g2", "t4", "No"), ("t4", "o3"), ("o3", "e3")]),
        "implementado", "gateway/capa_critica.py.")

agregar(("05_verificacion_en_terreno", "Verificación en terreno de un ROJO sin confirmar (check-in del técnico)",
         ["Operador COGRID", "Técnico de terreno", "App de terreno / central"],
         [("s", "start", "", 0, 0), ("o1", "user", "Asignar la verificación al técnico de turno", 0, 1),
          ("t1", "user", "Recibir el aviso y salir al punto", 1, 2),
          ("t2", "user", "Check-in: foto, GPS y hora", 1, 3),
          ("a1", "service", "Sellar hora, coordenadas y hash", 2, 4),
          ("g1", "gw", "¿A 50 m o menos del sensor?", 2, 5),
          ("t3", "user", "Acercarse o justificar la distancia", 1, 6, 1),
          ("t4", "user", "Informar: crecida, falla del sensor o sin novedad", 1, 6),
          ("g2", "gw", "¿Hay conexión?", 2, 7),
          ("a2", "service", "Guardar en cola local cifrada", 2, 8, 1), ("i1", "msg", "Conexión recuperada", 2, 9, 1),
          ("a3", "service", "Adjuntar al evento y al acta", 2, 10),
          ("o2", "user", "Confirmar o descartar el rojo", 0, 11), ("e1", "end", "", 0, 12)],
         [("s", "o1"), ("o1", "t1"), ("t1", "t2"), ("t2", "a1"), ("a1", "g1"), ("g1", "t3", "No"), ("t3", "t2", "", "up"),
          ("g1", "t4", "Sí"), ("t4", "g2"), ("g2", "a2", "No"), ("a2", "i1"), ("i1", "a3"), ("g2", "a3", "Sí", "h"),
          ("a3", "o2"), ("o2", "e1")]),
        "propuesto", "Idea tomada de FichaDelVecino. Da evidencia de terreno para validar el modelo (crítica del evaluador externo).")

# ------------------------------------------------------------------ 06 a 08 · acceso e instalación

agregar(("06_inicio_de_sesion", "Inicio de sesión por rol",
         ["Usuario", "Visualizador", "Central ViQu"],
         [("s", "start", "", 0, 0), ("u1", "user", "Abrir el visualizador o el iniciador", 0, 1),
          ("c0", "gw", "¿Hay usuarios creados?", 2, 2),
          ("c4", "service", "Modo prototipo: elegir rol sin clave, solo desde el propio equipo", 2, 3, 1),
          ("v1", "user", "Escribir usuario y clave", 1, 3),
          ("c1", "service", "Verificar la clave (PBKDF2, 200.000 iteraciones)", 2, 4),
          ("g1", "gw", "¿Correcta?", 2, 5),
          ("c2", "service", "Error genérico (no dice si falló el usuario o la clave)", 2, 6, 1), ("e1", "end", "", 2, 7, 1),
          ("c3", "service", "Crear la sesión con el rol", 2, 6),
          ("v2", "service", "Mostrar solo las vistas del rol", 1, 7), ("e2", "end", "", 1, 8)],
         [("s", "u1"), ("u1", "c0"), ("c0", "v1", "Sí"), ("c0", "c4", "No"), ("c4", "v2"), ("v1", "c1"), ("c1", "g1"),
          ("g1", "c2", "No"), ("c2", "e1"), ("g1", "c3", "Sí", "h"), ("c3", "v2"), ("v2", "e2")]),
        "implementado", "POST /api/v1/sesion (central/api_v1.py, comun/usuarios.py).")

agregar(("07_cerrar_sesion", "Cerrar sesión",
         ["Usuario", "Central ViQu", "Visualizador"],
         [("s", "start", "", 0, 0), ("u1", "user", "Elegir «Salir»", 0, 1),
          ("c1", "service", "Invalidar la sesión (POST /sesion/salir)", 1, 2),
          ("v1", "service", "Volver a la portada sin datos en pantalla", 2, 3), ("e", "end", "", 2, 4)],
         [("s", "u1"), ("u1", "c1"), ("c1", "v1"), ("v1", "e")]),
        "implementado")

agregar(("08_instalacion", "Instalación en un equipo nuevo",
         ["Usuario", "Instalador", "Sistema operativo"],
         [("s", "start", "", 0, 0), ("u1", "user", "Doble clic en «Instalar ViQu-Huawei.cmd»", 0, 1),
          ("i1", "service", "Revisión previa: 64 bits, Internet, winget", 1, 2),
          ("g1", "gw", "¿Falta algo?", 1, 3),
          ("i2", "service", "Marcarlo con ✗ y dar el enlace de descarga", 1, 4, 1), ("e1", "end", "", 1, 5, 1),
          ("i3", "service", "Python 3.12+ y librerías en un entorno propio", 1, 4),
          ("i4", "service", "Revisión completa (verificar.py)", 1, 5),
          ("o1", "service", "Instalar PostgreSQL 17 con winget si falta", 2, 6),
          ("i5", "service", "Claves al azar, usuario vigia_huawei y bases", 1, 7),
          ("i6", "service", "Cargar la historia y copiar los modelos (no entrena)", 1, 8),
          ("i7", "service", "Un usuario por rol con clave al azar", 1, 9),
          ("u2", "user", "Anotar las claves y abrir «Abrir ViQu-Huawei.exe»", 0, 10), ("e2", "end", "", 0, 11)],
         [("s", "u1"), ("u1", "i1"), ("i1", "g1"), ("g1", "i2", "Sí"), ("i2", "e1"), ("g1", "i3", "No", "h"),
          ("i3", "i4"), ("i4", "o1"), ("o1", "i5"), ("i5", "i6"), ("i6", "i7"), ("i7", "u2"), ("u2", "e2")]),
        "implementado", "Instalar ViQu-Huawei.cmd, lanzador/verificar.py y lanzador/instalar.py.")

# ------------------------------------------------------------------ 09 a 14 · pantalla principal por rol

LOGIN = "Inicio de sesión"
agregar(principal("09_principal_jefatura", "Jefatura", LOGIN, "Mostrar el resumen y la decisión pendiente",
                  ["Revisar la vista COGRID", "Registrar la decisión en el acta", "Gestión: escenarios y beneficio"]),
        "implementado", "Vistas: jefatura, cogrid y gestión.")
agregar(principal("10_principal_cogrid", "COGRID", LOGIN, "Mostrar semáforo, mapa y pronóstico",
                  ["Seguir el protocolo sugerido", "Registrar una acción en el acta", "Pedir verificación en terreno"]),
        "parcial", "La verificación en terreno (proceso 05) es propuesta.")
agregar(principal("11_principal_cientifico", "Científico", LOGIN, "Mostrar series y calidad del dato",
                  ["Auditoría de alertas", "Trazabilidad del dato", "Modelo de borde: métricas y latencia"]),
        "implementado")
agregar(principal("12_principal_analista", "Analista", LOGIN, "Mostrar el panel de datos",
                  ["Auditoría y accesos", "Trazabilidad", "Gestión (lectura)", "Diagnóstico del tesista (lectura)"]),
        "implementado")
agregar(principal("13_principal_tesista", "Tesista", LOGIN, "Mostrar todas las vistas en solo lectura",
                  ["Diagnóstico informático", "Monitoreo de red y tramas", "Documentos de ingeniería"]),
        "implementado")
agregar(principal("14_principal_administrador", "Administrador del equipo", "Abrir el iniciador (solo en el propio equipo)",
                  "Mostrar el estado del servidor y la base",
                  ["Encender o apagar el servidor", "Crear usuarios o dar una clave nueva", "Simulación y modo feria",
                   "Abrir el visualizador de un rol"]),
        "implementado", "lanzador/iniciador.py; la API de sistema solo responde desde 127.0.0.1.")

# ------------------------------------------------------------------ 15 a 18 · mantención de datos maestros

agregar(crud("15_crud_usuario_rol", "Usuario y rol", "nombre, rol y clave (mín. 10 caracteres)",
             "Validar que el rol exista y el largo de la clave", "¿Es el último usuario que puede firmar el acta?",
             "Impedir: el COGRID quedaría sin quien registre", actor="Administrador del equipo"),
        "parcial", "Crear, listar y clave nueva existen (python -m comun.usuarios); desactivar es propuesto.")
agregar(crud("16_crud_sitio", "Sitio (variables de la quebrada)",
             "id, tipo de fenómeno, umbrales, isoterma y celeridad", "Validar como comun.sitio --validar",
             "¿Es el sitio activo (VIQU_SITIO)?", "Impedir: primero activar otro sitio", actor="Equipo técnico"),
        "parcial", "Se edita el archivo sitios/<id>.json y se valida (docs/MANUAL_SITIOS.md); no hay pantalla.")
agregar(crud("17_crud_nodo", "Nodo sensor", "id, tipo, coordenadas, nodo aguas arriba y clave derivada",
             "Validar id único y coordenadas dentro de la quebrada", "¿Envió tramas en las últimas 24 h?",
             "Impedir: retirarlo primero en terreno", actor="Equipo técnico"),
        "parcial", "El aprovisionamiento de claves existe (gateway/aprovisionar.py); el resto es propuesto.")
agregar(crud("18_crud_escenario", "Escenario de gestión", "nombre, quebradas, costos y supuestos",
             "Calcular costo y beneficio del escenario", "¿Ya se usó en un informe entregado?",
             "Impedir: duplicarlo y editar la copia", actor="Jefatura"),
        "parcial", "Guardar escenarios existe (POST /gestion/escenarios); la regla de bloqueo es propuesta.")

# ------------------------------------------------------------------ 19 a 22 · operación y Huawei Cloud

agregar(("19_registrar_acta", "Registrar una acción en el acta del COGRID",
         ["Operador COGRID o Jefatura", "Central ViQu"],
         [("s", "start", "", 0, 0), ("o1", "user", "Elegir el paso del protocolo", 0, 1),
          ("o2", "user", "Escribir la acción tomada", 0, 2),
          ("c1", "service", "Revisar el rol de la sesión", 1, 3), ("g1", "gw", "¿COGRID o Jefatura?", 1, 4),
          ("c2", "service", "Rechazar (403)", 1, 5, 1), ("e1", "end", "", 1, 6, 1),
          ("c3", "service", "Encadenar con HMAC a la línea anterior", 1, 5),
          ("c4", "service", "Guardar con hora, usuario y estado", 1, 6),
          ("o3", "user", "Ver la línea en el acta", 0, 7), ("e2", "end", "", 0, 8)],
         [("s", "o1"), ("o1", "o2"), ("o2", "c1"), ("c1", "g1"), ("g1", "c2", "No"), ("c2", "e1"),
          ("g1", "c3", "Sí", "h"), ("c3", "c4"), ("c4", "o3"), ("o3", "e2")]),
        "implementado", "POST /api/v1/protocolo/acta (central/protocolo.py).")

agregar(("20_sitio_a_distancia", "Cambiar las variables del sitio a distancia (sombra de IoTDA)",
         ["Equipo técnico", "Huawei Cloud IoTDA", "Gateway de borde"],
         [("s", "start", "", 0, 0), ("t1", "user", "Editar las propiedades deseadas", 0, 1),
          ("h1", "service", "Guardar en la sombra del dispositivo", 1, 2),
          ("g1", "gw", "¿Gateway en línea?", 2, 3),
          ("i1", "msg", "El gateway se conecta y pide su sombra", 2, 4, 1),
          ("w1", "service", "Validar igual que --validar", 2, 5), ("g2", "gw", "¿Válidas?", 2, 6),
          ("w2", "service", "Rechazar y dejarlo en el registro", 2, 7, 1), ("e1", "end", "", 2, 8, 1),
          ("w3", "service", "Aplicar al vuelo y reportar", 2, 7),
          ("h2", "service", "Actualizar las propiedades reportadas", 1, 8),
          ("t2", "user", "Revisar que coincidan", 0, 9), ("e2", "end", "", 0, 10)],
         [("s", "t1"), ("t1", "h1"), ("h1", "g1"), ("g1", "i1", "No"), ("i1", "w1"), ("g1", "w1", "Sí", "h"),
          ("w1", "g2"), ("g2", "w2", "No"), ("w2", "e1"), ("g2", "w3", "Sí", "h"), ("w3", "h2"), ("h2", "t2"),
          ("t2", "e2")]),
        "implementado", "gateway/huawei_iotda.py y comun/sitio.py; requiere crear el producto en IoTDA.")

agregar(("21_reentrenar_modelo_borde", "Reentrenar y validar el modelo de borde",
         ["Científico / equipo", "ModelArts (MindSpore) o PC", "Gateway de borde"],
         [("s", "start", "Nueva temporada de datos", 0, 0),
          ("t1", "service", "Exportar la tabla de entrenamiento (parquet)", 0, 1),
          ("m1", "service", "Validación anidada (--anidada)", 1, 2),
          ("g1", "gw", "¿Mejora sin perder detección del rojo?", 0, 3),
          ("t2", "user", "Conservar el modelo actual", 0, 4, 1), ("e1", "end", "", 0, 5, 1),
          ("m2", "service", "Entrenar con MindSpore y exportar borde.mindir", 1, 4),
          ("t3", "service", "Registrar métricas, número de crecidas y versión", 0, 5),
          ("w1", "service", "Copiar borde.npz y borde.mindir", 2, 6),
          ("w2", "service", "Reiniciar y comparar latencia Ascend y numpy", 2, 7), ("e2", "end", "", 2, 8)],
         [("s", "t1"), ("t1", "m1"), ("m1", "g1"), ("g1", "t2", "No"), ("t2", "e1"), ("g1", "m2", "Sí"),
          ("m2", "t3"), ("t3", "w1"), ("w1", "w2"), ("w2", "e2")]),
        "parcial", "central/modelo_borde.py; la corrida en ModelArts y la prueba en la placa están pendientes.")

agregar(("22_entrega_a_otra_institucion", "Entrega de datos a otra institución",
         ["Sistema externo", "Central ViQu"],
         [("s", "start", "", 0, 0), ("x1", "service", "Pedir /api/datos/v1/serie o /alertas con su clave", 0, 1),
          ("c1", "service", "Verificar la clave de API", 1, 2), ("g1", "gw", "¿Válida?", 1, 3),
          ("c2", "service", "Rechazar (401)", 1, 4, 1), ("e1", "end", "", 1, 5, 1),
          ("c3", "service", "Aplicar el límite por minuto de la clave", 1, 4),
          ("c4", "service", "Entregar la serie o las alertas (sin el acta del COGRID)", 1, 5),
          ("x2", "service", "Usar en su sistema", 0, 6), ("e2", "end", "", 0, 7)],
         [("s", "x1"), ("x1", "c1"), ("c1", "g1"), ("g1", "c2", "No"), ("c2", "e1"), ("g1", "c3", "Sí", "h"),
          ("c3", "c4"), ("c4", "x2"), ("x2", "e2")]),
        "implementado", "central/api_datos.py.")


def generar(carpeta: str) -> int:
    indice = []
    for pid, title, lanes, nodes, flows, estado, nota in P:
        xml = build("p" + pid.split("_")[0], title, lanes, nodes, flows)
        with open(os.path.join(carpeta, pid + ".bpmn"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(xml)
        indice.append({"file": pid + ".bpmn", "title": title, "estado": estado, "nota": nota})
    with open(os.path.join(carpeta, "index.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(indice, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    return len(indice)


if __name__ == "__main__":
    print(generar(os.path.dirname(os.path.abspath(__file__))), "procesos generados")
