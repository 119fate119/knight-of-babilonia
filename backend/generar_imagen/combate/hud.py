"""Renderizado de elementos HUD (corazones del jugador y barras de vida)."""

import cv2

_CORAZON_MOLDE = [
    ".KK...KK.",
    "KLLK.KRRK",
    "KLLKKKRRK",
    "KLLLLRRRR",
    ".KLLLRRRK",
    "..KLLRRK.",
    "...KLRK..",
    "....KK...",
]


def dibujar_corazones(img, medios_corazones, x_inicio=42, y_inicio=45, cantidad_corazones=5):
    """
    Dibuja proceduralmente los corazones del jugador (2 unidades por corazón).
    """
    escala = 2
    separacion = 24

    for idx_corazon in range(cantidad_corazones):
        ox = x_inicio + idx_corazon * separacion
        oy = y_inicio
        mitad_izq_activa = medios_corazones >= (idx_corazon * 2 + 1)
        mitad_der_activa = medios_corazones >= (idx_corazon * 2 + 2)

        for r, fila in enumerate(_CORAZON_MOLDE):
            for c, ch in enumerate(fila):
                if ch == ".":
                    continue
                if ch == "K":
                    color = (25, 25, 30)
                elif ch == "L":
                    color = (50, 50, 230) if mitad_izq_activa else (160, 160, 165)
                else:
                    color = (35, 35, 195) if mitad_der_activa else (135, 135, 140)

                y1, y2 = oy + r * escala, oy + (r + 1) * escala
                x1, x2 = ox + c * escala, ox + (c + 1) * escala
                img[y1:y2, x1:x2] = color


def dibujar_barra_vida(
    img,
    x_centro,
    y_sup,
    vida,
    vida_max,
    ancho=80,
    alto=10,
    color_relleno=(50, 60, 210),
    divisiones=4,
):
    """Dibuja una barra de vida horizontal centrada en x_centro con marcas por fracción."""
    if vida_max <= 0:
        return
    bar_x = int(x_centro - ancho // 2)
    bar_y = int(y_sup)
    cv2.rectangle(img, (bar_x, bar_y), (bar_x + ancho, bar_y + alto), (200, 200, 200), -1)
    proporcion = max(0.0, min(1.0, float(vida) / float(vida_max)))
    vida_w = int(proporcion * ancho)
    if vida_w > 0:
        cv2.rectangle(img, (bar_x, bar_y), (bar_x + vida_w, bar_y + alto), color_relleno, -1)

    if divisiones and divisiones > 1:
        for i in range(1, divisiones):
            mx = bar_x + int(round((ancho * i) / float(divisiones)))
            cv2.line(img, (mx, bar_y + 1), (mx, bar_y + alto - 1), (30, 30, 30), 1)

    cv2.rectangle(img, (bar_x, bar_y), (bar_x + ancho, bar_y + alto), (30, 30, 30), 2)
