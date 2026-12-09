# Diseño de ViQu-Huawei

Página de diseño y procesos del sistema, con el método del proyecto FichaDelVecino: proceso actual, procesos BPMN
por rol y por entidad, dirección del dato, roles con territorio y decisiones a cerrar antes de instalar en terreno.

| Archivo | Qué es |
|---|---|
| `index.html` | Página de diseño: contexto (DFD 0), dirección del dato (DFD 1), procesos, estados, roles, arquitectura con Huawei y decisiones |
| `bpmn.html` | Visor de los 23 procesos BPMN (carga bpmn-js desde unpkg.com: necesita Internet) |
| `bpmn/*.bpmn` | Procesos BPMN 2.0; se abren en bpmn.io o Camunda Modeler y se importan en Bizagi Modeler |
| `diagramas/*.puml` | Fuentes PlantUML: contexto, dirección del dato, casos de uso, estados, componentes y despliegue con Huawei |

Cada proceso dice si está **implementado**, si es **parcial**, si es una **propuesta** o si es una **hipótesis a
validar** (el proceso 00, cómo se avisa hoy una crecida sin ViQu).

Ver y regenerar (desde `ViQu-Huawei/diseno`):

```
python bpmn/_generar_bpmn.py      # procesos BPMN e índice
python _pagina.py                 # index.html (lee bpmn/index.json)
python -m http.server 4181        # abrir http://localhost:4181
```
