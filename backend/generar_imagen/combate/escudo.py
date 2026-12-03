"""Controlador modular de escudo por hitos porcentuales de vida (100%, 75%, 50%, 25%)."""

import cv2


class EscudoInvulnerabilidad:
    """
    Activa un escudo de invulnerabilidad fijo (por defecto 10 segundos = 600 ticks a 60 FPS)
    cada vez que la vida del jefe alcanza o cruza uno de sus umbrales (ej. 100%, 75%, 50%, 25%).
    """

    DURACION_DEFAULT_TICKS = 600  # 10 segundos a 60 FPS
    UMBRALES_DEFAULT = (1.0, 0.75, 0.50, 0.25)

    def __init__(self, vida_max, duracion_ticks=DURACION_DEFAULT_TICKS, umbrales=UMBRALES_DEFAULT):
        self.vida_max = int(vida_max)
        self.duracion_ticks = int(duracion_ticks)
        self.umbrales = sorted((float(u) for u in umbrales), reverse=True)
        self.umbrales_activados = set()
        self.ticks_restantes = 0
        self.ticks_feedback_bloqueo = 0

    @property
    def activo(self):
        return self.ticks_restantes > 0

    @property
    def segundos_restantes(self):
        return self.ticks_restantes / 60.0

    def verificar_activacion(self, vida_actual):
        """
        Verifica si vida_actual alcanzó o cruzó algún umbral pendiente.
        Retorna el umbral activado (ej. 1.0, 0.75, 0.50, 0.25) o None.
        """
        if self.vida_max <= 0 or vida_actual <= 0:
            return None

        proporcion = float(vida_actual) / float(self.vida_max)
        for umbral in self.umbrales:
            if umbral not in self.umbrales_activados and proporcion <= umbral + 1e-6:
                self.umbrales_activados.add(umbral)
                self.ticks_restantes = self.duracion_ticks
                return umbral
        return None

    def registrar_bloqueo(self):
        """Activa un breve feedback visual cuando el jugador golpea el escudo."""
        if self.activo:
            self.ticks_feedback_bloqueo = 18

    def actualizar(self):
        """Avanza 1 tick del escudo y del feedback visual."""
        if self.ticks_restantes > 0:
            self.ticks_restantes -= 1
        if self.ticks_feedback_bloqueo > 0:
            self.ticks_feedback_bloqueo -= 1

    def dibujar(self, img, bx, by, bw, bh):
        """Dibuja únicamente el domo visual protector alrededor del jefe (sin contador de segundos)."""
        if not self.activo:
            return

        cx = int(bx + bw // 2)
        cy = int(by + bh // 2)
        radio = int(max(bw, bh) // 2 + 18)

        color_borde = (255, 255, 255) if self.ticks_feedback_bloqueo > 0 else (255, 215, 70)
        grosor = 4 if self.ticks_feedback_bloqueo > 0 else 3
        cv2.circle(img, (cx, cy), radio, (235, 195, 70), 1)
        cv2.circle(img, (cx, cy), radio + 3, color_borde, grosor)
