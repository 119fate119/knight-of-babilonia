"""Clases base para escenas de dificultad y arenas de combate con plataformas."""

import cv2
from backend.generar_imagen.Imagen import Imagen


class DificultadBase:
    """Interfaz base para cada modo de dificultad a 60 FPS."""

    nombre = "BASE"
    usa_gravedad = False

    def iniciar(self, estado, jugador):
        """Inicializa el estado de la escena y configura al jugador."""

    def actualizar_tick(self, teclas_activas, estado, jugador, callback_registrar_muerte=None):
        """
        Ejecuta 1 tick de simulación a 60 FPS.
        Retorna 'selector' para regresar al laberinto o None para continuar.
        """
        if "enter" in teclas_activas:
            return "selector"
        return None

    def renderizar(self, img, estado, jugador, base_path, muertes_totales):
        """Renderiza la escena sobre el lienzo img."""


class ArenaCombateBase(DificultadBase):
    """
    Base compartida para arenas de combate 2D con gravedad, obstáculos sólidos,
    plataformas atravesables (one-way) y caché de fondo estático.
    """

    usa_gravedad = True
    clave_cache = "arena"
    color_relleno = (100, 200, 100)
    color_borde = (60, 140, 60)
    spawn_x = 90.0
    plataformas_en_cache = True

    def obtener_obstaculos_solidos(self, w, h):
        """Retorna paredes perimetrales, piso y obstáculos sólidos interiores."""
        return [
            (0, h - 40, w, 40),
            (0, 0, w, 30),
            (0, 0, 30, h),
            (w - 30, 0, 30, h),
        ]

    def obtener_plataformas_atravesables(self, w, h):
        """Retorna plataformas flotantes atravesables desde abajo (one-way)."""
        return []

    def obtener_plataformas(self, w, h):
        """Retorna la lista combinada de sólidos y plataformas atravesables."""
        return self.obtener_obstaculos_solidos(w, h) + self.obtener_plataformas_atravesables(w, h)

    def titulo_hud(self, muertes_totales):
        """Texto superior del banner de la arena."""
        return f"MUERTES: {muertes_totales}"

    def iniciar(self, estado, jugador):
        h = estado.h_real
        jugador.configurar_modo_combate(
            spawn_x=self.spawn_x,
            spawn_y=float(h - 40 - jugador.ALTO_DE_PIE),
        )
        estado.pos_x = int(round(jugador.x))
        estado.pos_y = int(round(jugador.y))
        estado.cache_fondo_modo = None
        estado.cache_fondo_key = None

    def _asegurar_fondo_cache(self, img, estado, muertes_totales):
        h, w = img.shape[:2]
        cache_key = (self.clave_cache, w, h, muertes_totales)
        if estado.cache_fondo_key != cache_key or estado.cache_fondo_modo is None:
            fondo = img.copy()
            for ox, oy, ow, oh in self.obtener_obstaculos_solidos(w, h):
                cv2.rectangle(fondo, (ox, oy), (ox + ow, oy + oh), self.color_relleno, -1)
                cv2.rectangle(fondo, (ox, oy), (ox + ow, oy + oh), self.color_borde, 2)

            if self.plataformas_en_cache:
                for ox, oy, ow, oh in self.obtener_plataformas_atravesables(w, h):
                    cv2.rectangle(fondo, (ox, oy), (ox + ow, oy + oh), self.color_relleno, -1)
                    cv2.rectangle(fondo, (ox, oy), (ox + ow, oy + oh), self.color_borde, 2)
                    cv2.line(fondo, (ox + 2, oy + 2), (ox + ow - 2, oy + 2), (225, 255, 225), 2)

            Imagen.dibujar_texto_centrado(
                fondo,
                self.titulo_hud(muertes_totales),
                w // 2,
                55,
                escala=0.62,
                color=(40, 90, 40),
                grosor=2,
                fondo_color=(240, 252, 240),
                borde_color=self.color_borde,
                padding_x=12,
                padding_y=6,
            )
            estado.cache_fondo_modo = fondo
            estado.cache_fondo_key = cache_key

        img[:] = estado.cache_fondo_modo
