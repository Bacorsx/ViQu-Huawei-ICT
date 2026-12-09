"""Herramientas de banco y terreno (rama ViQu-Huawei): lo que lleva a ViQu de la simulación (TRL 3) a equipos reales
(TRL 4 en la mesa, TRL 5 en terreno, TRL 6 en la temporada de lluvias). Protocolo completo en docs/TERRENO.md.

  radar        lee el radar HLK-LD2413 por USB-serie desde el PC (sin grabar la placa) y guarda un CSV
  contraste    compara un registro del sensor con lecturas manuales de regla limnimétrica (sesgo, RMSE, % en ±1 cm)
  enlace       RSSI, SNR y entrega de paquetes medidos (Bronze del gateway) frente al plan de red
  energia      descarga de la batería por nodo y autonomía estimada sin sol
  geofono      umbrales de vibración a partir del ruido de fondo medido en el sitio
  humedad      calibración gravimétrica del SEN0193 (lectura cruda → humedad volumétrica)

Todas leen y escriben archivos simples (CSV / JSON) en datos/sitio/, para que el equipo pueda revisarlos a mano.
"""
