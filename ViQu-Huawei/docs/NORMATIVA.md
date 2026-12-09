# Marco normativo y cómo lo cumple el prototipo

Resume lo que exige la normativa chilena según el *Diagnóstico de Proyecto Edge-IoT* (pp. 12–15) y dónde lo
implementa el prototipo. **No es asesoría jurídica**: las cifras y artículos vienen del diagnóstico y deben
confirmarse con el docente guía y, si corresponde, con asesoría legal, antes de instalar o transferir equipos.

## 1. Encuadre: apoyo a la decisión (Ley 21.364, SINAPRED)

**Qué dice.** Según el art. 38 de la Ley 21.364 y su reglamento, la vigilancia oficial de amenazas
hidrometeorológicas corresponde a la DGA y la DMC. Declarar alertas y ordenar evacuaciones es facultad exclusiva de
SENAPRED, con las Delegaciones Presidenciales y los Comités para la Gestión del Riesgo de Desastres (COGRID). Toda
alarma comunitaria debe estar en el Plan Comunal de Emergencia aprobado por decreto alcaldicio (arts. 28 y 45, que
modificaron la Ley 18.695). Un sistema que alerte por su cuenta expone al equipo y a la institución a
responsabilidad civil y penal: un falso positivo puede causar accidentes en una evacuación, y un falso negativo,
demandas.

**Cómo se cumple.**

| Control | Dónde |
|---|---|
| El sistema se define como *plataforma de telemetría complementaria y de apoyo a la decisión* para COGRID, SENAPRED, organizaciones de usuarios de agua e infraestructura crítica | `config.ENCUADRE`, `README.md` |
| Los cambios de estado van solo al **registro del operador autorizado**, con la acción sugerida (ROJO: «informar al encargado comunal de emergencias (COGRID): evaluar la activación del protocolo del Plan Comunal de Emergencia») | `gateway/capa_critica.py` (`mensaje_operador`, `registrar_alerta`) |
| **Sin difusión a la población**: se eliminaron la red pública, el semáforo abierto, el boletín VHF y las alertas CAP con `Evacuate` | poda de la Etapa 1 (el registro interno del equipo) |
| El panel muestra en la cabecera «Prototipo de apoyo a la decisión · uso restringido a personal autorizado (COGRID / SENAPRED)» | `visualizacion/operativo.py`, `visualizacion/red_trama.py` |
| El rojo de un solo sensor sin respaldo físico queda como «sin confirmar» (reduce falsos positivos) | `gateway/capa_critica.py` (sin lluvia, vibración, cable ni vecino coherente: «ROJO sin confirmar», con la indicación de verificar el sensor) |

## 2. Espectro radioeléctrico (SUBTEL)

**Res. Exenta 1.985 de 2017 (Equipos de Alcance Reducido) y modificaciones.**
- 915–928 MHz sin licencia, con espectro ensanchado o modulación digital: **p.i.r.e. ≤ 500 mW (27 dBm)** (literal j.3).
- Hasta 1 W (30 dBm) en las sub-bandas 913–919 y 925–928 MHz (literal j.4). El diseño **no** usa este margen.
- El SX1262 entrega hasta +22 dBm. Con antenas de hasta **5 dBi** no se superan los 27 dBm.
- Se respetan las disposiciones de seguridad electromagnética del art. 3° de la Res. Exenta 3.103 de 2012.
- Las bandas se comparten sin protección contra interferencias. La norma no autoriza a usar bandas de
  radioaficionados sin licencia ni a cambiar la potencia o la antena declaradas en el Test Report.

**Cómo se cumple.**
- `config.NORMA_RADIO` y `config.verificar_potencia()`: frecuencia, potencia, ganancia de antena y p.i.r.e. Hoy:
  17 dBm + 3 dBi − 0,5 dB = **19,5 dBm**. Lo prueba `pruebas/test_normativa.py`, y `generar_qr_subtel` se niega a
  generar la página si la configuración no cumple.
- Se eliminó el canal para radioaficionados (diagnóstico pp. 7 y 13).
- Una sola frecuencia, en 915,0 MHz, para toda la malla.

**Res. Exenta 737 de 2025 (vigente desde el 22-02-2026) y Res. Exenta 2.219 de 2025.** Se terminó la certificación
previa. Ahora rige la **autoverificación con código QR obligatorio**:
- QR físico de **≥ 1 × 1 cm** (recomendado 2 × 2 cm), corrección de errores H (30 %), alto contraste, sin marcos, en
  el gabinete, el empaque o la documentación.
- El QR enlaza a una página permanente en español con **tres secciones**: datos del fabricante e importador con
  domicilio en Chile; características técnicas (marca, modelo, modulación, 915–928 MHz, ganancia de antena,
  p.i.r.e., módulos RF); y documentos (Test Report de un laboratorio acreditado, sirve el FCC o CE del módulo, y la
  Declaración de Conformidad firmada).
- Multas de 5 a 1.000 UTM diarias, hasta 5.000 UTM, y decomiso (Título VII de la Ley 18.168). No hay excepción para
  equipos importados para uso institucional.
- Para pruebas académicas de laboratorio con placas compradas en el comercio local no se exige. Sí se exige para
  transferir, vender, donar o importar nodos.

**Cómo se cumple.** `docs/cumplimiento_subtel/` contiene la plantilla de la página (`pagina_qr.html`) y de la
Declaración de Conformidad (`DECLARACION_CONFORMIDAD.md`).
`python -m herramientas.generar_qr_subtel --url <dirección permanente> --modelo "<modelo>"` llena la parte técnica
con `config.LORA` y genera el QR con corrección H (requiere `pip install qrcode[pil]`). Los datos legales quedan
marcados `[COMPLETAR]`.

## 3. Ciberseguridad, delitos informáticos y datos personales

| Ley | Alcance | Riesgo detectado (diagnóstico) | Control en el prototipo | Estado |
|---|---|---|---|---|
| **21.663** Ley Marco de Ciberseguridad (2024) | aplica si opera un organismo del Estado, un municipio o un Operador de Importancia Vital (ANCI) | clave precompartida en el firmware sin rotación; nodo robado → se extrae la clave y se falsifican alertas | clave **derivada por nodo** con HMAC (`comun/telemetria.py`) + **`seq` monotónico** en la trama (TRAMA.md §4) + gateway que no arranca con la clave de prueba | hecho |
| | | | Flash Encryption + Secure Boot v2 (`firmware/SEGURIDAD.md`) | documentado (irreversible, en banco) |
| | | | `seq` persistente entre reinicios (reserva en NVS) y verificación monotónica en el gateway, persistida en disco (`gateway/ingesta.py`) | hecho |
| **21.459** Delitos Informáticos | acceso ilícito, interceptación, sabotaje y ataque a la integridad de los datos | puerto USB expuesto entre la radio y el gateway; certificados autofirmados sin revocación; auditoría con SHA-256 simple | **registro de alertas encadenado con HMAC-SHA256** (`comun/auditoria.py`; verificar con `python -m comun.auditoria verificar datos/alertas_en_vivo.jsonl`) | hecho |
| | | | enlace gateway ↔ central autenticado: un solo camino, HTTPS con mTLS 1.3 y fijación del certificado (RETICULUM.md §4) | hecho (`gateway/reenvio.py`, probado con certificados reales en `pruebas/test_reenvio.py`) |
| | | | gateway en recinto cerrado; puertos no usados deshabilitados | instalación |
| **21.719** Protección de Datos Personales (vigencia plena el 01-12-2026) | datos personales y su tratamiento | el canal comunitario guardaría mensajes, identificadores y coordenadas de personas | se **eliminó** el canal comunitario. El sistema solo trata variables físicas y telemetría de red. No registra personas, teléfonos ni ubicaciones de usuarios, así que cumple **por diseño** | hecho |

## 4. Compras públicas (para la transferencia)

Ley 19.886 y su reforma, la Ley 21.634 (reglamento DS 661 de Hacienda):
- La **Compra Ágil** subió a **100 UTM**: un municipio puede contratar un piloto de 2 o 3 quebradas con tres
  cotizaciones en Mercado Público.
- Requiere persona jurídica inscrita en el Registro de Proveedores del Estado y firma electrónica avanzada.
- No afecta al código. Se deja como referencia para la transferencia (diagnóstico p. 23).

## 5. Pendiente antes de instalar en terreno

- [ ] Confirmar con asesoría la vigencia de las cifras de SUBTEL y el literal aplicable a la configuración final.
- [ ] Test Report del módulo (FCC o CE del T-Beam / SX1262) y antena con ganancia certificada.
- [ ] Convenio o protocolo con el COGRID comunal y SENAPRED Coquimbo: quién recibe el registro del operador, por qué
      canal y con qué tiempos de respuesta.
- [ ] Ejecutar `firmware/SEGURIDAD.md` en una placa de prueba.
