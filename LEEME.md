# Competencia Huawei ICT 2026-2027 · todo lo de ViQu-Huawei

Esta carpeta es el futuro repositorio público de la competencia (línea Innovation). Contiene el programa, sus
instaladores, el despliegue en Huawei Cloud y lo que se envía en cada etapa, y nada más. Actualizada el 2026-12-09.
El generador de los documentos, las plantillas oficiales y los archivos de trabajo están aparte, en
`..\Competencia_Huawei_herramientas\` (ver su `LEEME.md`).
Resumen en inglés para el jurado: [README.md](README.md).

## Qué hay

| Ruta | Qué es |
|---|---|
| `ViQu-Huawei/` | El programa: gateway (capa crítica y pronóstico de borde), central, app web, firmware, simulador, pruebas y documentación técnica |
| `Instalar ViQu-Huawei.cmd`, `Abrir ViQu-Huawei.exe` | Instalador (primera vez) y lanzador en Windows |
| `instalar_huawei.sh`, `abrir_huawei.sh` | Instalador y lanzador en Linux |
| `huawei_cloud/` | Despliegue en un ECS de Huawei Cloud en un comando (`desplegar_ecs.sh`) y operación (`viqu.sh`): sitios nuevos, datos nuevos, reentrenar, respaldo en OBS. Ver `huawei_cloud/LEEME.md` |
| `.cloudbuild/build.yml` | Compilación en CodeArts Build: pruebas, visualizador, imagen Docker a SWR e informe de pruebas |
| `literatura/` | Registro de la revisión: 625 estudios leídos enteros, con DOI y juicio por pieza |
| `salida/` | Lo que se envía (ver abajo) |
| `LICENSE`, `NOTICE` | Apache-2.0 para el código, CC BY 4.0 para documentos, fuentes de datos y plantillas |

`ViQu-Huawei/` es una **copia** de la carpeta de desarrollo del equipo, del 2026-12-08. Se dejaron fuera:
- los documentos internos del equipo: `CONTINUAR.md`, propiedad intelectual, plan comercial, diagnóstico y cambios del
  informe de tesis;
- el lanzador de la versión ViQu.

Además, el nombre del evaluador externo quedó anonimizado. Si se cambia el programa en la carpeta de desarrollo, hay que
volver a copiarlo aquí con los mismos ajustes.

## Qué hay en `salida/`

| Archivo | Para qué |
|---|---|
| `[Template 1] Innovation Competition - Entry Information Form - INACAP - ViQu.docx` | Formulario de inscripción (plantilla oficial, en inglés) |
| `[Template 2] Innovation Competition Presentation Slides - INACAP - ViQu (Regional Stage).pptx` | Presentación de la etapa regional (14 diapositivas, con notas, en inglés) |
| `[Anexo] Documentación de ingeniería de software - INACAP - ViQu-Huawei (ES).docx` | Requisitos, diseño UML, plan y resultados de pruebas, manual y documentación técnica (79 páginas, en español) |

## Antes de enviar

- Completar en `salida/` lo que solo sabe el equipo: foto del equipo, video, enlace al repositorio, fotos (o capturas
  de la app) y el estado de cada etapa de CodeArts («en uso» con evidencia, o «planificada»).
- Para regenerar los documentos o el Word del anexo, usar `..\Competencia_Huawei_herramientas\` (ver su `LEEME.md`).
  Ojo: regenerar el formulario borra lo que se haya escrito a mano en `salida/` si no está en `datos_equipo.json`.
- Los registros de entrenamiento e inferencia que pide la etapa regional están en `ViQu-Huawei/paquete/registros/`.

## Antes de publicar el repositorio

- **Formulario con datos personales:** una vez completado, `salida/[Template 1] …` lleva nombres y contactos del equipo.
  Decidir si se sube o se deja fuera del repositorio público.
- **Licencia:** `LICENSE` es la propuesta del equipo (Apache-2.0 y CC BY 4.0). Confirmar con INACAP que puede
  publicarse con esa licencia.
- **Propiedad intelectual:** decidirla antes de publicar, porque este repositorio incluye el código, los modelos
  entrenados y la base de datos. El documento interno del equipo:
  - pide no publicar el modelo entrenado, la plataforma ni los datos propios;
  - advierte que mostrar en GitHub la confirmación del rojo por coherencia de sensores **antes de pedir una patente**
    puede impedirla.
- **Datos de CEAZA-Met:** la base incluida trae lluvia de CEAZA-Met. Confirmar que su política permite redistribuirla
  (hoy solo se cita la fuente).
- **Licencias de terceros:** revisar una por una las librerías del firmware y la licencia propia de Reticulum
  (`ViQu-Huawei/THIRD_PARTY_NOTICES.md`).

## Cifras que usan todos los documentos

Deben coincidir con la documentación de ingeniería (`ViQu-Huawei/docs/INGENIERIA_SOFTWARE.md`):

| Dato | Valor | Fuente |
|---|---|---|
| Madurez | TRL 3, validado en simulación | `config.py` (`VIQU_TRL`) |
| Pruebas | 296 aprobadas, 1 omitida | Corrida del 2026-12-15 |
| Modelo de borde, rojo a 15 min | Precisión 93,6 %, detección 98,1 % (validación anidada, 3 crecidas simuladas, 6 series de sensor) | `metricas_anidada.json` |
| Latencia en CPU | 0,27 ms con MindSpore, 0,011 ms con numpy; Ascend pendiente | `benchmark_cpu.json` |
| MindSpore frente a numpy | Diferencia máxima de 7 × 10⁻⁷ cm | `metricas.json` |
| Kit por quebrada | CLP 852.230 (unos USD 860): 2 sensores y 1 repetidor | `central/costos.py` |
| Firmware | Compila en sus 4 variantes (2026-12-07); sin prueba en placa | `firmware/platformio.ini` |
