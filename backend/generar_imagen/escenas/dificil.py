"""Escena de dificultad Difícil: cartel temporal de mantención (conservando geometría base)."""

import cv2
from backend.generar_imagen.Imagen import Imagen
from backend.generar_imagen.escenas.base import ArenaCombateBase


class DificultadDificil(ArenaCombateBase):
    """Modo Difícil: muestra letrero de cerrado por mantención hasta febrero."""

    nombre = "DIFICIL"
    usa_gravedad = False
    clave_cache = "dificil"
    color_relleno = (80, 160, 80)
    color_borde = (45, 110, 45)
    spawn_x = 80.0

    def obtener_obstaculos_solidos(self, w, h):
        solidos = super().obtener_obstaculos_solidos(w, h)
        solidos.append((540, h - 40 - 28 - 14, 180, 14))
        return solidos

    def obtener_plataformas_atravesables(self, w, h):
        return [
            (200, 450, 140, 22),
            (460, 360, 130, 22),
            (720, 270, 130, 22),
            (960, 180, 140, 22),
        ]

    def iniciar(self, estado, jugador):
        estado.cache_fondo_modo = None
        estado.cache_fondo_key = None

    def actualizar_tick(self, teclas_activas, estado, jugador, callback_registrar_muerte=None):
        if "enter" in teclas_activas:
            return "selector"
        return None

    def renderizar(self, img, estado, jugador, base_path, muertes_totales):
        h, w = img.shape[:2]
        color_marco = (80, 160, 80)
        color_borde = (45, 110, 45)

        cv2.rectangle(img, (0, 0), (w - 1, h - 1), color_marco, 40)
        cv2.rectangle(img, (40, 40), (w - 41, h - 41), color_borde, 4)

        Imagen.dibujar_texto_centrado(
            img,
            "cerrado por mantencion, espere a febrero",
            w // 2,
            h // 2 - 30,
            escala=0.95,
            color=(35, 85, 35),
            grosor=2,
            fondo_color=(240, 252, 240),
            borde_color=color_borde,
            padding_x=24,
            padding_y=18,
        )

        Imagen.dibujar_texto_centrado(
            img,
            "enter para volver",
            w // 2,
            h // 2 + 55,
            escala=0.75,
            color=(65, 125, 65),
            grosor=2,
        )
