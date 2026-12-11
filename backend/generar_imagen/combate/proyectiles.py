"""Cohetes Pixel-Art con estela de humo (y estela roja en el rápido de Fase 2) y parry direccional."""

import math
import random
from dataclasses import dataclass, field
import cv2
import numpy as np
from backend.generar_imagen.fisica.colisiones import (
    circulo_aabb_colisiona,
    hay_linea_vision_despejada,
)


@dataclass
class Proyectil:
    """Representa un cohete propulsado con su propia estela de partículas Pixel-Art."""

    x: float
    y: float
    vx: float
    vy: float
    radio: int = 10
    devuelto: bool = False
    devolvible: bool = True
    es_especial_fase_2: bool = False
    ya_cambio_direccion: bool = False
    ticks_vuelo: int = 0
    estela: list = field(default_factory=list)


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
    """Crea un cohete desde (ox, oy) apuntando inicialmente en línea recta hacia (tx, ty)."""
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
    Genera un trío equidistante de cohetes desde el lateral izquierdo o derecho de la arena,
    viajando en un ángulo común del escenario (no teledirigido al jugador).
    - Todos los cohetes son devolvibles en la dirección del espadazo.
    - En Fase 2, 1 de los 3 cohetes es el cohete rápido sobrecargado (nace adelantado, viaja a
      6.9 vs 5.9 px/frame y deja una estela roja intensa).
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

    cohetes = []
    for idx, offset in enumerate((-1.0, 0.0, 1.0)):
        es_especial = idx == idx_especial
        adelanto = 10.0 if es_especial else 0.0
        vel = vel_especial if es_especial else vel_normal

        fx = x_base + nx * (offset * separacion) + ux * adelanto
        fy = y_base + ny * (offset * separacion) + uy * adelanto
        fy = max(48.0, min(float(h_arena - 52), fy))

        cohetes.append(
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
    return cohetes


crear_trio_cohetes_lateral = crear_trio_flechas_lateral


def _emitir_estela_cohete(p, rafaga_giro=False):
    """Agrega partículas de humo (o estela roja intensa si es el cohete rápido de Fase 2)."""
    mag = math.hypot(p.vx, p.vy)
    ux, uy = (p.vx / mag, p.vy / mag) if mag > 1e-6 else (1.0, 0.0)
    px, py = -uy, ux

    cola_x = p.x - ux * 13.0
    cola_y = p.y - uy * 13.0

    # Avanzar partículas existentes de la estela
    vivas = []
    for part in p.estela:
        part["ttl"] -= 1
        if part["ttl"] <= 0:
            continue
        part["x"] += part["vx"]
        part["y"] += part["vy"]
        part["vx"] *= 0.92
        part["vy"] *= 0.92
        vivas.append(part)

    if rafaga_giro:
        # Chispazo rojo carmesí al encender propulsor lateral de giro en Fase 2
        for _ in range(6):
            ang = random.uniform(0.0, 2.0 * math.pi)
            vel_c = random.uniform(1.0, 3.0)
            vivas.append(
                {
                    "x": cola_x,
                    "y": cola_y,
                    "vx": math.cos(ang) * vel_c,
                    "vy": math.sin(ang) * vel_c,
                    "ttl": 14,
                    "max_ttl": 14,
                    "tipo": "roja_chispa",
                }
            )

    if p.devuelto:
        tipo = "parry"
        ttl = 14
        dispersion = random.uniform(-2.0, 2.0)
        vivas.append(
            {
                "x": cola_x + px * dispersion,
                "y": cola_y + py * dispersion,
                "vx": -ux * 0.6 + px * random.uniform(-0.3, 0.3),
                "vy": -uy * 0.6 + py * random.uniform(-0.3, 0.3),
                "ttl": ttl,
                "max_ttl": ttl,
                "tipo": tipo,
            }
        )
    elif p.es_especial_fase_2:
        # Cohete rápido de Fase 2: estela roja densa + chispas escarlata
        dispersion = random.uniform(-2.4, 2.4)
        vivas.append(
            {
                "x": cola_x + px * dispersion,
                "y": cola_y + py * dispersion,
                "vx": -ux * 0.85 + px * random.uniform(-0.55, 0.55),
                "vy": -uy * 0.85 + py * random.uniform(-0.55, 0.55),
                "ttl": 18,
                "max_ttl": 18,
                "tipo": "roja",
            }
        )
        if p.ticks_vuelo % 2 == 0:
            vivas.append(
                {
                    "x": cola_x + px * random.uniform(-3.5, 3.5),
                    "y": cola_y + py * random.uniform(-3.5, 3.5),
                    "vx": -ux * 1.4 + px * random.uniform(-0.9, 0.9),
                    "vy": -uy * 1.4 + py * random.uniform(-0.9, 0.9),
                    "ttl": 11,
                    "max_ttl": 11,
                    "tipo": "roja_chispa",
                }
            )
    else:
        # Cohete normal: bocanadas de humo gris/blanco clásico
        if p.ticks_vuelo % 2 == 0:
            dispersion = random.uniform(-2.0, 2.0)
            vivas.append(
                {
                    "x": cola_x + px * dispersion,
                    "y": cola_y + py * dispersion,
                    "vx": -ux * 0.45 + px * random.uniform(-0.35, 0.35),
                    "vy": -uy * 0.45 + py * random.uniform(-0.35, 0.35) - 0.12,
                    "ttl": 19,
                    "max_ttl": 19,
                    "tipo": "humo",
                }
            )

    if len(vivas) > 22:
        vivas = vivas[-22:]
    p.estela = vivas


def _direccion_espadazo_jugador(jugador):
    """Determina el vector unitario exacto del espadazo actual (sin auto-apuntar al Jefe)."""
    if getattr(jugador, "atacando_abajo", False) and not getattr(jugador, "en_suelo", False):
        return 0.0, 1.0
    return (1.0, 0.0) if getattr(jugador, "mirando_derecha", True) else (-1.0, 0.0)


def actualizar_proyectiles(
    proyectiles,
    jugador,
    objetivo_rect,
    w_arena,
    h_arena,
    vel_retorno=11.5,
    plataformas=None,
    gestor_muros=None,
):
    """
    Avanza los cohetes y sus estelas, evalúa el giro único por línea de visión del cohete rápido
    de Fase 2, el parry siguiendo la dirección del espadazo (sin geolocalizar al Jefe) y detonaciones.
    Retorna (proyectiles_restantes, impactos_al_objetivo, jugador_murio).
    """
    hitbox_espada = jugador.obtener_hitbox_espada()
    jx, jy, jw, jh = jugador.obtener_hitbox()
    cx_jug = jx + jw / 2.0
    cy_jug = jy + jh / 2.0

    bx, by, bw, bh = objetivo_rect

    restantes = []
    impactos_objetivo = 0
    jugador_murio = False

    for p in proyectiles:
        p.ticks_vuelo += 1
        p.x += p.vx
        p.y += p.vy
        giro_este_tick = False

        # 0. En Fase 2, el cohete rápido gira una única vez si hay línea recta libre de muros
        if (
            p.es_especial_fase_2
            and not p.ya_cambio_direccion
            and not p.devuelto
            and 65.0 <= p.x <= float(w_arena - 65)
        ):
            dx_j = cx_jug - p.x
            dy_j = cy_jug - p.y
            dist_j = math.hypot(dx_j, dy_j)
            obs_linea = (
                gestor_muros.obtener_obstaculos_solidos()
                if gestor_muros is not None
                else list(plataformas or ())
            )
            if dist_j >= 55.0 and hay_linea_vision_despejada(p.x, p.y, cx_jug, cy_jug, obs_linea):
                rapidez = max(6.9, math.hypot(p.vx, p.vy))
                p.vx = (dx_j / dist_j) * rapidez
                p.vy = (dy_j / dist_j) * rapidez
                p.ya_cambio_direccion = True
                giro_este_tick = True

        # 1. Parry con espadazo: devuelve el cohete en la DIRECCIÓN DEL ESPADAZO (no geolocaliza al jefe)
        if p.devolvible and not p.devuelto and hitbox_espada is not None:
            sx, sy, sw, sh = hitbox_espada
            if circulo_aabb_colisiona(p.x, p.y, p.radio, sx, sy, sw, sh):
                p.devuelto = True
                dir_x, dir_y = _direccion_espadazo_jugador(jugador)
                p.vx = dir_x * vel_retorno
                p.vy = dir_y * vel_retorno

        _emitir_estela_cohete(p, rafaga_giro=giro_este_tick)

        # 2. Impacto contra el jefe u objetivo si fue devuelto en su dirección
        if p.devuelto:
            if circulo_aabb_colisiona(p.x, p.y, p.radio, bx, by, bw, bh):
                impactos_objetivo += 1
                continue
        else:
            # 3. Cohete enemigo contra el escudo [Q] del jugador: detona en su borde
            if getattr(jugador, "escudo_activo", False) and jugador.escudo_bloquea_circulo(p.x, p.y, p.radio):
                jugador.registrar_impacto_escudo(p.x, p.y, roja=p.es_especial_fase_2)
                continue

            # 4. Impacto contra muros creados por el jugador (pequeña explosión y rompe un pedacito)
            if gestor_muros is not None and gestor_muros.impactar_proyectil(
                p.x, p.y, p.vx, p.vy, es_especial=p.es_especial_fase_2
            ):
                continue

            # 5. Impacto contra el jugador
            if jugador.invulnerable_ticks <= 0 and circulo_aabb_colisiona(
                p.x, p.y, p.radio, jx, jy, jw, jh
            ):
                if jugador.recibir_dano(1):
                    jugador_murio = True
                continue

        if -20.0 <= p.x <= (w_arena + 20.0) and -20.0 <= p.y <= (h_arena + 20.0):
            restantes.append(p)

    return restantes, impactos_objetivo, jugador_murio


def _dibujar_estela(img, estela):
    """Dibuja las bocanadas Pixel-Art de humo o estela roja detrás del cohete."""
    for part in estela:
        vida = part["ttl"] / float(max(1, part["max_ttl"]))
        px = int(round(part["x"]))
        py = int(round(part["y"]))
        tipo = part["tipo"]

        if tipo == "roja":
            # Estela roja intensa para el cohete rápido de Fase 2
            if vida > 0.68:
                color = (45, 75, 255)   # Escarlata brillante (BGR)
                tam = 4
            elif vida > 0.35:
                color = (30, 28, 215)   # Rojo carmesí puro
                tam = 6
            else:
                color = (32, 20, 128)   # Humo rojo oscuro disipándose
                tam = 6
        elif tipo == "roja_chispa":
            color = (85, 130, 255) if vida > 0.5 else (35, 35, 235)
            tam = 2
        elif tipo == "parry":
            color = (255, 240, 130) if vida > 0.5 else (230, 180, 60)
            tam = 4
        else:
            # Humo clásico gris/blanco en bloques Pixel-Art que se expanden al disiparse
            if vida > 0.66:
                color = (222, 226, 228)
                tam = 4
            elif vida > 0.33:
                color = (168, 174, 178)
                tam = 6
            else:
                color = (120, 126, 132)
                tam = 6

        mitad = tam // 2
        cv2.rectangle(img, (px - mitad, py - mitad), (px - mitad + tam, py - mitad + tam), color, -1)


def dibujar_proyectiles(img, proyectiles):
    """Dibuja primero las estelas de humo/fuego rojo y luego cada cohete Pixel-Art."""
    for p in proyectiles:
        if p.estela:
            _dibujar_estela(img, p.estela)

    for p in proyectiles:
        mag = math.hypot(p.vx, p.vy)
        ux, uy = (p.vx / mag, p.vy / mag) if mag > 1e-6 else (1.0, 0.0)
        px, py = -uy, ux

        if p.devuelto:
            c_cuerpo = (210, 230, 245)
            c_ojiva = (255, 225, 75)
            c_aleta = (180, 135, 35)
            c_borde = (45, 75, 110)
            c_llama_ext = (255, 210, 50)
            c_llama_int = (255, 255, 220)
        elif p.es_especial_fase_2:
            c_cuerpo = (48, 42, 68)
            c_ojiva = (35, 35, 245)
            c_aleta = (25, 25, 185)
            c_borde = (18, 14, 30)
            c_llama_ext = (30, 35, 245)
            c_llama_int = (110, 170, 255)
        else:
            c_cuerpo = (135, 142, 148)
            c_ojiva = (50, 65, 215)
            c_aleta = (70, 76, 84)
            c_borde = (28, 32, 36)
            c_llama_ext = (35, 140, 250)
            c_llama_int = (160, 240, 255)

        cola_x = p.x - ux * 10.0
        cola_y = p.y - uy * 10.0
        frente_x = p.x + ux * 6.0
        frente_y = p.y + uy * 6.0
        punta_x = p.x + ux * 15.0
        punta_y = p.y + uy * 15.0

        # 1. Llama viva pulsante en la tobera trasera
        largo_llama = 7.0 + (2.5 if (p.ticks_vuelo % 4 < 2) else 0.0)
        llama_pts = np.array(
            [
                [int(round(cola_x - ux * largo_llama)), int(round(cola_y - uy * largo_llama))],
                [int(round(cola_x + px * 3.8)), int(round(cola_y + py * 3.8))],
                [int(round(cola_x - px * 3.8)), int(round(cola_y - py * 3.8))],
            ],
            dtype=np.int32,
        )
        cv2.fillPoly(img, [llama_pts], c_llama_ext)
        cv2.circle(img, (int(round(cola_x - ux * 2.0)), int(round(cola_y - uy * 2.0))), 2, c_llama_int, -1)

        # 2. Aletas estabilizadoras traseras
        for signo in (-1.0, 1.0):
            aleta_pts = np.array(
                [
                    [int(round(cola_x + ux * 3.5)), int(round(cola_y + uy * 3.5))],
                    [int(round(cola_x - ux * 2.5 + px * 7.5 * signo)), int(round(cola_y - uy * 2.5 + py * 7.5 * signo))],
                    [int(round(cola_x - ux * 1.0 + px * 3.5 * signo)), int(round(cola_y - uy * 1.0 + py * 3.5 * signo))],
                ],
                dtype=np.int32,
            )
            cv2.fillPoly(img, [aleta_pts], c_aleta)
            cv2.polylines(img, [aleta_pts], True, c_borde, 1)

        # 3. Fuselaje cilíndrico del cohete
        semi_ancho = 4.2
        cuerpo_pts = np.array(
            [
                [int(round(cola_x + px * semi_ancho)), int(round(cola_y + py * semi_ancho))],
                [int(round(frente_x + px * semi_ancho)), int(round(frente_y + py * semi_ancho))],
                [int(round(frente_x - px * semi_ancho)), int(round(frente_y - py * semi_ancho))],
                [int(round(cola_x - px * semi_ancho)), int(round(cola_y - py * semi_ancho))],
            ],
            dtype=np.int32,
        )
        cv2.fillPoly(img, [cuerpo_pts], c_cuerpo)
        cv2.polylines(img, [cuerpo_pts], True, c_borde, 1)

        # Franja luminosa central en el fuselaje
        cv2.line(
            img,
            (int(round(cola_x + ux * 2.0 + px * 1.5)), int(round(cola_y + uy * 2.0 + py * 1.5))),
            (int(round(frente_x - ux * 1.0 + px * 1.5)), int(round(frente_y - uy * 1.0 + py * 1.5))),
            (225, 232, 238) if not p.es_especial_fase_2 else (90, 95, 255),
            1,
        )

        # 4. Ojiva cónica delantera
        ojiva_pts = np.array(
            [
                [int(round(punta_x)), int(round(punta_y))],
                [int(round(frente_x + px * (semi_ancho + 0.6))), int(round(frente_y + py * (semi_ancho + 0.6)))],
                [int(round(frente_x - px * (semi_ancho + 0.6))), int(round(frente_y - py * (semi_ancho + 0.6)))],
            ],
            dtype=np.int32,
        )
        cv2.fillPoly(img, [ojiva_pts], c_ojiva)
        cv2.polylines(img, [ojiva_pts], True, c_borde, 1)
