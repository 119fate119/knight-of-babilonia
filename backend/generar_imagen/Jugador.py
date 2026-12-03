"""Entidad del Caballero en el lienzo OpenCV: estado, física, espada y boomerang."""

import cv2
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
    - 5 Corazones de vida (10 medios corazones; cada impacto quita 1 medio corazón).
    - Espadazo con Click Izquierdo ('click_izq') hacia donde mira el caballero.
    - Boomerang con Click Derecho ('click_der') tras una breve animación paralizada de lanzamiento.
    """

    ANCHO_COMBATE = 28
    ALTO_DE_PIE = 42
    ALTO_AGACHADO = 22
    TAM_TOP_DOWN = 28

    MAX_MEDIOS_CORAZONES = 10
    DURACION_ATAQUE_FRAMES = 12
    COOLDOWN_ATAQUE_FRAMES = 16
    ALCANCE_ESPADA_X = 36
    DURACION_LANZAMIENTO_BOOMERANG = 12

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

        self.medios_corazones = self.MAX_MEDIOS_CORAZONES
        self.invulnerable_ticks = 0
        self.atacando_ticks = 0
        self.cooldown_ataque_ticks = 0
        self.ataque_id = 0

        self.lanzando_boomerang_ticks = 0
        self.boomerang = None
        self._plataformas_ignoradas = []
        self._plataforma_soporte_idx = None

    @property
    def esta_paralizado(self):
        return self.lanzando_boomerang_ticks > 0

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
        self.cooldown_ataque_ticks = 0
        self.lanzando_boomerang_ticks = 0
        self.boomerang = None
        self._plataformas_ignoradas = []
        self._plataforma_soporte_idx = None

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
        self.cooldown_ataque_ticks = 0
        self.ataque_id = 0
        self.lanzando_boomerang_ticks = 0
        self.boomerang = None
        self._plataformas_ignoradas = []
        self._plataforma_soporte_idx = None

    def recibir_dano(self, medios_corazones_dano=1):
        """Aplica daño al caballero y retorna True si llegó a 0 corazones."""
        if self.invulnerable_ticks > 0:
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
        """Retorna la caja continua de corte (x, y, w, h) hacia donde mira, o None si no ataca."""
        if self.atacando_ticks <= 0:
            return None

        hx, hy, hw, hh = self.obtener_hitbox()
        ancho_corte = float(self.ALCANCE_ESPADA_X)
        alto_corte = hh + 6.0
        cy = hy - 3.0
        cx = (hx + hw - 4.0) if self.mirando_derecha else (hx - ancho_corte + 4.0)
        return cx, cy, ancho_corte, alto_corte

    def actualizar_top_down(self, teclas_activas, limites=None, obstaculos=None):
        """Movimiento 2D top-down a 60 FPS con deslizamiento por muros y esquinas."""
        self.modo_top_down = True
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
        if not self._plataformas_ignoradas or not plataformas_atravesables:
            self._plataformas_ignoradas = []
            return
        activas = []
        for idx in self._plataformas_ignoradas:
            if idx < 0 or idx >= len(plataformas_atravesables):
                continue
            ox, oy, ow, _ = plataformas_atravesables[idx]
            cruza_x = self.x + EPSILON < ox + ow and ox + EPSILON < self.x + self.ancho
            sigue_encima_o_cruzando = (self.y + self.alto) <= (oy + 3.0)
            if cruza_x and sigue_encima_o_cruzando:
                activas.append(idx)
        self._plataformas_ignoradas = activas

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
            or self._plataforma_soporte_idx is None
            or not deltas_plataformas
            or not plataformas_atravesables
        ):
            return
        idx = self._plataforma_soporte_idx
        if idx < 0 or idx >= len(deltas_plataformas) or idx in self._plataformas_ignoradas:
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
        bajo_pies = self._plataformas_bajo_pies(plataformas_atravesables)
        self._plataforma_soporte_idx = bajo_pies[0] if bajo_pies else None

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
        espadazo (Click Izquierdo) y lanzamiento de boomerang (Click Derecho).
        """
        self.modo_top_down = False
        self.ticks_animacion += 1

        if self.invulnerable_ticks > 0:
            self.invulnerable_ticks -= 1
        if self.atacando_ticks > 0:
            self.atacando_ticks -= 1
        if self.cooldown_ataque_ticks > 0:
            self.cooldown_ataque_ticks -= 1

        self._aplicar_arrastre_plataforma(limites, obstaculos, plataformas_atravesables, deltas_plataformas)

        # Si está en la animación de lanzamiento del boomerang, queda paralizado hasta soltarlo
        if self.lanzando_boomerang_ticks > 0:
            teclas_activas.discard("click_izq")
            teclas_activas.discard("click_der")
            self.vx = 0.0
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
                self.vx = 0.0
                self.vy = self.gravedad if self.en_suelo else 0.0
                self._resolver_eje_y_y_actualizar_soporte(
                    limites, obstaculos, plataformas_atravesables, deltas_plataformas
                )
                return int(round(self.x)), int(round(self.y))

        if "click_izq" in teclas_activas and self.cooldown_ataque_ticks <= 0:
            self.atacando_ticks = self.DURACION_ATAQUE_FRAMES
            self.cooldown_ataque_ticks = self.COOLDOWN_ATAQUE_FRAMES
            self.ataque_id += 1
            teclas_activas.discard("click_izq")

        quiere_agacharse = "s" in teclas_activas
        self._actualizar_estado_agachado(quiere_agacharse, obstaculos)

        vel_actual = self.velocidad * (0.48 if (self.agachado and self.en_suelo) else 1.0)
        self.vx = 0.0
        if "d" in teclas_activas:
            self.vx += vel_actual
            self.mirando_derecha = True
        if "a" in teclas_activas:
            self.vx -= vel_actual
            self.mirando_derecha = False

        espacio_pulsado = (" " in teclas_activas) or ("space" in teclas_activas)
        w_pulsado = "w" in teclas_activas
        bajo_pies = self._plataformas_bajo_pies(plataformas_atravesables)

        # S + Espacio sobre plataforma atravesable: bajar hacia abajo
        if quiere_agacharse and espacio_pulsado and bajo_pies:
            for idx_plat in bajo_pies:
                if idx_plat not in self._plataformas_ignoradas:
                    self._plataformas_ignoradas.append(idx_plat)
            self._plataforma_soporte_idx = None
            self.en_suelo = False
            self.vy = max(self.vy, 1.5)
        else:
            quiere_saltar = w_pulsado or (espacio_pulsado and not quiere_agacharse)
            if quiere_saltar and self.en_suelo:
                if self.agachado:
                    self._actualizar_estado_agachado(False, obstaculos)
                if not self.agachado:
                    self._plataforma_soporte_idx = None
                    self.vy = self.impulso_salto
                    self.en_suelo = False

        mult_gravedad = 1.85 if (quiere_agacharse and not self.en_suelo and self.vy > -2.0) else 1.0
        max_caida = self.max_vel_caida * (1.25 if mult_gravedad > 1.0 else 1.0)
        self.vy = min(self.vy + self.gravedad * mult_gravedad, max_caida)

        self.x = resolver_eje_x(
            self.x, self.y, float(self.ancho), float(self.alto), self.vx, limites=limites, obstaculos=obstaculos
        )

        self._resolver_eje_y_y_actualizar_soporte(
            limites, obstaculos, plataformas_atravesables, deltas_plataformas
        )
        return int(round(self.x)), int(round(self.y))

    def movimiento_personaje(self, key, limites=None, obstaculos=None):
        return self.actualizar_top_down({key}, limites=limites, obstaculos=obstaculos)

    def _seleccionar_pose_actual(self):
        if self.modo_top_down:
            return "top_down"
        if self.lanzando_boomerang_ticks > 0:
            return "throw_crouch" if self.agachado else "throw"
        if self.atacando_ticks > 0:
            return "attack_crouch" if self.agachado else "attack"
        if self.agachado:
            return "crouch"
        if not self.en_suelo:
            return "jump"
        if abs(self.vx) > 0.1:
            return "run_1" if ((self.ticks_animacion // 7) % 2 == 0) else "run_2"
        return "idle"

    def dibujar(self, img, base_path=None):
        """Dibuja al Caballero procedural, el arco de espadazo y el boomerang si está en vuelo."""
        if self.boomerang is not None:
            self.boomerang.dibujar(img)

        if self.invulnerable_ticks > 0 and (self.invulnerable_ticks // 3) % 2 == 1:
            return

        pose = self._seleccionar_pose_actual()
        sprite, mask = SpriteCaballero.obtener_pose(pose, mirando_derecha=self.mirando_derecha)

        h_sp, w_sp = sprite.shape[:2]
        h_img, w_img = img.shape[:2]
        ix, iy = int(round(self.x)), int(round(self.y))

        x1 = max(0, min(ix, w_img - w_sp))
        y1 = max(0, min(iy, h_img - h_sp))
        x2 = min(w_img, x1 + w_sp)
        y2 = min(h_img, y1 + h_sp)

        recorte_h = y2 - y1
        recorte_w = x2 - x1
        if recorte_h > 0 and recorte_w > 0:
            region = img[y1:y2, x1:x2]
            sub_sprite = sprite[:recorte_h, :recorte_w]
            sub_mask = mask[:recorte_h, :recorte_w]
            region[sub_mask] = sub_sprite[sub_mask]

        hitbox_espada = self.obtener_hitbox_espada()
        if hitbox_espada is not None:
            sx, sy, sw, sh = (int(round(v)) for v in hitbox_espada)
            cy = sy + sh // 2
            if self.mirando_derecha:
                cx = sx + 6
                cv2.ellipse(img, (cx, cy), (sw - 6, sh // 2), 0, -65, 65, (255, 245, 150), 4)
                cv2.ellipse(img, (cx + 4, cy), (sw - 10, sh // 2 - 4), 0, -55, 55, (255, 255, 255), 2)
            else:
                cx = sx + sw - 6
                cv2.ellipse(img, (cx, cy), (sw - 6, sh // 2), 0, 115, 245, (255, 245, 150), 4)
                cv2.ellipse(img, (cx - 4, cy), (sw - 10, sh // 2 - 4), 0, 125, 235, (255, 255, 255), 2)
