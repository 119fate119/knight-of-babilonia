"""Generador de 4 plataformas one-way móviles horizontales a distintas alturas."""

import random
import cv2


class GestorPlataformasDinamicas:
    """
    Mantiene 4 plataformas flotantes ubicadas en 4 alturas distintas y alcanzables
    (separación vertical <= 98 px < 133 px del salto del Caballero), desplazándose
    horizontalmente de lado a lado con rebote suave y exponiendo (dx, 0.0) por tick
    para arrastrar al jugador cuando está parado encima.
    """

    CANTIDAD_PLATAFORMAS = 4
    ANCHO_DEFAULT = 170
    ALTO_DEFAULT = 16
    MARGEN_LATERAL = 55.0
    ALTURAS_BASE = (462.0, 368.0, 274.0, 182.0)
    RAPIDECES_BASE = (2.1, 2.5, 1.9, 2.8)

    def __init__(self, w_arena, h_arena, rng=None):
        self.w_arena = int(w_arena)
        self.h_arena = int(h_arena)
        self.rng = rng or random

        self.x_min = self.MARGEN_LATERAL
        self.x_max = max(self.x_min + 40.0, float(self.w_arena) - self.MARGEN_LATERAL - self.ANCHO_DEFAULT)
        self.escala_fase = 1.0

        piso_y = float(self.h_arena - 40)
        self.niveles_y = [
            min(piso_y - 98.0, alt) for alt in self.ALTURAS_BASE
        ]

        # Repartir posiciones X iniciales alternadas y direcciones opuestas entre niveles
        franjas = (0.15, 0.72, 0.28, 0.62)
        self.posiciones_x = []
        self.direcciones = []
        rango_x = self.x_max - self.x_min
        for idx in range(self.CANTIDAD_PLATAFORMAS):
            base_x = self.x_min + franjas[idx] * rango_x + self.rng.uniform(-35.0, 35.0)
            x_inicial = max(self.x_min, min(self.x_max, base_x))
            self.posiciones_x.append(float(x_inicial))
            signo = 1.0 if (idx % 2 == 0) else -1.0
            if self.rng.random() < 0.5:
                signo *= -1.0
            self.direcciones.append(signo)

        self.plataformas_actuales = self._construir_plataformas()
        self.ultimos_deltas = [(0.0, 0.0) for _ in range(self.CANTIDAD_PLATAFORMAS)]

    def _construir_plataformas(self):
        return [
            (
                float(self.posiciones_x[i]),
                float(self.niveles_y[i]),
                float(self.ANCHO_DEFAULT),
                float(self.ALTO_DEFAULT),
            )
            for i in range(self.CANTIDAD_PLATAFORMAS)
        ]

    def configurar_fase(self, en_fase_2):
        """Aumenta moderadamente la rapidez horizontal en Fase 2 (manteniéndose < 6.0 px/frame)."""
        self.escala_fase = 1.3 if en_fase_2 else 1.0

    def actualizar(self):
        """Avanza 1 tick horizontal por carril y registra (dx, 0.0) para el arrastre."""
        deltas = []
        for i in range(self.CANTIDAD_PLATAFORMAS):
            x_ant = self.posiciones_x[i]
            vel = self.RAPIDECES_BASE[i] * self.escala_fase * self.direcciones[i]
            nx = x_ant + vel
            if nx <= self.x_min:
                nx = self.x_min
                self.direcciones[i] = 1.0
            elif nx >= self.x_max:
                nx = self.x_max
                self.direcciones[i] = -1.0

            self.posiciones_x[i] = nx
            deltas.append((nx - x_ant, 0.0))

        self.ultimos_deltas = deltas
        self.plataformas_actuales = self._construir_plataformas()

    def dibujar(self, img, color_relleno=(100, 200, 100), color_borde=(60, 140, 60)):
        """Dibuja los carriles horizontales guía y las 4 plataformas móviles por nivel."""
        x_carril_1 = int(round(self.x_min))
        x_carril_2 = int(round(self.x_max + self.ANCHO_DEFAULT))

        for y_nivel in self.niveles_y:
            cy = int(round(y_nivel + self.ALTO_DEFAULT / 2.0))
            cv2.line(img, (x_carril_1, cy), (x_carril_2, cy), (225, 240, 225), 1)

        for px, py, pw, ph in self.plataformas_actuales:
            x1, y1 = int(round(px)), int(round(py))
            x2, y2 = int(round(px + pw)), int(round(py + ph))
            cv2.rectangle(img, (x1, y1), (x2, y2), color_relleno, -1)
            cv2.rectangle(img, (x1, y1), (x2, y2), color_borde, 2)
            cv2.line(img, (x1 + 2, y1 + 2), (x2 - 2, y1 + 2), (225, 255, 225), 2)
