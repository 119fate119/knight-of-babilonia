"""Escena de dificultad Fácil."""

import cv2
from backend.generar_imagen.Imagen import Imagen
from backend.generar_imagen.escenas.base import DificultadBase


class DificultadFacil(DificultadBase):
    """Muestra la pantalla especial de victoria irónica y espera Enter para volver."""

    nombre = "FACIL"
    usa_gravedad = False

    def iniciar(self, estado, jugador):
        estado.estado_facil = "mostrando_mensaje"

    def actualizar_tick(self, teclas_activas, estado, jugador, callback_registrar_muerte=None):
        if "enter" in teclas_activas:
            return "selector"
        return None

    def renderizar(self, img, estado, jugador, base_path, muertes_totales):
        h, w = img.shape[:2]
        color_marco = (100, 200, 100)
        color_borde = (60, 140, 60)

        cv2.rectangle(img, (0, 0), (w - 1, h - 1), color_marco, 40)
        cv2.rectangle(img, (40, 40), (w - 41, h - 41), color_borde, 4)

        Imagen.dibujar_texto_centrado(
            img,
            "haz ganado, se sintio bien? bueno lo bueno no es facil",
            w // 2,
            h // 2 - 30,
            escala=0.95,
            color=(40, 90, 40),
            grosor=2,
            fondo_color=(240, 252, 240),
            borde_color=color_borde,
            padding_x=24,
            padding_y=18,
        )

        Imagen.dibujar_texto_centrado(
            img,
            "press enter para volver, lleno de verguenza",
            w // 2,
            h // 2 + 55,
            escala=0.75,
            color=(70, 130, 70),
            grosor=2,
        )
