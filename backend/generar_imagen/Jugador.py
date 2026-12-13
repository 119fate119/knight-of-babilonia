"""Entidad del Caballero en el lienzo OpenCV: física, wall-slide, wall-jump, espada, boomerang y escudo [Q]."""

import math
import random
import cv2
import numpy as np
from backend.generar_imagen.SpriteCaballero import SpriteCaballero
from backend.generar_imagen.combate.boomerang import Boomerang
from backend.generar_imagen.fisica.colisiones import (
    EPSILON,
    colisiona_con_obstaculos,
    mover_top_down,
    resolver_eje_x,
    resolver_eje_y,
)


class Jugador:
    """
    Representa al Caballero procedural en el lienzo OpenCV.
    - Hitbox física intacta (28x42 de pie, 28x22 agachado, 28x28 top-down) con lienzo visual expandido.
    - Agarre automático a paredes verticales en el aire, deslizamiento pasivo sin daño por caída
      y salto en pared (wall-jump) encadenable en la misma pared o entre paredes.
    - 5 Corazones de vida (10 medios corazones), Espadazo ('click_izq') y Boomerang ('click_der').
    """

    ANCHO_COMBATE = 28
    ALTO_DE_PIE = 42
    ALTO_AGACHADO = 22
    TAM_TOP_DOWN = 28

    MAX_MEDIOS_CORAZONES = 10
    DURACION_ATAQUE_FRAMES = 12
    COOLDOWN_ATAQUE_FRAMES = 16
    ALCANCE_ESPADA_X = 36
    ALTO_ESPADA_ABAJO = 28
    VEL_ATAQUE_ABAJO = 13.8
    IMPULSO_REBOTE_POGO = -13.0
    DURACION_LANZAMIENTO_BOOMERANG = 12

    # Escudo de invulnerabilidad [Q]: 2 s activo (te deja quieto) y 6 s de cooldown al terminar
    DURACION_ESCUDO_TICKS = 120
    COOLDOWN_ESCUDO_TICKS = 360
    RADIO_ESCUDO = 36

    # Parámetros de Wall-Slide y Wall-Jump
    VEL_DESLIZAMIENTO_PARED = 2.1
    ACEL_DESLIZAMIENTO_PARED = 0.28
    IMPULSO_WALL_JUMP_X = 7.6
    IMPULSO_WALL_JUMP_Y = -14.2
    DURACION_IMPULSO_PARED = 11
    TICKS_DESPEGUE_PARED = 6
    TICKS_COYOTE_PARED = 6
    TICKS_BUFFER_SALTO = 7
    SOLAPE_MIN_PARED_Y = 10.0
    TOLERANCIA_CONTACTO_PARED_X = 1.25

    def __init__(self, personaje_db=None, velocidad=6.0, ancho=TAM_TOP_DOWN, alto=TAM_TOP_DOWN):
        self.personaje_db = personaje_db
        self.x = float(getattr(personaje_db, "x", 0.0)) if personaje_db is not None else 0.0
        self.y = float(getattr(personaje_db, "y", 0.0)) if personaje_db is not None else 0.0
        self.ancho = int(ancho)
        self.alto = int(alto)
        self.velocidad = float(velocidad)

        self.vx = 0.0
        self.vy = 0.0
        self.gravedad = 0.75
        self.impulso_salto = -14.5
        self.max_vel_caida = 16.0
        self.en_suelo = False
        self.agachado = False
        self.mirando_derecha = True
        self.modo_top_down = True
        self.ticks_animacion = 0

        # Estado de pared (-1: muro a la izquierda, 0: libre, +1: muro a la derecha)
        self.en_pared = 0
        self._coyote_pared_ticks = 0
        self._coyote_pared_lado = 0
        self._ticks_soltar_pared = 0
        self._wall_jump_ticks = 0
        self._vx_impulso_pared = 0.0
        self._ultimo_lado_wall_jump = 0
        self._salto_previo = False
        self._buffer_salto_ticks = 0
        self.particulas_pared = []

        self.medios_corazones = self.MAX_MEDIOS_CORAZONES
        self.invulnerable_ticks = 0
        self.atacando_ticks = 0
        self.atacando_abajo = False
        self.cooldown_ataque_ticks = 0
        self.ataque_id = 0

        self.lanzando_boomerang_ticks = 0
        self.boomerang = None
        self._plataformas_ignoradas = []
        self._plataformas_ignoradas_y = set()
        self._plataforma_soporte_idx = None
        self._plataforma_soporte_y = None
        self._reiniciar_escudo()

    @property
    def esta_paralizado(self):
        return self.lanzando_boomerang_ticks > 0 or self.escudo_activo

    @property
    def escudo_activo(self):
        return self.escudo_ticks > 0

    def _reiniciar_escudo(self):
        self.escudo_ticks = 0
        self.cooldown_escudo_ticks = 0
        self._q_previo = False
        self.explosiones_escudo = []

    def obtener_centro_escudo(self):
        """Centro del círculo de invulnerabilidad (pegado al centro de la hitbox)."""
        hx, hy, hw, hh = self.obtener_hitbox()
        return hx + hw / 2.0, hy + hh / 2.0

    def escudo_bloquea_circulo(self, cx, cy, radio):
        """True si el escudo está activo y un círculo (ej. cohete) toca su borde o interior."""
        if not self.escudo_activo:
            return False
        ex, ey = self.obtener_centro_escudo()
        return math.hypot(cx - ex, cy - ey) <= self.RADIO_ESCUDO + radio

    def registrar_impacto_escudo(self, wx, wy, roja=False):
        """Pequeña explosión Pixel-Art en el punto del escudo donde detonó un cohete."""
        ex, ey = self.obtener_centro_escudo()
        dx, dy = wx - ex, wy - ey
        dist = max(1e-6, math.hypot(dx, dy))
        self.explosiones_escudo.append(
            {
                "x": ex + dx / dist * self.RADIO_ESCUDO,
                "y": ey + dy / dist * self.RADIO_ESCUDO,
                "ticks": 0,
                "max_ticks": 12,
                "roja": bool(roja),
            }
        )

    def _actualizar_escudo(self, teclas_activas):
        """Activa el escudo al pulsar Q (flanco de bajada) y gestiona duración y cooldown."""
        vivas = []
        for ex in self.explosiones_escudo:
            ex["ticks"] += 1
            if ex["ticks"] < ex["max_ticks"]:
                vivas.append(ex)
        self.explosiones_escudo = vivas

        q_pulsada = "q" in teclas_activas
        q_recien = q_pulsada and not self._q_previo
        self._q_previo = q_pulsada

        if self.escudo_ticks > 0:
            self.escudo_ticks -= 1
            if self.escudo_ticks == 0:
                self.cooldown_escudo_ticks = self.COOLDOWN_ESCUDO_TICKS
            return

        if self.cooldown_escudo_ticks > 0:
            self.cooldown_escudo_ticks -= 1
            return

        if q_recien and self.lanzando_boomerang_ticks <= 0:
            self.escudo_ticks = self.DURACION_ESCUDO_TICKS
            self.atacando_ticks = 0
            self.atacando_abajo = False
            self.vx = 0.0
            self.vy = max(self.vy, 0.0)
            self.en_pared = 0

    @property
    def deslizando_en_pared(self):
        return self.en_pared != 0 and not self.en_suelo

    def _reiniciar_estado_pared(self):
        self.en_pared = 0
        self._coyote_pared_ticks = 0
        self._coyote_pared_lado = 0
        self._ticks_soltar_pared = 0
        self._wall_jump_ticks = 0
        self._vx_impulso_pared = 0.0
        self._ultimo_lado_wall_jump = 0
        self._salto_previo = False
        self._buffer_salto_ticks = 0
        self.particulas_pared.clear()

    def configurar_modo_top_down(self, spawn_x, spawn_y):
        self.modo_top_down = True
        self.ancho = self.TAM_TOP_DOWN
        self.alto = self.TAM_TOP_DOWN
        self.x = float(spawn_x)
        self.y = float(spawn_y)
        self.vx = 0.0
        self.vy = 0.0
        self.agachado = False
        self.en_suelo = False
        self.atacando_ticks = 0
        self.atacando_abajo = False
        self.cooldown_ataque_ticks = 0
        self.lanzando_boomerang_ticks = 0
        self.boomerang = None
        self._plataformas_ignoradas = []
        self._plataformas_ignoradas_y = set()
        self._plataforma_soporte_idx = None
        self._plataforma_soporte_y = None
        self._reiniciar_estado_pared()
        self._reiniciar_escudo()

    def configurar_modo_combate(self, spawn_x, spawn_y):
        self.modo_top_down = False
        self.ancho = self.ANCHO_COMBATE
        self.alto = self.ALTO_DE_PIE
        self.x = float(spawn_x)
        self.y = float(spawn_y)
        self.vx = 0.0
        self.vy = 0.0
        self.agachado = False
        self.en_suelo = False
        self.mirando_derecha = True
        self.medios_corazones = self.MAX_MEDIOS_CORAZONES
        self.invulnerable_ticks = 0
        self.atacando_ticks = 0
        self.atacando_abajo = False
        self.cooldown_ataque_ticks = 0
        self.ataque_id = 0
        self.lanzando_boomerang_ticks = 0
        self.boomerang = None
        self._plataformas_ignoradas = []
        self._plataformas_ignoradas_y = set()
        self._plataforma_soporte_idx = None
        self._plataforma_soporte_y = None
        self._reiniciar_estado_pared()
        self._reiniciar_escudo()

    def recibir_dano(self, medios_corazones_dano=1):
        """Aplica daño por ataque enemigo (no existe daño por caída) y retorna True si llegó a 0."""
        if self.invulnerable_ticks > 0 or self.escudo_activo:
            return False
        self.medios_corazones = max(0, self.medios_corazones - medios_corazones_dano)
        self.invulnerable_ticks = 35
        return self.medios_corazones <= 0

    def obtener_hitbox(self, x=None, y=None, ancho=None, alto=None):
        """Retorna la hitbox continua en coma flotante (x, y, w, h)."""
        px = self.x if x is None else x
        py = self.y if y is None else y
        pw = self.ancho if ancho is None else ancho
        ph = self.alto if alto is None else alto
        return float(px), float(py), float(pw), float(ph)

    def obtener_hitbox_espada(self):
        """Retorna la caja continua de corte (x, y, w, h) horizontal o hacia abajo en picado."""
        if self.atacando_abajo and not self.en_suelo:
            hx, hy, hw, hh = self.obtener_hitbox()
            return (hx - 4.0, hy + hh - 4.0, hw + 8.0, float(self.ALTO_ESPADA_ABAJO))

        if self.atacando_ticks <= 0:
            return None

        hx, hy, hw, hh = self.obtener_hitbox()
        ancho_corte = float(self.ALCANCE_ESPADA_X)
        alto_corte = hh + 6.0
        cy = hy - 3.0
        cx = (hx + hw - 4.0) if self.mirando_derecha else (hx - ancho_corte + 4.0)
        return cx, cy, ancho_corte, alto_corte

    def rebotar_ataque_abajo(self):
        """Aplica el rebote hacia arriba (pogo) cuando la estocada en caída golpea a un objetivo vulnerable."""
        self.atacando_abajo = False
        self.atacando_ticks = 0
        self.en_suelo = False
        self.en_pared = 0
        self.vy = self.IMPULSO_REBOTE_POGO
        self.cooldown_ataque_ticks = min(self.cooldown_ataque_ticks, 6)

    def actualizar_top_down(self, teclas_activas, limites=None, obstaculos=None):
        """Movimiento 2D top-down a 60 FPS con deslizamiento por muros y esquinas."""
        self.modo_top_down = True
        self.ticks_animacion += 1
        dx = 0.0
        dy = 0.0
        if "d" in teclas_activas:
            dx += self.velocidad
            self.mirando_derecha = True
        if "a" in teclas_activas:
            dx -= self.velocidad
            self.mirando_derecha = False
        if "s" in teclas_activas:
            dy += self.velocidad
        if "w" in teclas_activas:
            dy -= self.velocidad

        if dx != 0.0 and dy != 0.0:
            dx *= 0.7071
            dy *= 0.7071

        self.x, self.y = mover_top_down(
            self.x,
            self.y,
            float(self.ancho),
            float(self.alto),
            dx,
            dy,
            limites=limites,
            obstaculos=obstaculos,
        )
        return int(round(self.x)), int(round(self.y))

    def _detectar_pared_contacto(self, obstaculos):
        """
        Detecta si el caballero toca lateralmente una pared vertical sólida en `obstaculos`.
        Retorna -1 si hay pared a la izquierda, +1 si hay pared a la derecha, o 0 si no toca ninguna.
        Preparado para muros perimetrales y futuros muros laterales móviles de altura finita.
        """
        if not obstaculos:
            return 0

        y_sup = self.y + 4.0
        y_inf = self.y + float(self.alto) - 4.0
        toca_izq = False
        toca_der = False

        for ox, oy, ow, oh in obstaculos:
            if oh < 16.0:
                continue
            solape_y = min(y_inf, float(oy + oh)) - max(y_sup, float(oy))
            if solape_y < self.SOLAPE_MIN_PARED_Y:
                continue

            if abs(self.x - float(ox + ow)) <= self.TOLERANCIA_CONTACTO_PARED_X:
                toca_izq = True
            if abs((self.x + float(self.ancho)) - float(ox)) <= self.TOLERANCIA_CONTACTO_PARED_X:
                toca_der = True

        if self.en_pared == -1 and toca_izq:
            return -1
        if self.en_pared == 1 and toca_der:
            return 1
        if toca_izq:
            return -1
        if toca_der:
            return 1
        return 0

    def _emitir_particulas_pared(self, lado, cantidad=1, es_salto=False):
        wx = self.x if lado == -1 else (self.x + float(self.ancho))
        dir_afuera = 1.0 if lado == -1 else -1.0
        colores = ((220, 228, 222), (170, 182, 175), (245, 245, 235), (195, 230, 255))

        for i in range(cantidad):
            if es_salto:
                py = self.y + float(self.alto) * 0.65 + random.uniform(-8.0, 8.0)
                vx = dir_afuera * random.uniform(1.2, 3.8)
                vy = random.uniform(-2.6, 0.8)
                ttl = random.randint(12, 20)
                tam = random.choice((2, 4))
            else:
                offset_y = 11.0 if (i % 2 == 0) else (float(self.alto) - 8.0)
                py = self.y + offset_y + random.uniform(-2.0, 2.0)
                vx = dir_afuera * random.uniform(0.35, 1.35)
                vy = random.uniform(-1.3, -0.3)
                ttl = random.randint(10, 16)
                tam = 2

            self.particulas_pared.append(
                {
                    "x": float(wx - (0.0 if lado == -1 else tam)),
                    "y": float(py),
                    "vx": vx,
                    "vy": vy,
                    "tam": tam,
                    "color": random.choice(colores),
                    "ttl": ttl,
                }
            )
        if len(self.particulas_pared) > 48:
            self.particulas_pared = self.particulas_pared[-48:]

    def _actualizar_particulas_pared(self):
        vivas = []
        for p in self.particulas_pared:
            p["ttl"] -= 1
            if p["ttl"] <= 0:
                continue
            p["x"] += p["vx"]
            p["y"] += p["vy"]
            p["vx"] *= 0.92
            vivas.append(p)
        self.particulas_pared = vivas

    def _actualizar_estado_agachado(self, quiere_agacharse, obstaculos):
        diferencia_altura = float(self.ALTO_DE_PIE - self.ALTO_AGACHADO)

        if quiere_agacharse and not self.agachado:
            self.agachado = True
            self.alto = self.ALTO_AGACHADO
            self.y += diferencia_altura
        elif not quiere_agacharse and self.agachado:
            y_de_pie = self.y - diferencia_altura
            if y_de_pie >= 0.0 and not colisiona_con_obstaculos(
                self.x, y_de_pie, float(self.ancho), float(self.ALTO_DE_PIE), obstaculos
            ):
                self.agachado = False
                self.alto = self.ALTO_DE_PIE
                self.y = y_de_pie

    def _limpiar_plataformas_ignoradas(self, plataformas_atravesables):
        if (not self._plataformas_ignoradas and not self._plataformas_ignoradas_y) or not plataformas_atravesables:
            self._plataformas_ignoradas = []
            self._plataformas_ignoradas_y = set()
            return
        activas = []
        ys_activos = set()
        for idx, (ox, oy, ow, _) in enumerate(plataformas_atravesables):
            es_ignorada = (idx in self._plataformas_ignoradas) or any(
                abs(oy - iy) <= 1.0 for iy in self._plataformas_ignoradas_y
            )
            if not es_ignorada:
                continue
            cruza_x = self.x + EPSILON < ox + ow and ox + EPSILON < self.x + self.ancho
            sigue_encima_o_cruzando = (self.y + self.alto) <= (oy + 3.0)
            if cruza_x and sigue_encima_o_cruzando:
                activas.append(idx)
                ys_activos.add(oy)
        self._plataformas_ignoradas = activas
        self._plataformas_ignoradas_y = ys_activos

    def _plataformas_bajo_pies(self, plataformas_atravesables):
        if not plataformas_atravesables or not self.en_suelo:
            return []
        resultado = []
        for idx, plat in enumerate(plataformas_atravesables):
            if idx in self._plataformas_ignoradas:
                continue
            ox, oy, ow, _ = plat
            if (
                self.x + EPSILON < ox + ow
                and ox + EPSILON < self.x + self.ancho
                and abs((self.y + self.alto) - oy) <= 1.5
            ):
                resultado.append(idx)
        return resultado

    def _aplicar_arrastre_plataforma(self, limites, obstaculos, plataformas_atravesables, deltas_plataformas):
        if (
            not self.en_suelo
            or (self._plataforma_soporte_idx is None and self._plataforma_soporte_y is None)
            or not deltas_plataformas
            or not plataformas_atravesables
        ):
            return
        idx = self._plataforma_soporte_idx
        if (
            idx is None
            or idx < 0
            or idx >= len(deltas_plataformas)
            or idx >= len(plataformas_atravesables)
            or (
                self._plataforma_soporte_y is not None
                and abs(plataformas_atravesables[idx][1] - self._plataforma_soporte_y) > 1.5
            )
        ):
            idx = None
            if self._plataforma_soporte_y is not None:
                for cand_idx, (_, oy, _, _) in enumerate(plataformas_atravesables):
                    if cand_idx < len(deltas_plataformas) and abs(oy - self._plataforma_soporte_y) <= 1.5:
                        idx = cand_idx
                        break
        if idx is None or idx in self._plataformas_ignoradas:
            return
        dx_p, dy_p = deltas_plataformas[idx]
        if dx_p != 0.0:
            self.x = resolver_eje_x(
                self.x, self.y, float(self.ancho), float(self.alto), dx_p, limites=limites, obstaculos=obstaculos
            )
        if dy_p != 0.0:
            self.y, _, _ = resolver_eje_y(
                self.x, self.y, float(self.ancho), float(self.alto), dy_p, limites=limites, obstaculos=obstaculos
            )

    def _resolver_eje_y_y_actualizar_soporte(
        self, limites, obstaculos, plataformas_atravesables, deltas_plataformas
    ):
        self._limpiar_plataformas_ignoradas(plataformas_atravesables)
        self.y, bloqueo_vy, self.en_suelo = resolver_eje_y(
            self.x,
            self.y,
            float(self.ancho),
            float(self.alto),
            self.vy,
            limites=limites,
            obstaculos=obstaculos,
            plataformas_atravesables=plataformas_atravesables,
            plataformas_ignoradas=self._plataformas_ignoradas,
            deltas_plataformas=deltas_plataformas,
        )
        if bloqueo_vy:
            self.vy = 0.0
        if self.en_suelo:
            self.atacando_abajo = False
            self.en_pared = 0
            self._coyote_pared_ticks = 0
            self._ticks_soltar_pared = 0
            self._wall_jump_ticks = 0
            self._vx_impulso_pared = 0.0
        bajo_pies = self._plataformas_bajo_pies(plataformas_atravesables)
        self._plataforma_soporte_idx = bajo_pies[0] if bajo_pies else None
        self._plataforma_soporte_y = (
            plataformas_atravesables[bajo_pies[0]][1]
            if (bajo_pies and plataformas_atravesables)
            else None
        )

    def _soltar_boomerang(self, limites):
        w_arena = limites[0] if limites is not None else 1240
        ox = (self.x + self.ancho + 6.0) if self.mirando_derecha else (self.x - 6.0)
        oy = self.y + self.alto * 0.45
        self.boomerang = Boomerang(
            x=ox,
            y=oy,
            direccion=1.0 if self.mirando_derecha else -1.0,
            w_arena=w_arena,
        )

    def actualizar_boomerang(self, objetivo_rect=None):
        """Avanza el boomerang en vuelo si existe y retorna el daño hecho al objetivo."""
        if self.boomerang is None:
            return 0
        dano = self.boomerang.actualizar(self, objetivo_rect=objetivo_rect)
        if not self.boomerang.activo:
            self.boomerang = None
        return dano

    def _ejecutar_wall_jump(self, lado_pared):
        self.en_pared = 0
        self._coyote_pared_ticks = 0
        self._ticks_soltar_pared = 0
        self._buffer_salto_ticks = 0
        self._plataforma_soporte_idx = None
        self._plataforma_soporte_y = None
        self.en_suelo = False

        dir_afuera = 1.0 if lado_pared == -1 else -1.0
        self.mirando_derecha = dir_afuera > 0.0
        self.vy = self.IMPULSO_WALL_JUMP_Y
        self._vx_impulso_pared = dir_afuera * self.IMPULSO_WALL_JUMP_X
        self._wall_jump_ticks = self.DURACION_IMPULSO_PARED
        self._ultimo_lado_wall_jump = lado_pared
        self.vx = self._vx_impulso_pared
        self._emitir_particulas_pared(lado_pared, cantidad=7, es_salto=True)

    def actualizar_con_gravedad(
        self,
        teclas_activas,
        limites=None,
        obstaculos=None,
        plataformas_atravesables=None,
        deltas_plataformas=None,
    ):
        """
        Física 2D con gravedad continua, plataformas móviles one-way (S + Espacio para bajar),
        agarre automático a paredes verticales con deslizamiento pasivo, wall-jump encadenable,
        espadazo (Click Izquierdo) y lanzamiento de boomerang (Click Derecho).
        """
        self.modo_top_down = False
        self.ticks_animacion += 1
        self._actualizar_particulas_pared()

        if self.invulnerable_ticks > 0:
            self.invulnerable_ticks -= 1
        if self.atacando_ticks > 0:
            self.atacando_ticks -= 1
        if self.cooldown_ataque_ticks > 0:
            self.cooldown_ataque_ticks -= 1
        if self._coyote_pared_ticks > 0:
            self._coyote_pared_ticks -= 1
        if self._buffer_salto_ticks > 0:
            self._buffer_salto_ticks -= 1

        self._aplicar_arrastre_plataforma(limites, obstaculos, plataformas_atravesables, deltas_plataformas)

        espacio_pulsado = (" " in teclas_activas) or ("space" in teclas_activas)
        w_pulsado = "w" in teclas_activas
        quiere_agacharse = "s" in teclas_activas
        quiere_saltar = w_pulsado or (espacio_pulsado and not quiere_agacharse)
        salto_recien_pulsado = quiere_saltar and not self._salto_previo
        self._salto_previo = quiere_saltar
        if salto_recien_pulsado:
            self._buffer_salto_ticks = self.TICKS_BUFFER_SALTO

        # Escudo [Q]: mientras dura, el caballero queda quieto (solo le afecta la gravedad)
        self._actualizar_escudo(teclas_activas)
        if self.escudo_activo:
            teclas_activas.discard("click_izq")
            teclas_activas.discard("click_der")
            self._buffer_salto_ticks = 0
            self.vx = 0.0
            self.en_pared = 0
            self.vy = self.gravedad if self.en_suelo else min(self.max_vel_caida, self.vy + self.gravedad)
            self._resolver_eje_y_y_actualizar_soporte(
                limites, obstaculos, plataformas_atravesables, deltas_plataformas
            )
            return int(round(self.x)), int(round(self.y))

        # Si está en la animación de lanzamiento del boomerang, queda paralizado hasta soltarlo
        if self.lanzando_boomerang_ticks > 0:
            teclas_activas.discard("click_izq")
            teclas_activas.discard("click_der")
            self.vx = 0.0
            self.en_pared = 0
            self.lanzando_boomerang_ticks -= 1
            if self.lanzando_boomerang_ticks == 0:
                self._soltar_boomerang(limites)

            self.vy = self.gravedad if self.en_suelo else 0.0
            self._resolver_eje_y_y_actualizar_soporte(
                limites, obstaculos, plataformas_atravesables, deltas_plataformas
            )
            return int(round(self.x)), int(round(self.y))

        # Iniciar turno/animación de lanzamiento con Click Derecho (solo si no hay boomerang en vuelo)
        if "click_der" in teclas_activas:
            teclas_activas.discard("click_der")
            if self.boomerang is None:
                self.lanzando_boomerang_ticks = self.DURACION_LANZAMIENTO_BOOMERANG
                self.atacando_ticks = 0
                self.atacando_abajo = False
                self.vx = 0.0
                self.en_pared = 0
                self.vy = self.gravedad if self.en_suelo else 0.0
                self._resolver_eje_y_y_actualizar_soporte(
                    limites, obstaculos, plataformas_atravesables, deltas_plataformas
                )
                return int(round(self.x)), int(round(self.y))

        if "click_izq" in teclas_activas and self.cooldown_ataque_ticks <= 0:
            teclas_activas.discard("click_izq")
            if not self.en_suelo and quiere_agacharse and self.en_pared == 0:
                if self.agachado:
                    self._actualizar_estado_agachado(False, obstaculos)
                self.atacando_abajo = True
                self.atacando_ticks = 0
                self.cooldown_ataque_ticks = 10
                self.ataque_id += 1
                self.vy = max(self.vy, self.VEL_ATAQUE_ABAJO)
            else:
                self.atacando_abajo = False
                self.atacando_ticks = self.DURACION_ATAQUE_FRAMES
                self.cooldown_ataque_ticks = self.COOLDOWN_ATAQUE_FRAMES
                self.ataque_id += 1

        # Mientras se desliza en pared o cae en estocada hacia abajo no encoge a pose agachado
        quiere_agacharse_real = quiere_agacharse and (self.en_pared == 0) and (not self.atacando_abajo)
        self._actualizar_estado_agachado(quiere_agacharse_real, obstaculos)

        # Verificar contacto actual con pared si ya venía adherido en el aire
        if not self.en_suelo and self.en_pared != 0:
            pared_actual = self._detectar_pared_contacto(obstaculos)
            if pared_actual != self.en_pared:
                self._coyote_pared_lado = self.en_pared
                self._coyote_pared_ticks = self.TICKS_COYOTE_PARED
                self.en_pared = 0
                self._ticks_soltar_pared = 0

        # Input horizontal del jugador
        vel_actual = self.velocidad * (0.48 if (self.agachado and self.en_suelo) else 1.0)
        input_dir = 0
        if "d" in teclas_activas:
            input_dir += 1
        if "a" in teclas_activas:
            input_dir -= 1

        # Agacharse cancela el impulso lateral. D/A + S queda quieto en el eje X
        # y pulsar S solo no debe mantener ni acumular deslizamiento.
        if quiere_agacharse:
            input_dir = 0

        # Manejo de adherencia pasiva / despegue intencional cuando está pegado a una pared
        if not self.en_suelo and self.en_pared != 0:
            self.mirando_derecha = self.en_pared == -1
            if quiere_agacharse:
                # Pulsar S suelta inmediatamente la pared para caer rápido
                self._coyote_pared_lado = self.en_pared
                self._coyote_pared_ticks = self.TICKS_COYOTE_PARED
                self.en_pared = 0
                self._ticks_soltar_pared = 0
            elif input_dir == -self.en_pared:
                # Breve ventana al pulsar hacia afuera para que D + Salto no pierda el wall-jump
                self._ticks_soltar_pared += 1
                if self._ticks_soltar_pared >= self.TICKS_DESPEGUE_PARED:
                    self._coyote_pared_lado = self.en_pared
                    self._coyote_pared_ticks = self.TICKS_COYOTE_PARED
                    self.en_pared = 0
                    self._ticks_soltar_pared = 0
            else:
                self._ticks_soltar_pared = 0

        bajo_pies = self._plataformas_bajo_pies(plataformas_atravesables)

        # Saltos: S + Espacio baja plataforma, Salto normal en suelo, o Wall-Jump en pared
        salto_ejecutado = False
        if quiere_agacharse and espacio_pulsado and bajo_pies:
            for idx_plat in bajo_pies:
                if idx_plat not in self._plataformas_ignoradas:
                    self._plataformas_ignoradas.append(idx_plat)
                if plataformas_atravesables and 0 <= idx_plat < len(plataformas_atravesables):
                    self._plataformas_ignoradas_y.add(plataformas_atravesables[idx_plat][1])
            self._plataforma_soporte_idx = None
            self._plataforma_soporte_y = None
            self.en_suelo = False
            self.vy = max(self.vy, 1.5)
            self._buffer_salto_ticks = 0
        elif quiere_saltar and self.en_suelo:
            if self.agachado:
                self._actualizar_estado_agachado(False, obstaculos)
            if not self.agachado:
                self._plataforma_soporte_idx = None
                self._plataforma_soporte_y = None
                self.vy = self.impulso_salto
                self.en_suelo = False
                self._buffer_salto_ticks = 0
                salto_ejecutado = True
        elif not self.en_suelo and self._buffer_salto_ticks > 0:
            lado_wj = self.en_pared if self.en_pared != 0 else (
                self._coyote_pared_lado if self._coyote_pared_ticks > 0 else 0
            )
            if lado_wj != 0:
                self._ejecutar_wall_jump(lado_wj)
                salto_ejecutado = True

        # Velocidad horizontal combinando control del jugador e impulso de wall-jump
        if quiere_agacharse:
            self.vx = 0.0
        elif self._wall_jump_ticks > 0:
            if not salto_ejecutado:
                self._wall_jump_ticks -= 1
            progreso_wj = self._wall_jump_ticks / float(self.DURACION_IMPULSO_PARED)
            if self._wall_jump_ticks >= self.DURACION_IMPULSO_PARED - 5:
                self.vx = self._vx_impulso_pared
            else:
                vx_ctrl = float(input_dir) * vel_actual
                self.vx = self._vx_impulso_pared * progreso_wj + vx_ctrl * (1.0 - progreso_wj * 0.45)
                if input_dir != 0:
                    self.mirando_derecha = input_dir > 0
        elif self.en_pared != 0 and not self.en_suelo:
            # Pegado a la pared (incluso sin tocar teclas, permanece adherido)
            self.vx = 0.0
            self.mirando_derecha = self.en_pared == -1
        else:
            self.vx = float(input_dir) * vel_actual
            if input_dir > 0:
                self.mirando_derecha = True
            elif input_dir < 0:
                self.mirando_derecha = False

        # Resolver desplazamiento horizontal y detectar nuevo enganche automático a pared en el aire
        self.x = resolver_eje_x(
            self.x, self.y, float(self.ancho), float(self.alto), self.vx, limites=limites, obstaculos=obstaculos
        )

        if not self.en_suelo and self.en_pared == 0 and not quiere_agacharse and not self.atacando_abajo:
            pared_tocada = self._detectar_pared_contacto(obstaculos)
            bloqueado_misma_pared = (
                self._wall_jump_ticks > (self.DURACION_IMPULSO_PARED - 5)
                and pared_tocada == self._ultimo_lado_wall_jump
            )
            empujando_afuera = (pared_tocada != 0) and (input_dir == -pared_tocada) and (self._wall_jump_ticks == 0)
            if pared_tocada != 0 and not bloqueado_misma_pared and not empujando_afuera:
                if self.agachado:
                    self._actualizar_estado_agachado(False, obstaculos)
                self.en_pared = pared_tocada
                self._ticks_soltar_pared = 0
                self._wall_jump_ticks = 0
                self.vx = 0.0
                self.mirando_derecha = pared_tocada == -1
                if self.vy > self.VEL_DESLIZAMIENTO_PARED:
                    self.vy = self.VEL_DESLIZAMIENTO_PARED
                # Si pulsó salto justo antes de tocar el muro (jump buffer), encadena el wall-jump al instante
                if self._buffer_salto_ticks > 0 and not salto_ejecutado:
                    self._ejecutar_wall_jump(pared_tocada)
                    self.x = resolver_eje_x(
                        self.x,
                        self.y,
                        float(self.ancho),
                        float(self.alto),
                        self.vx,
                        limites=limites,
                        obstaculos=obstaculos,
                    )

        # Gravedad, picado con espada hacia abajo o deslizamiento suave en pared
        if self.atacando_abajo and not self.en_suelo:
            self.vy = max(self.vy + self.gravedad, self.VEL_ATAQUE_ABAJO)
        elif self.en_pared != 0 and not self.en_suelo:
            if self.vy < 0.0:
                self.vy += self.gravedad
            else:
                self.vy = min(self.vy + self.ACEL_DESLIZAMIENTO_PARED, self.VEL_DESLIZAMIENTO_PARED)
                if self.vy > 0.45 and (self.ticks_animacion % 4 == 0):
                    self._emitir_particulas_pared(self.en_pared, cantidad=1, es_salto=False)
        else:
            mult_gravedad = 1.85 if (quiere_agacharse and not self.en_suelo and self.vy > -2.0) else 1.0
            max_caida = self.max_vel_caida * (1.25 if mult_gravedad > 1.0 else 1.0)
            self.vy = min(self.vy + self.gravedad * mult_gravedad, max_caida)

        self._resolver_eje_y_y_actualizar_soporte(
            limites, obstaculos, plataformas_atravesables, deltas_plataformas
        )
        return int(round(self.x)), int(round(self.y))

    def movimiento_personaje(self, key, limites=None, obstaculos=None):
        return self.actualizar_top_down({key}, limites=limites, obstaculos=obstaculos)

    def _seleccionar_pose_actual(self):
        if self.modo_top_down:
            return "top_down_1" if ((self.ticks_animacion // 18) % 2 == 0) else "top_down_2"
        if self.lanzando_boomerang_ticks > 0:
            return "throw_crouch" if self.agachado else "throw"
        if self.atacando_abajo and not self.en_suelo:
            return "dive_attack"
        if self.atacando_ticks > 0:
            if self.agachado:
                return "attack_crouch"
            return "attack_1" if (self.atacando_ticks > (self.DURACION_ATAQUE_FRAMES // 2)) else "attack_2"
        if self.deslizando_en_pared:
            return "wall_slide_1" if ((self.ticks_animacion // 8) % 2 == 0) else "wall_slide_2"
        if self.agachado:
            return "crouch_1" if ((self.ticks_animacion // 16) % 2 == 0) else "crouch_2"
        if not self.en_suelo:
            return "jump_up" if self.vy < 1.2 else "fall"
        if abs(self.vx) > 0.1:
            frame_run = (self.ticks_animacion // 5) % 4
            return ("run_1", "run_2", "run_3", "run_4")[frame_run]
        frame_idle = (self.ticks_animacion // 12) % 4
        return ("idle_1", "idle_2", "idle_3", "idle_4")[frame_idle]

    def dibujar(self, img, base_path=None):
        """Dibuja partículas de pared, boomerang, el Caballero estilizado y el arco de espadazo."""
        for p in self.particulas_pared:
            px = int(round(p["x"]))
            py = int(round(p["y"]))
            tam = p["tam"]
            cv2.rectangle(img, (px, py), (px + tam, py + tam), p["color"], -1)

        if self.boomerang is not None:
            self.boomerang.dibujar(img)

        if self.invulnerable_ticks > 0 and (self.invulnerable_ticks // 3) % 2 == 1:
            self._dibujar_escudo(img)
            return

        self._dibujar_cuerpo_y_espada(img)
        self._dibujar_escudo(img)

    def _dibujar_escudo(self, img):
        """Círculo de invulnerabilidad translúcido pegado al caballero + explosiones de cohetes."""
        if self.escudo_activo:
            # Parpadea durante los últimos 0.5 s para avisar que se acaba
            if not (self.escudo_ticks <= 30 and (self.escudo_ticks // 4) % 2 == 1):
                cx, cy = (int(round(v)) for v in self.obtener_centro_escudo())
                r = self.RADIO_ESCUDO
                h_img, w_img = img.shape[:2]
                x1, y1 = max(0, cx - r), max(0, cy - r)
                x2, y2 = min(w_img, cx + r + 1), min(h_img, cy + r + 1)
                if x2 > x1 and y2 > y1:
                    roi = img[y1:y2, x1:x2]
                    yy, xx = np.ogrid[y1:y2, x1:x2]
                    mascara = (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r
                    capa = np.empty_like(roi)
                    capa[:] = (250, 215, 120)
                    mezcla = cv2.addWeighted(roi, 0.68, capa, 0.32, 0.0)
                    roi[mascara] = mezcla[mascara]

                pulso = 1 if (self.ticks_animacion // 6) % 2 == 0 else 0
                cv2.circle(img, (cx, cy), r, (255, 235, 150), 2 + pulso)
                cv2.circle(img, (cx, cy), r - 4, (255, 250, 220), 1)
                # Destellos Pixel-Art girando sobre el borde
                for k in range(4):
                    ang = self.ticks_animacion * 0.09 + k * (math.pi / 2.0)
                    sx = int(round(cx + math.cos(ang) * r))
                    sy = int(round(cy + math.sin(ang) * r))
                    cv2.rectangle(img, (sx - 2, sy - 2), (sx + 2, sy + 2), (255, 255, 255), -1)

        for ex in self.explosiones_escudo:
            cx_e = int(round(ex["x"]))
            cy_e = int(round(ex["y"]))
            prog = ex["ticks"] / float(max(1, ex["max_ticks"]))
            if prog < 0.34:
                cv2.rectangle(img, (cx_e - 7, cy_e - 7), (cx_e + 7, cy_e + 7), (45, 130, 255), -1)
                cv2.rectangle(img, (cx_e - 3, cy_e - 3), (cx_e + 3, cy_e + 3), (210, 250, 255), -1)
            elif prog < 0.70:
                c_ext = (30, 30, 225) if ex["roja"] else (35, 110, 245)
                c_int = (65, 145, 255) if ex["roja"] else (95, 215, 255)
                cv2.rectangle(img, (cx_e - 9, cy_e - 6), (cx_e + 9, cy_e + 6), c_ext, -1)
                cv2.rectangle(img, (cx_e - 6, cy_e - 9), (cx_e + 6, cy_e + 9), c_ext, -1)
                cv2.rectangle(img, (cx_e - 4, cy_e - 4), (cx_e + 4, cy_e + 4), c_int, -1)
            else:
                c_humo = (45, 35, 120) if ex["roja"] else (120, 126, 132)
                for dx_h, dy_h in ((-8, -5), (4, -7), (-6, 5), (5, 4)):
                    cv2.rectangle(img, (cx_e + dx_h, cy_e + dy_h), (cx_e + dx_h + 4, cy_e + dy_h + 4), c_humo, -1)

    def _dibujar_cuerpo_y_espada(self, img):
        pose = self._seleccionar_pose_actual()
        sprite, mask = SpriteCaballero.obtener_pose(pose, mirando_derecha=self.mirando_derecha)
        off_x, off_y = SpriteCaballero.obtener_offset_dibujo(pose)

        h_sp, w_sp = sprite.shape[:2]
        h_img, w_img = img.shape[:2]
        draw_x = int(round(self.x)) + off_x
        draw_y = int(round(self.y)) + off_y

        x1 = max(0, draw_x)
        y1 = max(0, draw_y)
        x2 = min(w_img, draw_x + w_sp)
        y2 = min(h_img, draw_y + h_sp)

        if x2 > x1 and y2 > y1:
            sx1 = x1 - draw_x
            sy1 = y1 - draw_y
            sx2 = sx1 + (x2 - x1)
            sy2 = sy1 + (y2 - y1)
            region = img[y1:y2, x1:x2]
            sub_sprite = sprite[sy1:sy2, sx1:sx2]
            sub_mask = mask[sy1:sy2, sx1:sx2]
            region[sub_mask] = sub_sprite[sub_mask]

        hitbox_espada = self.obtener_hitbox_espada()
        if hitbox_espada is not None:
            sx, sy, sw, sh = (int(round(v)) for v in hitbox_espada)
            if self.atacando_abajo and not self.en_suelo:
                cx = sx + sw // 2
                cy = sy + 4
                cv2.ellipse(img, (cx, cy), (sw // 2, sh - 4), 0, 20, 160, (65, 195, 250), 4)
                cv2.ellipse(img, (cx, cy + 3), (max(4, sw // 2 - 4), max(4, sh - 8)), 0, 28, 152, (235, 250, 255), 2)
                cv2.line(img, (cx, sy), (cx, sy + sh), (255, 255, 210), 3)
            else:
                cy = sy + sh // 2
                if self.mirando_derecha:
                    cx = sx + 6
                    cv2.ellipse(img, (cx, cy), (sw - 4, sh // 2), 0, -68, 68, (65, 195, 250), 5)
                    cv2.ellipse(img, (cx + 3, cy), (sw - 8, sh // 2 - 3), 0, -60, 60, (235, 250, 255), 3)
                else:
                    cx = sx + sw - 6
                    cv2.ellipse(img, (cx, cy), (sw - 4, sh // 2), 0, 112, 248, (65, 195, 250), 5)
                    cv2.ellipse(img, (cx - 3, cy), (sw - 8, sh // 2 - 3), 0, 120, 240, (235, 250, 255), 3)
