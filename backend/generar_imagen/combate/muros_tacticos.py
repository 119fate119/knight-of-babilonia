"""Mecánica táctica [E]: pausa del tiempo, hasta 4 muros/plataformas sólidos móviles creados por el jugador."""

import math
import random
import cv2
import numpy as np
from backend.generar_imagen.Imagen import Imagen
from backend.generar_imagen.fisica.colisiones import (
    EPSILON,
    aabb_colisiona,
    colisiona_con_obstaculos,
    resolver_eje_x,
    resolver_eje_y,
)


class MuroTactico:
    """
    Muro/plataforma sólido por los 4 lados creado por el jugador durante la pausa táctica [E]:
    - Orientación 'horizontal' (144 x 18 px = 72 x 9 bloques 2x2) o 'lateral' (18 x 120 px = 9 x 60 bloques 2x2).
    - Se desplaza continuamente en la dirección elegida al arrastrar el ratón, rebotando en bordes.
    - Destrucción localizada Pixel-Art:
      * Cohetes: detonan con una pequeña explosión y le rompen un pedacito (muesca).
      * Láseres: perforan un agujero real de lado a lado (dividiendo sus segmentos sólidos AABB).
    """

    ESCALA = 2
    DIM_HORIZONTAL = (144, 18)
    DIM_LATERAL = (18, 120)
    MIN_BLOQUES_ESPESOR = 2
    MIN_BLOQUES_TRAMO = 3
    VEL_DEFAULT = 2.5
    VEL_MIN = 1.6
    VEL_MAX = 3.5

    _TEX_CACHE = {}

    @classmethod
    def dimensiones_por_orientacion(cls, orientacion):
        return cls.DIM_LATERAL if orientacion == "lateral" else cls.DIM_HORIZONTAL

    @classmethod
    def _obtener_textura(cls, orientacion):
        if orientacion in cls._TEX_CACHE:
            return cls._TEX_CACHE[orientacion]

        w_px, h_px = cls.dimensiones_por_orientacion(orientacion)
        cols = w_px // cls.ESCALA
        filas = h_px // cls.ESCALA
        grid = np.zeros((filas, cols, 3), dtype=np.uint8)

        # Paleta Pixel-Art de piedra/acero rúnico invocada por el Caballero (BGR)
        c_borde = (36, 28, 22)
        c_osc = (92, 68, 42)
        c_med = (148, 114, 68)
        c_luz = (205, 172, 110)
        c_runa = (250, 232, 120)
        c_nucleo = (255, 250, 195)

        for r in range(filas):
            for c in range(cols):
                if r in (0, filas - 1) or c in (0, cols - 1):
                    grid[r, c] = c_borde
                elif r in (1, filas - 2) or c in (1, cols - 2):
                    es_bisel_luz = (r == 1 and c < cols - 2) or (c == 1 and r < filas - 2)
                    grid[r, c] = c_luz if es_bisel_luz else c_osc
                else:
                    if orientacion == "horizontal":
                        es_centro = r == filas // 2
                        es_runa = es_centro and (c % 6 in (2, 3))
                        es_junta = c % 10 == 0
                    else:
                        es_centro = c == cols // 2
                        es_runa = es_centro and (r % 6 in (2, 3))
                        es_junta = r % 10 == 0

                    if es_runa:
                        grid[r, c] = c_nucleo if ((r + c) % 2 == 0) else c_runa
                    elif es_junta:
                        grid[r, c] = c_osc
                    elif es_centro:
                        grid[r, c] = c_luz
                    else:
                        grid[r, c] = c_med

        tex = np.repeat(np.repeat(grid, cls.ESCALA, axis=0), cls.ESCALA, axis=1)
        cls._TEX_CACHE[orientacion] = tex
        return tex

    def __init__(self, x, y, vx, vy, orientacion="horizontal"):
        self.orientacion = "lateral" if orientacion == "lateral" else "horizontal"
        w_px, h_px = self.dimensiones_por_orientacion(self.orientacion)
        self.ancho = float(w_px)
        self.alto = float(h_px)
        self.x = float(x)
        self.y = float(y)
        self.vx = float(vx)
        self.vy = float(vy)

        self.cols = w_px // self.ESCALA
        self.filas = h_px // self.ESCALA
        self.celdas_activas = np.ones((self.filas, self.cols), dtype=bool)
        self.brasa_ticks = np.zeros((self.filas, self.cols), dtype=np.int32)
        self._acum_erosion = np.zeros(max(self.cols, self.filas), dtype=np.int32)
        self.activo = True
        self.ultimo_dx = 0.0
        self.ultimo_dy = 0.0

    def obtener_aabb(self):
        return (self.x, self.y, self.ancho, self.alto)

    def obtener_segmentos_solidos(self):
        """
        Retorna los sub-rectángulos AABB sólidos (4 lados) vigentes del muro.
        Si un láser perfora un agujero en el medio, el muro se divide físicamente en 2 segmentos
        dejando el hueco abierto para que pasen tanto el jugador como los ataques.
        """
        if not self.activo:
            return []
        if self.celdas_activas.all():
            return [(self.x, self.y, self.ancho, self.alto)]

        esc = float(self.ESCALA)
        segs = []
        if self.orientacion == "horizontal":
            col_solida = self.celdas_activas.sum(axis=0) >= self.MIN_BLOQUES_ESPESOR
            c = 0
            while c < self.cols:
                if not col_solida[c]:
                    c += 1
                    continue
                c_ini = c
                while c < self.cols and col_solida[c]:
                    c += 1
                if (c - c_ini) >= self.MIN_BLOQUES_TRAMO:
                    segs.append((self.x + c_ini * esc, self.y, (c - c_ini) * esc, self.alto))
        else:
            fila_solida = self.celdas_activas.sum(axis=1) >= self.MIN_BLOQUES_ESPESOR
            r = 0
            while r < self.filas:
                if not fila_solida[r]:
                    r += 1
                    continue
                r_ini = r
                while r < self.filas and fila_solida[r]:
                    r += 1
                if (r - r_ini) >= self.MIN_BLOQUES_TRAMO:
                    segs.append((self.x, self.y + r_ini * esc, self.ancho, (r - r_ini) * esc))
        return segs


class GestorMurosTacticos:
    """
    Controlador de la habilidad [E] (únicas plataformas/muros de la arena, creadas por el jugador):
    - Mantener apretada 'E' congela el tiempo en la arena (si cooldown == 0), hasta un plazo máximo
      de 10 segundos (600 ticks). Al soltar 'E' o agotarse los 10s, el tiempo se reanuda e inicia
      el cooldown de 3 segundos (180 ticks).
    - Mientras mantienes 'E':
      * Click Derecho o 'R': rota la orientación entre Horizontal y Lateral (vertical).
      * Click Izquierdo (mantener y arrastrar -> soltar): coloca el muro en el punto inicial
        y le asigna velocidad/dirección hacia donde arrastraste el ratón.
      * Máximo 4 muros activos; colocar un 5º reemplaza automáticamente al más antiguo (FIFO).
    """

    MAX_MUROS = 4
    COOLDOWN_E_TICKS = 180      # 3.0 segundos a 60 FPS
    MAX_PAUSA_TICKS = 600       # Plazo máximo de 10.0 segundos manteniendo E a 60 FPS
    FPS = 60.0
    MARGEN_ARENA = 30.0
    ALTO_PISO = 40.0

    def __init__(self, w_arena, h_arena, rng=None):
        self.w_arena = int(w_arena)
        self.h_arena = int(h_arena)
        self.rng = rng or random

        self.pausa_activa = False
        self.ticks_pausa_restantes = 0
        self.cooldown_ticks = 0
        self._recien_reanudado = False
        self._esperando_soltar_e = False
        self.orientacion_actual = "horizontal"

        self.cursor_x = float(w_arena // 2)
        self.cursor_y = float(h_arena // 2)
        self.arrastrando = False
        self.origen_x = 0.0
        self.origen_y = 0.0

        self.muros = []
        self.particulas = []
        self.explosiones = []
        self.ticks_ui = 0

    def limpiar_todo(self):
        self.pausa_activa = False
        self.ticks_pausa_restantes = 0
        self.cooldown_ticks = 0
        self._recien_reanudado = False
        self._esperando_soltar_e = False
        self.arrastrando = False
        self.muros.clear()
        self.particulas.clear()
        self.explosiones.clear()

    def actualizar_cursor(self, x, y):
        if x is not None:
            self.cursor_x = max(0.0, min(float(self.w_arena), float(x)))
        if y is not None:
            self.cursor_y = max(0.0, min(float(self.h_arena), float(y)))

    def rotar_orientacion(self):
        self.orientacion_actual = (
            "lateral" if self.orientacion_actual == "horizontal" else "horizontal"
        )
        return self.orientacion_actual

    def _finalizar_pausa(self, bloquear_hasta_soltar=False):
        self.pausa_activa = False
        self.ticks_pausa_restantes = 0
        self.arrastrando = False
        self.cooldown_ticks = self.COOLDOWN_E_TICKS
        self._recien_reanudado = True
        if bloquear_hasta_soltar:
            self._esperando_soltar_e = True

    def intentar_alternar_pausa(self):
        """Inicia o finaliza manualmente la pausa táctica respetando cooldown y plazo de 10s."""
        if self.pausa_activa:
            self._finalizar_pausa(bloquear_hasta_soltar=False)
            return True

        if self.cooldown_ticks <= 0:
            self.pausa_activa = True
            self.ticks_pausa_restantes = self.MAX_PAUSA_TICKS
            self.arrastrando = False
            return True
        return False

    def procesar_teclas_sistema(self, teclas_activas):
        """
        Mantiene el tiempo congelado mientras 'e' siga presionada (hasta MAX_PAUSA_TICKS = 10s).
        Al soltar 'e' o agotarse los 10s, reanuda el tiempo e inicia el cooldown de 3s.
        """
        e_mantenida = "e" in teclas_activas
        if not e_mantenida:
            self._esperando_soltar_e = False

        if self.pausa_activa:
            if not e_mantenida:
                self._finalizar_pausa(bloquear_hasta_soltar=False)
                return

            if "r" in teclas_activas:
                teclas_activas.discard("r")
                self.rotar_orientacion()

            self.ticks_pausa_restantes -= 1
            if self.ticks_pausa_restantes <= 0:
                self._finalizar_pausa(bloquear_hasta_soltar=True)
        else:
            if e_mantenida and not self._esperando_soltar_e and self.cooldown_ticks <= 0:
                self.pausa_activa = True
                self.ticks_pausa_restantes = self.MAX_PAUSA_TICKS - 1
                self.arrastrando = False

    def _calcular_caja_centrada(self, cx, cy, orientacion=None):
        ori = orientacion or self.orientacion_actual
        w_m, h_m = MuroTactico.dimensiones_por_orientacion(ori)
        x_min = self.MARGEN_ARENA + 1.0
        y_min = self.MARGEN_ARENA + 1.0
        x_max = float(self.w_arena) - self.MARGEN_ARENA - w_m - 1.0
        y_max = float(self.h_arena) - self.ALTO_PISO - h_m - 1.0

        mx = max(x_min, min(x_max, float(cx) - w_m * 0.5))
        my = max(y_min, min(y_max, float(cy) - h_m * 0.5))
        return mx, my, float(w_m), float(h_m)

    def posicion_es_valida(self, mx, my, mw, mh, jugador, jefe=None):
        """Impide colocar un muro sólido encima del Caballero o del Jefe."""
        if jugador is not None:
            jx, jy, jw, jh = jugador.obtener_hitbox()
            if aabb_colisiona(mx - 3.0, my - 3.0, mw + 6.0, mh + 6.0, jx, jy, jw, jh):
                return False
        if jefe is not None:
            bx, by, bw, bh = jefe.obtener_hitbox()
            if aabb_colisiona(mx - 4.0, my - 4.0, mw + 8.0, mh + 8.0, bx, by, bw, bh):
                return False
        return True

    def iniciar_colocacion(self, x, y, jugador, jefe=None):
        """Fija el punto de origen del muro al presionar Click Izquierdo en pausa."""
        if not self.pausa_activa:
            return False
        self.actualizar_cursor(x, y)
        mx, my, mw, mh = self._calcular_caja_centrada(self.cursor_x, self.cursor_y)
        if not self.posicion_es_valida(mx, my, mw, mh, jugador, jefe):
            self.arrastrando = False
            return False
        self.arrastrando = True
        self.origen_x = mx + mw * 0.5
        self.origen_y = my + mh * 0.5
        return True

    def confirmar_colocacion(self, x, y, jugador, jefe=None):
        """
        Al soltar Click Izquierdo, crea el muro en `origen` con velocidad orientada hacia `(x, y)`.
        Si ya había 4 muros activos, reemplaza automáticamente al más antiguo (FIFO).
        """
        if not self.pausa_activa:
            return None
        self.actualizar_cursor(x, y)

        cx_origen = self.origen_x if self.arrastrando else self.cursor_x
        cy_origen = self.origen_y if self.arrastrando else self.cursor_y
        self.arrastrando = False

        mx, my, mw, mh = self._calcular_caja_centrada(cx_origen, cy_origen)
        if not self.posicion_es_valida(mx, my, mw, mh, jugador, jefe):
            return None

        dx = self.cursor_x - cx_origen
        dy = self.cursor_y - cy_origen
        dist = math.hypot(dx, dy)

        if dist >= 8.0:
            ux = dx / dist
            uy = dy / dist
            factor = min(1.0, (dist - 8.0) / 130.0)
            rapidez = MuroTactico.VEL_MIN + factor * (MuroTactico.VEL_MAX - MuroTactico.VEL_MIN)
            vx = ux * rapidez
            vy = uy * rapidez
        else:
            if self.orientacion_actual == "horizontal":
                signo = 1.0 if (jugador is None or jugador.mirando_derecha) else -1.0
                vx, vy = signo * MuroTactico.VEL_DEFAULT, 0.0
            else:
                vx, vy = 0.0, -MuroTactico.VEL_DEFAULT

        if len(self.muros) >= self.MAX_MUROS:
            viejo = self.muros.pop(0)
            self._emitir_particulas(
                viejo.x + viejo.ancho * 0.5,
                viejo.y + viejo.alto * 0.5,
                cantidad=10,
            )

        nuevo = MuroTactico(
            x=mx,
            y=my,
            vx=vx,
            vy=vy,
            orientacion=self.orientacion_actual,
        )
        self.muros.append(nuevo)
        self._emitir_particulas(mx + mw * 0.5, my + mh * 0.5, cantidad=8)
        return nuevo

    def colocar_muro_directo(self, cx, cy, dx_dir, dy_dir, orientacion, jugador=None, jefe=None):
        """Atajo programático para colocar un muro con vector de dirección explícito."""
        self.orientacion_actual = orientacion
        self.origen_x = float(cx)
        self.origen_y = float(cy)
        self.arrastrando = True
        return self.confirmar_colocacion(cx + dx_dir, cy + dy_dir, jugador, jefe)

    def manejar_evento_raton_en_pausa(self, boton, accion, x, y, jugador, jefe=None):
        """Procesa eventos de ratón mientras `pausa_activa` es True. Retorna True si lo consumió."""
        if not self.pausa_activa:
            return False

        self.actualizar_cursor(x, y)
        if boton == "click_der" and accion in ("down", "press"):
            self.rotar_orientacion()
            return True

        if boton == "click_izq":
            if accion == "down":
                self.iniciar_colocacion(x, y, jugador, jefe)
                return True
            if accion == "up":
                if self.arrastrando:
                    self.confirmar_colocacion(x, y, jugador, jefe)
                return True
            if accion == "press":
                if self.iniciar_colocacion(x, y, jugador, jefe):
                    self.confirmar_colocacion(x, y, jugador, jefe)
                return True
        return True

    def obtener_obstaculos_solidos(self):
        """Retorna todos los segmentos AABB sólidos (4 lados) vigentes de los muros activos."""
        obstaculos = []
        for m in self.muros:
            if m.activo:
                obstaculos.extend(m.obtener_segmentos_solidos())
        return obstaculos

    def _emitir_particulas(self, wx, wy, cantidad=8, modo="runa"):
        if modo == "laser":
            colores = ((75, 190, 255), (140, 235, 255), (50, 100, 230), (148, 114, 68))
        else:
            colores = ((250, 232, 120), (205, 172, 110), (148, 114, 68), (255, 250, 200))
        for _ in range(cantidad):
            ang = self.rng.uniform(0.0, 2.0 * math.pi)
            rap = self.rng.uniform(1.2, 4.5)
            self.particulas.append(
                {
                    "x": float(wx) + self.rng.uniform(-5.0, 5.0),
                    "y": float(wy) + self.rng.uniform(-5.0, 5.0),
                    "vx": math.cos(ang) * rap,
                    "vy": math.sin(ang) * rap - 1.2,
                    "tam": self.rng.choice((2, 4)),
                    "color": self.rng.choice(colores),
                    "ttl": self.rng.randint(14, 28),
                }
            )
        if len(self.particulas) > 140:
            self.particulas = self.particulas[-140:]

    def _emitir_explosion_cohete(self, wx, wy, es_especial=False):
        """Crea una pequeña explosión Pixel-Art (fuego + humo + chispas) al detonar un cohete."""
        self.explosiones.append(
            {
                "x": float(wx),
                "y": float(wy),
                "ticks": 0,
                "max_ticks": 12,
                "roja": bool(es_especial),
            }
        )
        paleta = (
            ((35, 35, 245), (55, 95, 255), (25, 20, 140), (140, 145, 150))
            if es_especial
            else ((40, 145, 255), (80, 215, 255), (50, 65, 225), (155, 160, 165))
        )
        for _ in range(10):
            ang = self.rng.uniform(0.0, 2.0 * math.pi)
            rap = self.rng.uniform(1.3, 4.6)
            self.particulas.append(
                {
                    "x": float(wx) + self.rng.uniform(-3.0, 3.0),
                    "y": float(wy) + self.rng.uniform(-3.0, 3.0),
                    "vx": math.cos(ang) * rap,
                    "vy": math.sin(ang) * rap - 1.0,
                    "tam": self.rng.choice((2, 4)),
                    "color": self.rng.choice(paleta),
                    "ttl": self.rng.randint(11, 22),
                }
            )
        if len(self.particulas) > 140:
            self.particulas = self.particulas[-140:]

    def _actualizar_particulas(self):
        piso_y = float(self.h_arena - self.ALTO_PISO)
        vivas = []
        for p in self.particulas:
            p["ttl"] -= 1
            if p["ttl"] <= 0:
                continue
            p["x"] += p["vx"]
            p["y"] += p["vy"]
            p["vy"] += 0.28
            if p["y"] + p["tam"] >= piso_y:
                p["y"] = piso_y - p["tam"]
                p["vy"] *= -0.35
            vivas.append(p)
        self.particulas = vivas

        exp_vivas = []
        for ex in self.explosiones:
            ex["ticks"] += 1
            if ex["ticks"] < ex["max_ticks"]:
                exp_vivas.append(ex)
        self.explosiones = exp_vivas

    def actualizar_tick(self, jugador, solidos_fijos, boss_rect=None):
        """
        Avanza cooldown de 'E', desplaza los muros móviles con rebote en arena/Jefe y
        arrastra/empuja de forma segura al Caballero según los segmentos sólidos vivos.
        """
        self.ticks_ui += 1
        if self.pausa_activa:
            return

        if self._recien_reanudado:
            self._recien_reanudado = False
        elif self.cooldown_ticks > 0:
            self.cooldown_ticks -= 1

        self._actualizar_particulas()
        if not self.muros:
            return

        x_min = self.MARGEN_ARENA
        y_min = self.MARGEN_ARENA
        x_max_arena = float(self.w_arena) - self.MARGEN_ARENA
        y_max_arena = float(self.h_arena) - self.ALTO_PISO
        limites = (self.w_arena, self.h_arena)

        vivos = []
        for idx_m, m in enumerate(self.muros):
            if not m.activo:
                continue

            segs_prev = m.obtener_segmentos_solidos()
            if not segs_prev:
                m.activo = False
                continue

            brasas = m.brasa_ticks
            mask_b = brasas > 0
            if mask_b.any():
                brasas[mask_b] -= 1

            jx, jy, jw, jh = jugador.obtener_hitbox()
            otros_solidos = list(solidos_fijos)
            for idx_o, om in enumerate(self.muros):
                if idx_o != idx_m and om.activo:
                    otros_solidos.extend(om.obtener_segmentos_solidos())

            apoyado_encima = any(
                jugador.en_suelo
                and (jx + EPSILON < sx + sw)
                and (sx + EPSILON < jx + jw)
                and abs((jy + jh) - sy) <= 1.8
                for sx, sy, sw, _ in segs_prev
            )
            pegado_costado = any(
                not jugador.en_suelo
                and jugador.en_pared != 0
                and (min(jy + jh - 4.0, sy + sh) - max(jy + 4.0, sy) >= 10.0)
                and (
                    (jugador.en_pared == -1 and abs(jx - (sx + sw)) <= 1.6)
                    or (jugador.en_pared == 1 and abs((jx + jw) - sx) <= 1.6)
                )
                for sx, sy, sw, sh in segs_prev
            )

            # 1) Avance horizontal del muro
            x_prev = m.x
            nx = x_prev + m.vx
            if nx <= x_min:
                nx = x_min
                m.vx = abs(m.vx)
            elif nx + m.ancho >= x_max_arena:
                nx = x_max_arena - m.ancho
                m.vx = -abs(m.vx)

            m.x = nx
            segs_x = m.obtener_segmentos_solidos()
            if boss_rect is not None and any(aabb_colisiona(sx, sy, sw, sh, *boss_rect) for sx, sy, sw, sh in segs_x):
                m.x = x_prev
                m.vx = -m.vx
                segs_x = m.obtener_segmentos_solidos()

            dx_m = m.x - x_prev
            if dx_m != 0.0:
                jx, jy, jw, jh = jugador.obtener_hitbox()
                seg_choque_x = next(
                    ((sx, sy, sw, sh) for sx, sy, sw, sh in segs_x if aabb_colisiona(sx, sy, sw, sh, jx, jy, jw, jh)),
                    None,
                )
                if seg_choque_x is not None:
                    sx, _, sw, _ = seg_choque_x
                    empujado_x = (sx + sw) if dx_m > 0.0 else (sx - jw)
                    if colisiona_con_obstaculos(empujado_x, jy, jw, jh, otros_solidos, limites=limites):
                        m.x = x_prev
                        m.vx = -m.vx
                        dx_m = 0.0
                    else:
                        jugador.x = empujado_x
                elif apoyado_encima or pegado_costado:
                    jugador.x = resolver_eje_x(
                        jx, jy, jw, jh, dx_m, limites=limites, obstaculos=otros_solidos
                    )

            # 2) Avance vertical del muro
            y_prev = m.y
            ny = y_prev + m.vy
            if ny <= y_min:
                ny = y_min
                m.vy = abs(m.vy)
            elif ny + m.alto >= y_max_arena:
                ny = y_max_arena - m.alto
                m.vy = -abs(m.vy)

            m.y = ny
            segs_xy = m.obtener_segmentos_solidos()
            if boss_rect is not None and any(aabb_colisiona(sx, sy, sw, sh, *boss_rect) for sx, sy, sw, sh in segs_xy):
                m.y = y_prev
                m.vy = -m.vy
                segs_xy = m.obtener_segmentos_solidos()

            dy_m = m.y - y_prev
            if dy_m != 0.0:
                jx, jy, jw, jh = jugador.obtener_hitbox()
                if apoyado_encima and dy_m < 0.0:
                    cand_y = m.y - jh
                    if colisiona_con_obstaculos(jx, cand_y, jw, jh, otros_solidos, limites=limites):
                        m.y = y_prev
                        m.vy = -m.vy
                        dy_m = 0.0
                    else:
                        jugador.y = cand_y
                else:
                    seg_choque_y = next(
                        (
                            (sx, sy, sw, sh)
                            for sx, sy, sw, sh in segs_xy
                            if aabb_colisiona(sx, sy, sw, sh, jx, jy, jw, jh)
                        ),
                        None,
                    )
                    if seg_choque_y is not None:
                        _, sy, _, sh = seg_choque_y
                        empujado_y = (sy + sh) if dy_m > 0.0 else (sy - jh)
                        if colisiona_con_obstaculos(jx, empujado_y, jw, jh, otros_solidos, limites=limites):
                            m.y = y_prev
                            m.vy = -m.vy
                            dy_m = 0.0
                        else:
                            jugador.y = empujado_y
                            if dy_m < 0.0:
                                jugador.en_suelo = True
                                jugador.vy = 0.0
                    elif (apoyado_encima and dy_m > 0.0) or pegado_costado:
                        ny_j, _, _ = resolver_eje_y(
                            jx, jy, jw, jh, dy_m, limites=limites, obstaculos=otros_solidos
                        )
                        jugador.y = ny_j

            m.ultimo_dx = dx_m
            m.ultimo_dy = dy_m
            vivos.append(m)

        self.muros = vivos

    def impactar_proyectil(self, fx, fy, vx, vy, es_especial=False):
        """
        Si un cohete enemigo golpea un muro creado por el jugador:
        detona con una pequeña explosión Pixel-Art y le rompe un pedacito al muro.
        """
        mag = math.hypot(vx, vy)
        ux, uy = (vx / mag, vy / mag) if mag > 1e-6 else (1.0, 0.0)
        esc = float(MuroTactico.ESCALA)
        puntos = (
            (fx + ux * 10.0, fy + uy * 10.0),
            (fx + ux * 4.0, fy + uy * 4.0),
            (fx, fy),
        )

        for m in list(self.muros):
            if not m.activo:
                continue
            if fx + 14.0 < m.x or fx - 14.0 > m.x + m.ancho:
                continue
            if fy + 14.0 < m.y or fy - 14.0 > m.y + m.alto:
                continue

            impacto = None
            pt_imp = None
            for tx, ty in puntos:
                if m.x <= tx < m.x + m.ancho and m.y <= ty < m.y + m.alto:
                    c = int((tx - m.x) // esc)
                    r = int((ty - m.y) // esc)
                    if 0 <= r < m.filas and 0 <= c < m.cols and m.celdas_activas[r, c]:
                        impacto = (r, c)
                        pt_imp = (tx, ty)
                        break

            if impacto is None:
                continue

            rc, cc = impacto
            radio_largo = 3 if es_especial else 2
            max_prof = 4 if es_especial else 3

            # Romper una muesca superficial sin partir el muro de un solo cohetazo
            if m.orientacion == "horizontal":
                for dc in range(-radio_largo, radio_largo + 1):
                    nc = cc + dc
                    if not (0 <= nc < m.cols):
                        continue
                    prof = max(1, max_prof - (abs(dc) // 2))
                    rotas = 0
                    candidatas = sorted(range(m.filas), key=lambda r: abs(r - rc))
                    for nr in candidatas:
                        if m.celdas_activas[nr, nc]:
                            m.celdas_activas[nr, nc] = False
                            rotas += 1
                            if rotas >= prof:
                                break
                    for nr in range(m.filas):
                        if m.celdas_activas[nr, nc] and abs(nr - rc) <= prof + 1:
                            m.brasa_ticks[nr, nc] = max(m.brasa_ticks[nr, nc], 20)
            else:
                for dr in range(-radio_largo, radio_largo + 1):
                    nr = rc + dr
                    if not (0 <= nr < m.filas):
                        continue
                    prof = max(1, max_prof - (abs(dr) // 2))
                    rotas = 0
                    candidatas = sorted(range(m.cols), key=lambda c: abs(c - cc))
                    for nc in candidatas:
                        if m.celdas_activas[nr, nc]:
                            m.celdas_activas[nr, nc] = False
                            rotas += 1
                            if rotas >= prof:
                                break
                    for nc in range(m.cols):
                        if m.celdas_activas[nr, nc] and abs(nc - cc) <= prof + 1:
                            m.brasa_ticks[nr, nc] = max(m.brasa_ticks[nr, nc], 20)

            self._emitir_explosion_cohete(pt_imp[0], pt_imp[1], es_especial=es_especial)

            if not m.obtener_segmentos_solidos():
                m.activo = False
                self._emitir_particulas(m.x + m.ancho * 0.5, m.y + m.alto * 0.5, cantidad=14)
                self.muros = [w for w in self.muros if w.activo]
            return True

        return False

    impactar_flecha = impactar_proyectil

    def aplicar_dano_laser_rect(self, rx, ry, rw, rh, instantaneo=False, tasa_erosion=2):
        """
        Aplica impacto de láser sobre cualquier muro creado por el jugador que cruce `(rx, ry, rw, rh)`:
        - Si `instantaneo=True` (ej. RayoHorizontal o picado del Jefe): abre un agujero de lado a lado
          en la franja impactada (en muros horizontales rozados por un rayo horizontal, abre un agujero
          central de ~52 px para partirlo en dos mitades).
        - Si `instantaneo=False` (ej. RayoCielo sobre muro): quema gradualmente capa por capa hasta
          abrir el agujero.
        """
        esc = float(MuroTactico.ESCALA)
        cambio = False

        for m in list(self.muros):
            if not m.activo or not aabb_colisiona(rx, ry, rw, rh, m.x, m.y, m.ancho, m.alto):
                continue

            sx1 = max(m.x, float(rx))
            sy1 = max(m.y, float(ry))
            sx2 = min(m.x + m.ancho, float(rx + rw))
            sy2 = min(m.y + m.alto, float(ry + rh))

            # Si un rayo horizontal muy ancho cruza un muro horizontal entero, concentrar el agujero en su centro
            if instantaneo and m.orientacion == "horizontal" and (sx2 - sx1) >= m.ancho * 0.85 and rw > m.ancho * 1.5:
                cx_m = m.x + m.ancho * 0.5
                sx1 = max(m.x, cx_m - 26.0)
                sx2 = min(m.x + m.ancho, cx_m + 26.0)
                sy1 = m.y
                sy2 = m.y + m.alto

            c1 = max(0, int((sx1 - m.x) // esc))
            c2 = min(m.cols - 1, int((sx2 - m.x - 1e-4) // esc))
            r1 = max(0, int((sy1 - m.y) // esc))
            r2 = min(m.filas - 1, int((sy2 - m.y - 1e-4) // esc))
            if c2 < c1 or r2 < r1:
                continue

            if instantaneo:
                if m.orientacion == "horizontal":
                    m.celdas_activas[:, c1 : c2 + 1] = False
                    for cb in (c1 - 1, c1 - 2, c2 + 1, c2 + 2):
                        if 0 <= cb < m.cols:
                            m.brasa_ticks[:, cb] = np.maximum(m.brasa_ticks[:, cb], 42)
                else:
                    m.celdas_activas[r1 : r2 + 1, :] = False
                    for rb in (r1 - 1, r1 - 2, r2 + 1, r2 + 2):
                        if 0 <= rb < m.filas:
                            m.brasa_ticks[rb, :] = np.maximum(m.brasa_ticks[rb, :], 42)
                cambio = True
                self._emitir_particulas((sx1 + sx2) * 0.5, (sy1 + sy2) * 0.5, cantidad=10, modo="laser")
            else:
                # Erosión progresiva vertical (RayoCielo quemando desde arriba hacia abajo)
                for c in range(c1, c2 + 1):
                    if not m.celdas_activas[:, c].any():
                        continue
                    m._acum_erosion[c] += 1
                    if m._acum_erosion[c] >= tasa_erosion:
                        m._acum_erosion[c] = 0
                        vivas = np.flatnonzero(m.celdas_activas[:, c])
                        if len(vivas) > 0:
                            r_top = int(vivas[0])
                            m.celdas_activas[r_top, c] = False
                            if r_top + 1 < m.filas and m.celdas_activas[r_top + 1, c]:
                                m.brasa_ticks[r_top + 1, c] = max(m.brasa_ticks[r_top + 1, c], 34)
                            cambio = True
                if cambio and (self.ticks_ui % 3 == 0):
                    self._emitir_particulas((sx1 + sx2) * 0.5, sy1 + 4.0, cantidad=3, modo="laser")

            if not m.obtener_segmentos_solidos():
                m.activo = False
                self._emitir_particulas(m.x + m.ancho * 0.5, m.y + m.alto * 0.5, cantidad=14, modo="laser")

        self.muros = [w for w in self.muros if w.activo]
        return cambio

    def dibujar_muros(self, img):
        """Renderiza los muros del jugador en Pixel-Art con huecos/grietas, dirección y explosiones de cohetes."""
        h_img, w_img = img.shape[:2]
        esc = MuroTactico.ESCALA

        for idx, m in enumerate(self.muros):
            if not m.activo:
                continue
            x1, y1 = int(round(m.x)), int(round(m.y))
            w_m, h_m = int(round(m.ancho)), int(round(m.alto))
            x2, y2 = x1 + w_m, y1 + h_m
            if x2 <= 0 or y2 <= 0 or x1 >= w_img or y1 >= h_img:
                continue

            tex = MuroTactico._obtener_textura(m.orientacion)
            rx1, ry1 = max(0, x1), max(0, y1)
            rx2, ry2 = min(w_img, x2), min(h_img, y2)
            sx1, sy1 = rx1 - x1, ry1 - y1
            sx2, sy2 = sx1 + (rx2 - rx1), sy1 + (ry2 - ry1)
            region = img[ry1:ry2, rx1:rx2]

            grid = m.celdas_activas
            if grid.all() and not (m.brasa_ticks > 0).any():
                region[:] = tex[sy1:sy2, sx1:sx2]
            elif grid.any():
                sub_tex = tex.copy()
                rota = ~grid
                borde = np.zeros_like(grid)
                borde[:, :-1] |= grid[:, :-1] & rota[:, 1:]
                borde[:, 1:] |= grid[:, 1:] & rota[:, :-1]
                borde[:-1, :] |= grid[:-1, :] & rota[1:, :]
                borde[1:, :] |= grid[1:, :] & rota[:-1, :]
                if borde.any():
                    m_borde = np.repeat(np.repeat(borde, esc, axis=0), esc, axis=1)
                    sub_tex[m_borde] = (42, 34, 26)

                brasas = grid & (m.brasa_ticks > 0)
                if brasas.any():
                    m_brasa = np.repeat(np.repeat(brasas, esc, axis=0), esc, axis=1)
                    sub_tex[m_brasa] = (85, 200, 255)

                mask_px = np.repeat(np.repeat(grid, esc, axis=0), esc, axis=1)[sy1:sy2, sx1:sx2]
                sub_crop = sub_tex[sy1:sy2, sx1:sx2]
                region[mask_px] = sub_crop[mask_px]

            # Indicador de dirección sobre el primer segmento vivo del muro
            segs = m.obtener_segmentos_solidos()
            if segs:
                sx_s, sy_s, sw_s, sh_s = segs[0]
                cx = int(round(sx_s + sw_s * 0.5))
                cy = int(round(sy_s + sh_s * 0.5))
                mag = math.hypot(m.vx, m.vy)
                if mag > 1e-4 and sw_s >= 16.0 and sh_s >= 16.0:
                    dx_f = int(round((m.vx / mag) * 7))
                    dy_f = int(round((m.vy / mag) * 7))
                    cv2.arrowedLine(
                        img,
                        (cx - dx_f, cy - dy_f),
                        (cx + dx_f, cy + dy_f),
                        (255, 250, 185),
                        2,
                        tipLength=0.45,
                    )

            if len(self.muros) == self.MAX_MUROS and idx == 0 and grid.all():
                cv2.rectangle(img, (x1, y1), (x2 - 1, y2 - 1), (90, 180, 245), 1)

        # Renderizar pequeñas explosiones Pixel-Art activas por impacto de cohetes
        for ex in self.explosiones:
            cx_e = int(round(ex["x"]))
            cy_e = int(round(ex["y"]))
            prog = ex["ticks"] / float(max(1, ex["max_ticks"]))
            if prog < 0.34:
                # Destello inicial incandescente
                cv2.rectangle(img, (cx_e - 8, cy_e - 8), (cx_e + 8, cy_e + 8), (45, 130, 255), -1)
                cv2.rectangle(img, (cx_e - 4, cy_e - 4), (cx_e + 4, cy_e + 4), (210, 250, 255), -1)
            elif prog < 0.70:
                # Bola de fuego Pixel-Art
                c_ext = (30, 30, 225) if ex["roja"] else (35, 110, 245)
                c_int = (65, 145, 255) if ex["roja"] else (95, 215, 255)
                cv2.rectangle(img, (cx_e - 11, cy_e - 7), (cx_e + 11, cy_e + 7), c_ext, -1)
                cv2.rectangle(img, (cx_e - 7, cy_e - 11), (cx_e + 7, cy_e + 11), c_ext, -1)
                cv2.rectangle(img, (cx_e - 5, cy_e - 5), (cx_e + 5, cy_e + 5), c_int, -1)
            else:
                # Anillo de humo disipándose
                c_humo = (45, 35, 120) if ex["roja"] else (120, 126, 132)
                for dx_h, dy_h in ((-9, -5), (5, -8), (-7, 6), (6, 5)):
                    cv2.rectangle(img, (cx_e + dx_h, cy_e + dy_h), (cx_e + dx_h + 4, cy_e + dy_h + 4), c_humo, -1)

        for p in self.particulas:
            px, py, tam = int(round(p["x"])), int(round(p["y"])), p["tam"]
            cv2.rectangle(img, (px, py), (px + tam, py + tam), p["color"], -1)

    def dibujar_hud_y_overlay_pausa(self, img, jugador, jefe=None):
        """Dibuja el indicador de cooldown [E] / muros activos (X/4) y el modo Crono-Pausa."""
        h, w = img.shape[:2]

        if self.pausa_activa:
            azul = np.full_like(img, (195, 155, 85))
            cv2.addWeighted(img, 0.72, azul, 0.28, 0.0, dst=img)
            cv2.rectangle(img, (30, 30), (w - 31, h - 41), (245, 220, 110), 2)

            cx_ref = self.origen_x if self.arrastrando else self.cursor_x
            cy_ref = self.origen_y if self.arrastrando else self.cursor_y
            mx, my, mw, mh = self._calcular_caja_centrada(cx_ref, cy_ref)
            valido = self.posicion_es_valida(mx, my, mw, mh, jugador, jefe)

            x1, y1 = int(round(mx)), int(round(my))
            x2, y2 = int(round(mx + mw)), int(round(my + mh))
            color_prev = (235, 240, 95) if valido else (60, 65, 240)
            color_rell = (180, 155, 70) if valido else (45, 45, 165)

            roi = img[y1:y2, x1:x2]
            if roi.size > 0:
                capa = np.full_like(roi, color_rell)
                cv2.addWeighted(roi, 0.45, capa, 0.55, 0.0, dst=roi)
            cv2.rectangle(img, (x1, y1), (x2, y2), color_prev, 2)

            if self.arrastrando:
                ox_i, oy_i = int(round(mx + mw * 0.5)), int(round(my + mh * 0.5))
                tx_i, ty_i = int(round(self.cursor_x)), int(round(self.cursor_y))
                if math.hypot(tx_i - ox_i, ty_i - oy_i) >= 6.0:
                    cv2.arrowedLine(img, (ox_i, oy_i), (tx_i, ty_i), (255, 250, 160), 3, tipLength=0.22)
                cv2.circle(img, (ox_i, oy_i), 4, (255, 255, 255), -1)

            ori_txt = "HORIZONTAL" if self.orientacion_actual == "horizontal" else "LATERAL"
            seg_pausa = max(0.0, self.ticks_pausa_restantes / self.FPS)

            # Barra regresiva del plazo de 10 segundos manteniendo E
            bar_w = 280
            bar_x1 = w // 2 - bar_w // 2
            bar_y1 = 114
            bar_y2 = 124
            cv2.rectangle(img, (bar_x1, bar_y1), (bar_x1 + bar_w, bar_y2), (40, 32, 20), -1)
            frac_t = max(0.0, min(1.0, self.ticks_pausa_restantes / float(self.MAX_PAUSA_TICKS)))
            fill_w = int(round((bar_w - 4) * frac_t))
            if fill_w > 0:
                c_tiempo = (100, 230, 250) if frac_t > 0.25 else (70, 95, 250)
                cv2.rectangle(img, (bar_x1 + 2, bar_y1 + 2), (bar_x1 + 2 + fill_w, bar_y2 - 2), c_tiempo, -1)
            cv2.rectangle(img, (bar_x1, bar_y1), (bar_x1 + bar_w, bar_y2), (240, 215, 110), 1)

            Imagen.dibujar_texto_centrado(
                img,
                f"MANTEN [E] {seg_pausa:.1f}s [{ori_txt}] ({len(self.muros)}/{self.MAX_MUROS}) | CLICK IZQ+ARRASTRAR: PONER | CLICK DER/R: ROTAR | SOLTAR E: REANUDAR",
                w // 2,
                92,
                escala=0.47,
                color=(255, 248, 215),
                grosor=1,
                fondo_color=(52, 40, 24),
                borde_color=(240, 215, 110),
                padding_x=10,
                padding_y=6,
            )
            return

        bx1, by1 = w - 265, 40
        bx2, by2 = w - 42, 68
        cv2.rectangle(img, (bx1, by1), (bx2, by2), (242, 248, 242), -1)
        if self.cooldown_ticks > 0:
            progreso = 1.0 - (self.cooldown_ticks / float(self.COOLDOWN_E_TICKS))
            ancho_prog = int(round((bx2 - bx1 - 4) * max(0.0, min(1.0, progreso))))
            if ancho_prog > 0:
                cv2.rectangle(img, (bx1 + 2, by1 + 2), (bx1 + 2 + ancho_prog, by2 - 2), (185, 215, 235), -1)
            seg_rest = self.cooldown_ticks / self.FPS
            txt_e = f"[E] {seg_rest:.1f}s | MUROS {len(self.muros)}/{self.MAX_MUROS}"
            c_borde = (90, 120, 145)
            c_txt = (55, 75, 95)
        else:
            txt_e = f"[E] MANTEN | MUROS {len(self.muros)}/{self.MAX_MUROS}"
            c_borde = (165, 130, 45)
            c_txt = (95, 70, 20)

        cv2.rectangle(img, (bx1, by1), (bx2, by2), c_borde, 2)
        cv2.putText(
            img,
            txt_e,
            (bx1 + 9, by1 + 19),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.46,
            c_txt,
            1,
            cv2.LINE_AA,
        )
