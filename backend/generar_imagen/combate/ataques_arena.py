"""Ataques de arena: rayos horizontales, ondas en suelo y ola de rayos del cielo bloqueables por plataformas."""

from dataclasses import dataclass
import random
import cv2
from backend.generar_imagen.fisica.colisiones import EPSILON, aabb_colisiona


@dataclass
class RayoHorizontal:
    """Haz horizontal con fase de aviso previo antes de volverse letal."""

    y: float
    alto: float = 22.0
    ticks_aviso: int = 45
    ticks_activo: int = 18
    margen_x: float = 30.0
    ya_perforo_plataformas: bool = False

    @property
    def esta_activo(self):
        return self.ticks_aviso <= 0 and self.ticks_activo > 0

    @property
    def terminado(self):
        return self.ticks_aviso <= 0 and self.ticks_activo <= 0


@dataclass
class OndaSuelo:
    """Onda de choque baja que recorre el piso hacia izquierda o derecha."""

    x: float
    y: float
    vx: float
    ancho: float = 22.0
    alto: float = 28.0


@dataclass
class RayoCielo:
    """Columna de rayo vertical que cae desde el techo y se detiene sobre las plataformas."""

    x: float
    ancho: float
    retraso: int = 0
    ticks_aviso: int = 42
    ticks_activo: int = 24

    @property
    def terminado(self):
        return self.retraso <= 0 and self.ticks_aviso <= 0 and self.ticks_activo <= 0


def calcular_segmentos_rayo_cielo(rx, rw, y_techo, suelo_y, plataformas):
    """
    Divide la columna vertical [rx, rx + rw] según los bordes de las plataformas que la cubren,
    cortando cada tramo exactamente sobre la superficie superior (oy) de la plataforma más alta.
    """
    x_fin = rx + rw
    cortes = {float(rx), float(x_fin)}
    for ox, oy, ow, _ in plataformas or ():
        if ox + EPSILON < x_fin and rx + EPSILON < ox + ow:
            cortes.add(float(max(rx, ox)))
            cortes.add(float(min(x_fin, ox + ow)))

    puntos = sorted(cortes)
    segmentos = []
    for i in range(len(puntos) - 1):
        xa, xb = puntos[i], puntos[i + 1]
        if xb - xa <= 0.5:
            continue
        mid_x = (xa + xb) / 2.0
        topes = [
            float(oy)
            for ox, oy, ow, _ in (plataformas or ())
            if ox <= mid_x <= ox + ow and oy > y_techo
        ]
        y_tope = min(topes) if topes else float(suelo_y)
        segmentos.append((xa, float(y_techo), xb - xa, max(0.0, y_tope - y_techo), bool(topes)))
    return segmentos


def generar_ola_rayos_cielo(w_arena, ida_y_vuelta=False, rng=None):
    """
    Genera una ola progresiva de rayos desde el cielo que barre toda la arena.
    En Fase 2 (ida_y_vuelta=True) realiza una pasada de ida y otra de vuelta dentro de los 10s.
    """
    gen = rng or random
    x_min = 30.0
    x_max = float(w_arena - 30)
    ancho_col = 56.0

    columnas = []
    cx = x_min
    while cx < x_max - 1.0:
        w_col = min(ancho_col, x_max - cx)
        columnas.append((cx, w_col))
        cx += ancho_col

    if gen.random() < 0.5:
        columnas_ida = list(reversed(columnas))
    else:
        columnas_ida = list(columnas)

    rayos = []
    if not ida_y_vuelta:
        paso = 22
        for idx, (rx, rw) in enumerate(columnas_ida):
            rayos.append(RayoCielo(x=rx, ancho=rw, retraso=idx * paso, ticks_aviso=44, ticks_activo=24))
    else:
        paso = 12
        for idx, (rx, rw) in enumerate(columnas_ida):
            rayos.append(RayoCielo(x=rx, ancho=rw, retraso=idx * paso, ticks_aviso=38, ticks_activo=22))
        inicio_vuelta = len(columnas_ida) * paso + 20
        for idx, (rx, rw) in enumerate(reversed(columnas_ida)):
            rayos.append(
                RayoCielo(x=rx, ancho=rw, retraso=inicio_vuelta + idx * paso, ticks_aviso=38, ticks_activo=22)
            )

    return rayos


def actualizar_rayos(rayos, jugador, w_arena, gestor_muros=None):
    """
    Avanza temporizadores de rayos horizontales, perfora muros creados y evalúa daño al jugador.
    Retorna (rayos_restantes, jugador_murio).
    """
    jx, jy, jw, jh = jugador.obtener_hitbox()
    restantes = []
    jugador_murio = False

    for rayo in rayos:
        if rayo.ticks_aviso > 0:
            rayo.ticks_aviso -= 1
        else:
            if not rayo.ya_perforo_plataformas and rayo.ticks_activo > 0:
                if gestor_muros is not None:
                    ancho_haz = float(w_arena) - 2.0 * rayo.margen_x
                    gestor_muros.aplicar_dano_laser_rect(
                        rayo.margen_x, rayo.y, ancho_haz, rayo.alto, instantaneo=True
                    )
                rayo.ya_perforo_plataformas = True

            rayo.ticks_activo -= 1
            if rayo.ticks_activo >= 0 and jugador.invulnerable_ticks <= 0:
                ancho_haz = float(w_arena) - 2.0 * rayo.margen_x
                if aabb_colisiona(jx, jy, jw, jh, rayo.margen_x, rayo.y, ancho_haz, rayo.alto):
                    if jugador.recibir_dano(1):
                        jugador_murio = True

        if not rayo.terminado:
            restantes.append(rayo)

    return restantes, jugador_murio


def actualizar_rayos_cielo(
    rayos_cielo,
    jugador,
    plataformas,
    y_techo=30.0,
    suelo_y=560.0,
    gestor_muros=None,
):
    """
    Avanza la ola de rayos del cielo, recortando cada rayo contra los muros creados por el jugador
    y erosionando gradualmente la superficie impactada hasta abrirle un agujero.
    Retorna (rayos_restantes, jugador_murio).
    """
    jx, jy, jw, jh = jugador.obtener_hitbox()
    restantes = []
    jugador_murio = False

    for rayo in rayos_cielo:
        if rayo.retraso > 0:
            rayo.retraso -= 1
        elif rayo.ticks_aviso > 0:
            rayo.ticks_aviso -= 1
        else:
            rayo.ticks_activo -= 1
            if rayo.ticks_activo >= 0:
                plats_activas = (
                    gestor_muros.obtener_obstaculos_solidos()
                    if gestor_muros is not None
                    else list(plataformas or ())
                )

                segmentos = calcular_segmentos_rayo_cielo(rayo.x, rayo.ancho, y_techo, suelo_y, plats_activas)

                if jugador.invulnerable_ticks <= 0:
                    for sx, sy, sw, sh, _ in segmentos:
                        if aabb_colisiona(jx, jy, jw, jh, sx, sy, sw, sh):
                            if jugador.recibir_dano(1):
                                jugador_murio = True
                            break

                # Quemar gradualmente los muros tácticos que están frenando este haz vertical
                if rayo.ticks_activo > 0 and gestor_muros is not None:
                    for sx, sy, sw, sh, bloqueado in segmentos:
                        if not bloqueado:
                            continue
                        y_impacto = sy + sh
                        gestor_muros.aplicar_dano_laser_rect(
                            sx, y_impacto - 1.0, sw, 6.0, instantaneo=False
                        )

        if not rayo.terminado:
            restantes.append(rayo)

    return restantes, jugador_murio


def actualizar_ondas_suelo(ondas, jugador, w_arena, gestor_muros=None):
    """
    Avanza ondas rasantes por el piso, frenándolas si chocan con muros tácticos bajos,
    y evalúa colisión con el jugador. Retorna (ondas_restantes, jugador_murio).
    """
    jx, jy, jw, jh = jugador.obtener_hitbox()
    muros_solidos = gestor_muros.obtener_obstaculos_solidos() if gestor_muros is not None else ()
    restantes = []
    jugador_murio = False

    for onda in ondas:
        onda.x += onda.vx
        bloqueada = False
        for mx, my, mw, mh in muros_solidos:
            if aabb_colisiona(onda.x, onda.y, onda.ancho, onda.alto, mx, my, mw, mh):
                gestor_muros.aplicar_dano_laser_rect(
                    onda.x, onda.y, onda.ancho, onda.alto, instantaneo=False
                )
                bloqueada = True
                break
        if bloqueada:
            continue

        if jugador.invulnerable_ticks <= 0 and aabb_colisiona(
            jx, jy, jw, jh, onda.x, onda.y, onda.ancho, onda.alto
        ):
            if jugador.recibir_dano(1):
                jugador_murio = True
            continue

        if 20.0 <= onda.x + onda.ancho and onda.x <= float(w_arena - 20):
            restantes.append(onda)

    return restantes, jugador_murio


def dibujar_rayos(img, rayos, w_arena):
    """Renderiza líneas de advertencia parpadeantes y haces activos en OpenCV."""
    for rayo in rayos:
        x1 = int(round(rayo.margen_x))
        x2 = int(round(w_arena - rayo.margen_x))
        y1 = int(round(rayo.y))
        y2 = int(round(rayo.y + rayo.alto))
        cy = (y1 + y2) // 2

        if rayo.ticks_aviso > 0:
            if (rayo.ticks_aviso // 4) % 2 == 0:
                cv2.line(img, (x1, cy), (x2, cy), (60, 140, 255), 2)
                cv2.rectangle(img, (x1, y1), (x2, y2), (90, 160, 255), 1)
            cv2.circle(img, (x1 + 8, cy), 6, (40, 80, 255), -1)
            cv2.circle(img, (x2 - 8, cy), 6, (40, 80, 255), -1)
        elif rayo.ticks_activo > 0:
            cv2.rectangle(img, (x1, y1), (x2, y2), (50, 60, 255), -1)
            cv2.rectangle(img, (x1, y1 + 5), (x2, max(y1 + 6, y2 - 5)), (210, 245, 255), -1)


def dibujar_rayos_cielo(img, rayos_cielo, plataformas, y_techo=30.0, suelo_y=560.0):
    """Renderiza avisos en el techo y columnas activas cortadas sobre las plataformas."""
    for rayo in rayos_cielo:
        if rayo.retraso > 0:
            continue

        x1 = int(round(rayo.x))
        x2 = int(round(rayo.x + rayo.ancho))
        y1 = int(round(y_techo))

        if rayo.ticks_aviso > 0:
            if (rayo.ticks_aviso // 4) % 2 == 0:
                cv2.rectangle(img, (x1 + 2, y1), (x2 - 2, y1 + 14), (60, 190, 255), -1)
                segmentos = calcular_segmentos_rayo_cielo(rayo.x, rayo.ancho, y_techo, suelo_y, plataformas)
                for sx, sy, sw, sh, _ in segmentos:
                    mx = int(round(sx + sw / 2.0))
                    cv2.line(img, (mx, int(round(sy))), (mx, int(round(sy + sh))), (170, 225, 255), 1)
        elif rayo.ticks_activo > 0:
            segmentos = calcular_segmentos_rayo_cielo(rayo.x, rayo.ancho, y_techo, suelo_y, plataformas)
            for sx, sy, sw, sh, bloqueado in segmentos:
                sx1, sy1 = int(round(sx)), int(round(sy))
                sx2, sy2 = int(round(sx + sw)), int(round(sy + sh))
                cv2.rectangle(img, (sx1, sy1), (sx2, sy2), (245, 175, 45), -1)
                if sx2 - sx1 > 10:
                    cv2.rectangle(img, (sx1 + 5, sy1), (sx2 - 5, sy2), (255, 250, 200), -1)
                if bloqueado:
                    cv2.rectangle(img, (sx1, max(sy1, sy2 - 5)), (sx2, sy2), (255, 255, 255), -1)


def dibujar_ondas_suelo(img, ondas):
    """Renderiza las ondas de choque rasantes sobre el piso."""
    for onda in ondas:
        x1 = int(round(onda.x))
        y1 = int(round(onda.y))
        x2 = int(round(onda.x + onda.ancho))
        y2 = int(round(onda.y + onda.alto))
        cv2.rectangle(img, (x1, y1), (x2, y2), (40, 90, 235), -1)
        cv2.rectangle(img, (x1 + 3, y1 + 4), (x2 - 3, y2), (170, 235, 255), -1)
        cv2.rectangle(img, (x1, y1), (x2, y2), (25, 35, 130), 2)
