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


def dibujar_indicador_escudo(img, jugador):
    """Caja HUD del escudo [Q] (debajo de la de [E]): activo, cooldown o listo."""
    w = img.shape[1]
    bx1, by1 = w - 265, 74
    bx2, by2 = w - 42, 102
    fps = 60.0
    cv2.rectangle(img, (bx1, by1), (bx2, by2), (242, 248, 242), -1)

    if jugador.escudo_activo:
        frac = jugador.escudo_ticks / float(jugador.DURACION_ESCUDO_TICKS)
        relleno = (250, 220, 140)
        texto = f"[Q] ESCUDO ACTIVO {jugador.escudo_ticks / fps:.1f}s"
        c_borde, c_txt = (215, 160, 40), (110, 70, 10)
    elif jugador.cooldown_escudo_ticks > 0:
        frac = 1.0 - jugador.cooldown_escudo_ticks / float(jugador.COOLDOWN_ESCUDO_TICKS)
        relleno = (185, 215, 235)
        texto = f"[Q] ESCUDO {jugador.cooldown_escudo_ticks / fps:.1f}s"
        c_borde, c_txt = (90, 120, 145), (55, 75, 95)
    else:
        frac = 0.0
        relleno = None
        texto = "[Q] ESCUDO LISTO"
        c_borde, c_txt = (165, 130, 45), (95, 70, 20)

    ancho = int(round((bx2 - bx1 - 4) * max(0.0, min(1.0, frac))))
    if relleno is not None and ancho > 0:
        cv2.rectangle(img, (bx1 + 2, by1 + 2), (bx1 + 2 + ancho, by2 - 2), relleno, -1)
    cv2.rectangle(img, (bx1, by1), (bx2, by2), c_borde, 2)
    cv2.putText(img, texto, (bx1 + 9, by1 + 19), cv2.FONT_HERSHEY_SIMPLEX, 0.46, c_txt, 1, cv2.LINE_AA)
