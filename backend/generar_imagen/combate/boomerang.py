"""Entidad de Boomerang del Caballero: alcance 1/5 de arena, regreso automático y daño reducido."""

import math
import cv2
from backend.generar_imagen.fisica.colisiones import circulo_aabb_colisiona


class Boomerang:
    """
    Boomerang lanzado tras la animación de preparación del Caballero.
    - No interactúa con proyectiles enemigos.
    - Alcanza hasta 1/5 del ancho de la arena antes de regresar al Caballero.
    """

    RADIO_DEFAULT = 11
    DANO_DEFAULT = 1
    MAX_TICKS_VUELO = 240

    def __init__(self, x, y, direccion, w_arena, dano=DANO_DEFAULT, radio=RADIO_DEFAULT):
        self.x = float(x)
        self.y = float(y)
        self.x_origen = float(x)
        self.direccion = 1.0 if direccion >= 0 else -1.0
        self.w_arena = float(w_arena)
        self.rango_maximo = float(w_arena) / 5.0
        self.dano = int(dano)
        self.radio = int(radio)

        self.fase = "IDA"  # "IDA" -> "REGRESO"
        self.activo = True
        self.ticks = 0
        self.angulo = 0.0
        self.distancia_ida = 0.0
        self.ya_golpeo_objetivo = False

    def actualizar(self, jugador, objetivo_rect=None):
        """
        Actualiza el vuelo del boomerang.
        Retorna el daño infligido en este tick al objetivo (0 o self.dano).
        """
        if not self.activo:
            return 0

        self.ticks += 1
        self.angulo = (self.angulo + 0.45) % (2.0 * math.pi)
        jx, jy, jw, jh = jugador.obtener_hitbox()

        if self.fase == "IDA":
            progreso = min(1.0, self.distancia_ida / max(1.0, self.rango_maximo))
            vel = max(3.5, 13.0 * (1.0 - progreso * 0.72))
            paso = vel * self.direccion
            self.x += paso
            self.distancia_ida += abs(paso)

            # Girar al alcanzar el rango máximo (1/5 del escenario) o tocar las paredes laterales
            if (
                self.distancia_ida >= self.rango_maximo
                or self.x <= 32.0
                or self.x >= self.w_arena - 32.0
            ):
                self.fase = "REGRESO"
        else:
            cx_j = jx + jw / 2.0
            cy_j = jy + jh / 2.0
            dx = cx_j - self.x
            dy = cy_j - self.y
            dist = math.hypot(dx, dy)
            if dist <= 18.0 or circulo_aabb_colisiona(self.x, self.y, self.radio + 3, jx, jy, jw, jh):
                self.activo = False
                return 0
            vel_regreso = 10.5
            self.x += (dx / max(1.0, dist)) * vel_regreso
            self.y += (dy / max(1.0, dist)) * vel_regreso

        if self.ticks >= self.MAX_TICKS_VUELO:
            self.activo = False
            return 0

        if not self.ya_golpeo_objetivo and objetivo_rect is not None:
            bx, by, bw, bh = objetivo_rect
            if circulo_aabb_colisiona(self.x, self.y, self.radio, bx, by, bw, bh):
                self.ya_golpeo_objetivo = True
                return self.dano

        return 0

    def dibujar(self, img):
        """Renderiza el boomerang girando en OpenCV."""
        if not self.activo:
            return
        cx = int(round(self.x))
        cy = int(round(self.y))
        r = self.radio

        # Dos brazos en ángulo recto girando para efecto de boomerang/cuchilla
        for offset in (0.0, math.pi / 2.0):
            ang = self.angulo + offset
            dx = int(round(math.cos(ang) * r))
            dy = int(round(math.sin(ang) * r))
            cv2.line(img, (cx - dx, cy - dy), (cx + dx, cy + dy), (40, 175, 240), 5)
            cv2.line(img, (cx - dx, cy - dy), (cx + dx, cy + dy), (210, 245, 255), 2)
        cv2.circle(img, (cx, cy), 4, (30, 120, 200), -1)
