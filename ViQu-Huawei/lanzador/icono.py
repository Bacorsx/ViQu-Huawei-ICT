"""Dibuja lanzador/icono.ico (el icono de «Abrir ViQu.exe»): una quebrada entre dos cerros con la señal de alerta.

  python lanzador/icono.py      # luego lanzador\\compilar.cmd
"""
from pathlib import Path

from PIL import Image, ImageDraw

N = 1024
TINTA, AZUL, CIELO, CERRO, ROJO = "#17232c", "#0b6bcb", "#5fa8ec", "#b0793b", "#c8322a"


def dibujar() -> Image.Image:
    im = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((32, 32, N - 32, N - 32), radius=200, fill=TINTA)
    # dos cerros y la quebrada entre ellos
    d.polygon([(110, 780), (360, 330), (560, 780)], fill=CERRO)
    d.polygon([(430, 780), (690, 250), (930, 780)], fill="#8f5f2c")
    # agua que baja por la quebrada y se abre abajo
    d.polygon([(470, 520), (530, 520), (640, 800), (380, 800)], fill=AZUL)
    d.rounded_rectangle((110, 760, 914, 900), radius=50, fill=AZUL)
    for y in (800, 850):
        d.line([(180, y), (840, y)], fill=CIELO, width=18)
    # señal de alerta (antena) arriba a la izquierda
    cx, cy = 250, 250
    for r, w in ((150, 34), (95, 34)):
        d.arc((cx - r, cy - r, cx + r, cy + r), start=200, end=340, fill=ROJO, width=w)
    d.ellipse((cx - 34, cy - 34, cx + 34, cy + 34), fill=ROJO)
    return im


def main():
    salida = Path(__file__).with_name("icono.ico")
    dibujar().save(salida, sizes=[(256, 256), (64, 64), (48, 48), (32, 32), (24, 24), (16, 16)])
    print(salida)


if __name__ == "__main__":
    main()
