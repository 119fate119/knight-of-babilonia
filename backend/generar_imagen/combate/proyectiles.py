"""Proyectiles tipo flecha orientados por trayectoria, en tríos laterales y con línea de visión en Fase 2."""

import math
import random
from dataclasses import dataclass
import cv2
import numpy as np
from backend.generar_imagen.fisica.colisiones import (
    circulo_aabb_colisiona,
    hay_linea_vision_despejada,
)


@dataclass
class Proyectil:
    x: float
    y: float
    vx: float
    vy: float
    radio: int = 10
    devuelto: bool = False
    devolvible: bool = True
    es_especial_fase_2: bool = False
    ya_cambio_direccion: bool = False


def crear_proyectil_dirigido(
    ox,
    oy,
    tx,
    ty,
    velocidad=6.0,
    radio=10,
    devolvible=True,
    es_especial_fase_2=False,
):
    """Crea una flecha desde (ox, oy) apuntando en línea recta hacia (tx, ty)."""
    dx = tx - ox
    dy = ty - oy
    dist = max(1.0, math.hypot(dx, dy))
    return Proyectil(
        x=float(ox),
        y=float(oy),
        vx=(dx / dist) * velocidad,
        vy=(dy / dist) * velocidad,
        radio=int(radio),
        devuelto=False,
        devolvible=bool(devolvible),
        es_especial_fase_2=bool(es_especial_fase_2),
    )


def crear_trio_flechas_lateral(w_arena, h_arena, en_fase_2=False, rng=None):
    """
    Genera un trío equidistante de flechas desde el lateral izquierdo o derecho de la arena,
    viajando en un ángulo común del escenario (no teledirigido al jugador).
    - Todas las flechas son devolvibles con espadazo.
    - En Fase 2, 1 de las 3 flechas es especial (color distinto), nace ligeramente adelantada
      y viaja un poco más rápido (6.9 vs 5.9 px/frame).
    """
    gen = rng or random
    desde_izquierda = gen.random() < 0.5
    x_base = 42.0 if desde_izquierda else float(w_arena - 42)
    y_base = gen.uniform(155.0, float(h_arena - 145))

    if y_base < h_arena * 0.42:
        grados = gen.choice((0.0, 14.0, 24.0, 34.0))
    elif y_base > h_arena * 0.65:
        grados = gen.choice((0.0, -14.0, -24.0, -34.0))
    else:
        grados = gen.choice((-26.0, -14.0, 0.0, 14.0, 26.0))

    rad = math.radians(grados)
    ang = rad if desde_izquierda else (math.pi - rad)
    ux = math.cos(ang)
    uy = math.sin(ang)
    nx = -uy
    ny = ux

    separacion = 46.0
    vel_normal = 5.9 if en_fase_2 else 5.8
    vel_especial = 6.9
    idx_especial = gen.randint(0, 2) if en_fase_2 else -1

    flechas = []
    for idx, offset in enumerate((-1.0, 0.0, 1.0)):
        es_especial = idx == idx_especial
        adelanto = 10.0 if es_especial else 0.0
        vel = vel_especial if es_especial else vel_normal

        fx = x_base + nx * (offset * separacion) + ux * adelanto
        fy = y_base + ny * (offset * separacion) + uy * adelanto
        fy = max(48.0, min(float(h_arena - 52), fy))

        flechas.append(
            Proyectil(
                x=float(fx),
                y=float(fy),
                vx=ux * vel,
                vy=uy * vel,
                radio=10,
                devuelto=False,
                devolvible=True,
                es_especial_fase_2=es_especial,
                ya_cambio_direccion=False,
            )
        )
    return flechas


def actualizar_proyectiles(
    proyectiles,
    jugador,
    objetivo_rect,
    w_arena,
    h_arena,
    vel_retorno=11.5,
    plataformas=None,
):
    """
    Avanza las flechas, evalúa desvío único de la flecha especial cuando existe línea recta
    sin plataformas hacia el jugador, parry con espada e impactos.
    Retorna (proyectiles_restantes, impactos_al_objetivo, jugador_murio).
    """
    hitbox_espada = jugador.obtener_hitbox_espada()
    jx, jy, jw, jh = jugador.obtener_hitbox()
    cx_jug = jx + jw / 2.0
    cy_jug = jy + jh / 2.0

    bx, by, bw, bh = objetivo_rect
    cx_obj = bx + bw / 2.0
    cy_obj = by + bh / 2.0

    restantes = []
    impactos_objetivo = 0
    jugador_murio = False

    for p in proyectiles:
        p.x += p.vx
        p.y += p.vy

        # 0. En Fase 2, la flecha especial gira una única vez si hay línea recta libre de plataformas
        if (
            p.es_especial_fase_2
            and not p.ya_cambio_direccion
            and not p.devuelto
            and 65.0 <= p.x <= float(w_arena - 65)
        ):
            dx_j = cx_jug - p.x
            dy_j = cy_jug - p.y
            dist_j = math.hypot(dx_j, dy_j)
            if dist_j >= 55.0 and hay_linea_vision_despejada(p.x, p.y, cx_jug, cy_jug, plataformas):
                rapidez = max(6.9, math.hypot(p.vx, p.vy))
                p.vx = (dx_j / dist_j) * rapidez
                p.vy = (dy_j / dist_j) * rapidez
                p.ya_cambio_direccion = True

        # 1. Parry con espadazo (todas las flechas devolvibles se devuelven al jefe)
        if p.devolvible and not p.devuelto and hitbox_espada is not None:
            sx, sy, sw, sh = hitbox_espada
            if circulo_aabb_colisiona(p.x, p.y, p.radio, sx, sy, sw, sh):
                p.devuelto = True
                dx = cx_obj - p.x
                dy = cy_obj - p.y
                dist = max(1.0, math.hypot(dx, dy))
                p.vx = (dx / dist) * vel_retorno
                p.vy = (dy / dist) * vel_retorno

        # 2. Impacto contra el jefe u objetivo
        if p.devuelto:
            if circulo_aabb_colisiona(p.x, p.y, p.radio, bx, by, bw, bh):
                impactos_objetivo += 1
                continue
        else:
            # 3. Impacto contra el jugador
            if jugador.invulnerable_ticks <= 0 and circulo_aabb_colisiona(
                p.x, p.y, p.radio, jx, jy, jw, jh
            ):
                if jugador.recibir_dano(1):
                    jugador_murio = True
                continue

        if 0.0 <= p.x <= w_arena and 0.0 <= p.y <= h_arena:
            restantes.append(p)

    return restantes, impactos_objetivo, jugador_murio


def dibujar_proyectiles(img, proyectiles):
    """Dibuja cada proyectil como una flecha cuya punta señala la dirección (vx, vy)."""
    for p in proyectiles:
        mag = math.hypot(p.vx, p.vy)
        if mag > 1e-6:
            ux, uy = p.vx / mag, p.vy / mag
        else:
            ux, uy = 1.0, 0.0
        px, py = -uy, ux

        if p.devuelto:
            color_asta = (90, 210, 255)
            color_punta = (225, 255, 255)
            color_borde = (25, 130, 210)
        elif p.es_especial_fase_2:
            color_asta = (195, 155, 20)
            color_punta = (255, 235, 55) if not p.ya_cambio_direccion else (255, 250, 140)
            color_borde = (95, 55, 10)
        else:
            color_asta = (45, 55, 165)
            color_punta = (60, 80, 240)
            color_borde = (20, 25, 95)

        cola_x = p.x - ux * 14.0
        cola_y = p.y - uy * 14.0
        cuello_x = p.x + ux * 4.0
        cuello_y = p.y + uy * 4.0
        punta_x = p.x + ux * 15.0
        punta_y = p.y + uy * 15.0

        # Plumas traseras
        for signo in (-1.0, 1.0):
            pluma_x = int(round(cola_x - ux * 4.0 + px * 5.0 * signo))
            pluma_y = int(round(cola_y - uy * 4.0 + py * 5.0 * signo))
            cv2.line(
                img,
                (int(round(cola_x)), int(round(cola_y))),
                (pluma_x, pluma_y),
                color_punta,
                2,
                cv2.LINE_AA,
            )

        # Asta central
        cv2.line(
            img,
            (int(round(cola_x)), int(round(cola_y))),
            (int(round(cuello_x)), int(round(cuello_y))),
            color_asta,
            3,
            cv2.LINE_AA,
        )

        # Punta triangular orientada según la velocidad
        pts = np.array(
            [
                [int(round(punta_x)), int(round(punta_y))],
                [int(round(p.x + ux * 2.0 + px * 6.5)), int(round(p.y + uy * 2.0 + py * 6.5))],
                [int(round(p.x + ux * 2.0 - px * 6.5)), int(round(p.y + uy * 2.0 - py * 6.5))],
            ],
            dtype=np.int32,
        )
        cv2.fillPoly(img, [pts], color_punta)
        cv2.polylines(img, [pts], isClosed=True, color=color_borde, thickness=1, lineType=cv2.LINE_AA)
