# Gestión · costos y mantención, beneficio y calculadora

El área Gestión es para los roles Jefatura y Analista. La API también exige ese rol.

- **Cálculo:** todo está en `central/gestion.py`. El visualizador solo edita la configuración y presenta el resultado.
- **Endpoints:** `GET /api/v1/gestion/catalogo`, `POST /api/v1/gestion/calcular`, `POST /api/v1/gestion/beneficio`,
  `GET|POST /api/v1/gestion/escenarios`.

## Costos y mantención

- **Comparación por fase.** Cada fase se compara a 1, 3, 5 y 10 años:
  1. Piloto.
  2. Comuna.
  3. Comuna y aledañas.
  4. Región.

  Además se ve el gasto año a año por categoría: equipos, obra e instalación, recambios por vida útil, visitas,
  conectividad, servidor, energía, personal y reserva por robos y daños.
- **Calendario de recambios:** muestra cuándo se repone cada parte según su vida útil (supuesto a la intemperie).
- **Precios:** los de `central/costos.py` vienen cotizados con su fuente, la fecha (2026-11-06) y el dólar observado
  (990). Los marcados «referencia (a cotizar)» son supuestos.
- **Topes del equipo de proyecto:** el conjunto de 2 sensores y 1 repetidor tiene un tope de $500.000, y el gateway, de
  $400.000.

## Beneficio (sin monetizar pérdidas evitadas)

La población y los activos salen de `herramientas/poblacion.py`, que escribe `geo/beneficio.json`.

### Población expuesta

- **Fuente:** INE, Censo de Población y Vivienda 2024, cartografía censal en geoparquet de la Región de Coquimbo:
  `bktdescargascenso2024/Cartografia/GEOPARQUET/Cartografía_censo2024_R04.zip`, publicada el 2025-12-15. Se usa
  `n_per` por manzana urbana y por entidad rural.
- **Franja de afectación:** las manzanas y entidades cuyo centroide queda a ≤ D m del eje del cauce. Se calcula para
  D = 100, 300, 500 y 1.000 m; la vista usa 300 m por omisión.
- **Población de la cuenca:** la que tiene su centroide dentro del contorno de la cuenca (GLO-30).
- **Diferencia con el total oficial:** la cartografía suma 817.236 personas en la región frente a las 832.864
  oficiales. La diferencia son personas sin manzana o entidad georreferenciada.

### Activos críticos

Vienen de OpenStreetMap y se cuentan hasta 1 km del cauce. Cada clase tiene un peso por omisión, editable en la app:

| Clase | Peso |
|---|---|
| Educación | 5 |
| Salud | 5 |
| Agua | 4 |
| Energía | 4 |
| Industria | 3 |
| Puentes | 3 |
| Rutas | 2 |
| Vados | 1 |

### Indicadores

| Indicador | Cálculo |
|---|---|
| CLP por habitante protegido al año | costo total del horizonte ÷ años ÷ habitantes en la franja |
| CLP por punto de activo al año | costo total del horizonte ÷ años ÷ suma ponderada de activos |

Los costos compartidos (servidor y personal) se reparten entre quebradas según su número de sensores.

### Resultados con la configuración por omisión (fases 1–4, franja de 300 m, 10 años)

| Quebrada | Comuna | Hab. en la franja | En la cuenca | CLP/hab/año |
|---|---|---:|---:|---:|
| Santa Gracia | La Serena | 1.094 | 4.184 | 1.001 |
| Marquesa | Vicuña | 797 | 874 | 1.231 |
| de Talca | La Serena | 418 | 1.016 | 2.346 |
| El Arrayán | Vicuña | 20 | 10.854 | 49.039 |

En El Arrayán casi nadie vive junto al trazado OSM del cauce, pero la cuenca tiene casi 11 mil habitantes. Conviene
revisar ese trazado antes de usar la cifra.

Los grupos «por definir» de las fases 2–4 suman costo pero no población, hasta trazar sus cauces.

### Limitaciones

Es una estimación de escritorio:
- la franja no es una zona de inundación modelada;
- la comuna de cada quebrada es la de mayor población en su franja de 1 km;
- hay que validarlo con el Plan Comunal de Emergencia, los puntos críticos de SENAPRED y los municipios (ver
  `docs/FUENTES_DATOS.md`).

## Calculadora

- **Partes por tipo de equipo:** se pueden modificar el precio, la cantidad y la vida útil, y agregar o quitar partes.
  Las partes nuevas quedan marcadas «agregada por el usuario».
- **Nodos por quebrada:** cada fila tiene comuna y fase, cuántas quebradas representa, y sensores, repetidores y
  gateways por quebrada, con el tipo de gateway y la instalación. Se pueden agregar quebradas.
- **Operación:** visitas, conectividad, servidor, energía, personal, reserva y aluviones por año, con preajustes por
  fase.
- **Fases incluidas.**
- **Resultado en vivo:**
  - recalcula en el servidor 300 ms después de cada cambio;
  - muestra el total a 1, 3, 5 y 10 años, la inversión inicial, la operación del primer año y el desglose por
    quebrada, comuna y fase;
  - verificado: al subir la placa del sensor en $100.000, el total a 10 años pasa de $474,2 M a $496,7 M.
- **Escenarios:** se guardan en `datos/gestion/escenarios/` y se pueden exportar a CSV.
