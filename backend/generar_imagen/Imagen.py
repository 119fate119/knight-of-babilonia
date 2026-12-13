import cv2
import numpy as np


class Imagen:
    """
    Configuración matemática y utilidades de renderizado OpenCV para el lienzo del juego.
    Dimensiones base: 1240 x 600 px (divisibles exactamente por grillas impares 31x15 -> celdas de 40x40 px).
    """
    W_DEFAULT = 1240
    H_DEFAULT = 600

    def __init__(self, w=W_DEFAULT, h=H_DEFAULT):
        self.W = w
        self.H = h

    def crear_lienzo(self, color=(255, 255, 255)):
        img = np.full((self.H, self.W, 3), 0, dtype=np.uint8)
        img[:] = color
        return img

    @staticmethod
    def calcular_grilla_dinamica(ancho_pers, alto_pers, margen_pasillo=8, w_base=W_DEFAULT, h_base=H_DEFAULT):
        """
        Calcula dinámicamente el tamaño de celda y dimensiones impares (cols, filas) del laberinto
        en función de las dimensiones reales del personaje, garantizando divisiones exactas sin decimales.
        """
        tam_min_celda = max(ancho_pers, alto_pers) + margen_pasillo
        tam_celda = max(40, int(tam_min_celda))

        cols = max(15, int(w_base // tam_celda))
        if cols % 2 == 0:
            cols -= 1

        filas = max(9, int(h_base // tam_celda))
        if filas % 2 == 0:
            filas -= 1

        w_real = cols * tam_celda
        h_real = filas * tam_celda
        return cols, filas, tam_celda, w_real, h_real

    @staticmethod
    def dibujar_texto_centrado(
        img,
        texto,
        centro_x,
        centro_y,
        escala=0.8,
        color=(40, 80, 40),
        grosor=2,
        fuente=cv2.FONT_HERSHEY_SIMPLEX,
        fondo_color=None,
        borde_color=None,
        padding_x=14,
        padding_y=10,
    ):
        """
        Dibuja un texto matemáticamente centrado en (centro_x, centro_y),
        con opción de caja de fondo y borde estilo laberinto.
        """
        (tw, th), baseline = cv2.getTextSize(texto, fuente, escala, grosor)
        tx = int(centro_x - tw / 2)
        ty = int(centro_y + th / 2)

        if fondo_color is not None or borde_color is not None:
            x1 = int(centro_x - tw / 2 - padding_x)
            y1 = int(centro_y - th / 2 - padding_y)
            x2 = int(centro_x + tw / 2 + padding_x)
            y2 = int(centro_y + th / 2 + padding_y)
            if fondo_color is not None:
                cv2.rectangle(img, (x1, y1), (x2, y2), fondo_color, -1)
            if borde_color is not None:
                cv2.rectangle(img, (x1, y1), (x2, y2), borde_color, 3)

        cv2.putText(img, texto, (tx, ty), fuente, escala, color, grosor, cv2.LINE_AA)
        return (tw, th)
