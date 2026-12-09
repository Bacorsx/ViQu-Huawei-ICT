# Red hidrográfica de la zona: cuencas, afluentes y tiempo de concentración

El mapa hidrológico de la app (Red y equipos → Topología → «Vista del mapa: Hidrológica», y «Cuencas» en la Sala de
decisión) dibuja:

- cada cuenca con su color;
- los afluentes que bajan de cerros y montañas, con un grosor que crece con su orden;
- cómo los afluentes se juntan en las quebradas y estas en el Río Elqui.

Todo sale de `herramientas/hidrografia.py`, que escribe `visualizacion/geo/hidro.json` y `visualizacion/geo/sombra.png`.

```
python -m herramientas.hidrografia      # ≈ 15 s, sin Internet si ya están el relieve y el trazado OSM
```

## 1. Fuentes

| Dato | Fuente | Uso |
|---|---|---|
| Relieve | Copernicus DEM GLO-30 (© DLR / Airbus, programa Copernicus; ya descargado en `datos/geo/glo30/` con su SHA-256) | dirección del flujo, área aportante, cotas |
| Trazado y nombre de las quebradas | OpenStreetMap (ODbL), `datos/geo/osm.json` | ubicar la junta de cada quebrada con el río y validar el cauce calculado |
| Río Elqui | OpenStreetMap (ODbL), `datos/geo/osm_rios.json` | identificar el río principal |

## 2. Método

1. **Remuestreo:**
   - el relieve se lleva a 3" (≈ 90 m) en la caja 30,45–29,35 °S y 71,36–70,30 °O;
   - la caja contiene enteras las cuencas de Santa Gracia, Marquesa, de Talca y El Arrayán.
2. **Relleno de depresiones:** priority-flood con ε (Barnes, Lehman y Mulla, 2014). Toda celda drena al mar o al
   borde.
3. **Dirección D8 y área aportante:** cada celda drena a su vecina de mayor pendiente.
4. **Cauces y orden de Strahler:**
   - es cauce toda celda con al menos 1 km² aguas arriba;
   - el orden 1 es un afluente de ladera, y el orden sube cuando se juntan dos cauces del mismo orden;
   - el río es el cauce calculado que sigue al trazado OSM del Elqui.
5. **Cuencas:**
   - la cuenca de cada quebrada se toma aguas arriba de un punto de su cauce OSM a 1,5 km de la junta con el río;
   - la subcuenca de cada sensor se toma aguas arriba de su punto, ajustado al cauce calculado más cercano.
6. **Parámetros de cada cuenca:**
   - área;
   - cotas máxima y de salida;
   - largo del cauce principal (el camino de flujo más largo);
   - **tiempo de concentración** con la fórmula de California, Tc = 0,95·(L³/H)^0,385 h, con L en km y H en m;
   - **razón de Melton**, (Hmáx − Hsalida)/√A, con la clasificación indicativa de Wilford et al. (2004): flujo de
     detritos, crecida con detritos o crecida.

## 3. Resultado (2026-11-12)

| Cuenca | Área | Cauce principal | Cotas | Melton | Tc | Coincide con OSM |
|---|---|---|---|---|---|---|
| Quebrada Santa Gracia | ≈ 1.075 km² | 81,7 km | 63–2.581 m | 0,08 | ≈ 7,5 h | 89 % |
| Quebrada Marquesa | ≈ 733 km² | 57,9 km | 337–3.748 m | 0,13 | ≈ 4,6 h | 98 % |
| Quebrada de Talca | ≈ 87 km² | 18,9 km | 260–1.507 m | 0,13 | ≈ 2,1 h | 94 % |
| Quebrada El Arrayán | ≈ 564 km² | 61,2 km | 259–2.255 m | 0,08 | ≈ 7,1 h | 100 % |

«Coincide con OSM» es la fracción del cauce de OpenStreetMap que cae dentro de la cuenca calculada.

**Lectura para el proyecto:**
- **Santa Gracia es una cuenca grande:** N01 ya recibe el agua de ≈ 947 km², y N03 la de ≈ 1.063 km².
- **Tiempo de anticipación:** el agua tarda horas en llegar desde lo más alto de la cuenca hasta la salida. Ese
  tiempo de concentración es el margen que aprovechan la previsión a 15–120 min y un sensor en la cabecera.
- **Tipo de evento:** con Melton < 0,3, la clasificación da «crecida» para las cuencas completas. Los flujos de
  detritos se originan en las subcuencas de ladera (Melton alto), que en el mapa son los afluentes de orden 1–2.
- **Cuencas pequeñas y cercanas:** las de los clientes privados de la fase compartida (Quebrada Martínez ≈ 46 km²,
  Estero El Culebrón ≈ 190 km²) responden en 1,5–3 h.

## 4. Límites (no usar estas cifras como oficiales)

- **Resolución:** un relieve de 90 m no ve canales de regadío, alcantarillas, rellenos ni el cauce urbano. En el llano
  del Elqui, el cauce calculado puede apartarse del real.
- **Fórmula de California:** se pensó para cuencas pequeñas. En cuencas de cientos de km² entrega un orden de magnitud,
  no un valor de diseño.
- **Wilford et al. (2004):** su clasificación se calibró en cuencas de Canadá; aquí es solo indicativa.
- **Contraste pendiente:** con la red oficial de cuencas y subcuencas de la DGA (Banco Nacional de Aguas) y en terreno
  (TRL 5).

## 5. Pruebas (`pruebas/test_hidro_fases.py`)

- el relleno deja drenar todo;
- la acumulación y el orden de Strahler en un valle sintético;
- el contorno de un cuadrado;
- la clasificación de Wilford;
- coherencia de `hidro.json`: cuencas no recortadas, ≥ 80 % de coincidencia con OSM, y la salida junta más que la
  cabecera.
