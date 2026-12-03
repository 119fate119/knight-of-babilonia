"""Sistema reutilizable de partículas físicas con gravedad y rebote."""

import math
import random
import cv2

COLORES_CABALLERO = (
    (215, 210, 200),  # Acero brillante
    (150, 145, 135),  # Armadura
    (40, 45, 190),    # Capa carmesí
    (60, 185, 235),   # Guarda dorada
    (255, 220, 80),   # Visor brillante
)


class SistemaParticulas:
    """Administra partículas rectangulares con física de gravedad y rebote en el suelo."""

    def __init__(self):
        self.particulas = []

    def limpiar(self):
        self.particulas.clear()

    def generar_explosion(self, cx, cy, cantidad=26, colores=COLORES_CABALLERO):
        """Genera un estallido radial de fragmentos alrededor de (cx, cy)."""
        self.particulas = []
        for _ in range(cantidad):
            angulo = random.uniform(0, 2 * math.pi)
            vel = random.uniform(2.5, 9.5)
            self.particulas.append({
                "x": float(cx) + random.uniform(-10, 10),
                "y": float(cy) + random.uniform(-16, 16),
                "vx": math.cos(angulo) * vel,
                "vy": math.sin(angulo) * vel - 4.0,
                "tam": random.choice((4, 6, 8)),
                "color": random.choice(colores),
            })

    def actualizar(self, suelo_y, gravedad=0.38):
        """Avanza un tick de física para todas las partículas activas."""
        for part in self.particulas:
            part["x"] += part["vx"]
            part["y"] += part["vy"]
            part["vy"] += gravedad
            if part["y"] + part["tam"] >= suelo_y:
                part["y"] = float(suelo_y - part["tam"])
                part["vy"] *= -0.45
                part["vx"] *= 0.8

    def dibujar(self, img):
        """Renderiza las partículas en el lienzo OpenCV."""
        for part in self.particulas:
            px1 = int(round(part["x"]))
            py1 = int(round(part["y"]))
            tam = part["tam"]
            cv2.rectangle(img, (px1, py1), (px1 + tam, py1 + tam), part["color"], -1)
            cv2.rectangle(img, (px1, py1), (px1 + tam, py1 + tam), (20, 20, 25), 1)
