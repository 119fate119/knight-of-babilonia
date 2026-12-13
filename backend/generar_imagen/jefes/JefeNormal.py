"""Controlador del Jefe en Modo Normal: 32 HP, escudos cada 25%, tríos de cohetes y plataformas por nivel."""

import math
import random
import cv2
from backend.generar_imagen.Imagen import Imagen
from backend.generar_imagen.SpriteJefe import SpriteJefe
from backend.generar_imagen.combate.ataques_arena import (
    OndaSuelo,
    RayoHorizontal,
    actualizar_ondas_suelo,
    actualizar_rayos,
    actualizar_rayos_cielo,
    dibujar_ondas_suelo,
    dibujar_rayos,
    dibujar_rayos_cielo,
    generar_ola_rayos_cielo,
)
from backend.generar_imagen.combate.escudo import EscudoInvulnerabilidad
from backend.generar_imagen.combate.hud import dibujar_barra_vida
from backend.generar_imagen.combate.particulas import COLORES_CABALLERO, SistemaParticulas
from backend.generar_imagen.combate.proyectiles import (
    actualizar_proyectiles,
    crear_trio_flechas_lateral,
    dibujar_proyectiles,
)
from backend.generar_imagen.fisica.colisiones import aabb_colisiona


class JefeNormal:
    """
    Jefe de Modo Normal (2 barras completas de 32 HP):
    - Escudo de invulnerabilidad de 10s cada 25% (100%=32, 75%=24, 50%=16, 25%=8):
      bloquea todo daño y dispara una ola de rayos desde el cielo bloqueables por las
      4 plataformas móviles por nivel (sin lanzar cohetes mientras ocurre).
    - FASE_1 (32 -> 0): Teletransporte con aviso, tríos laterales de cohetes y rayos horizontales.
    - Al perder toda la vida de Fase 1, recarga su barra (32 HP) y pasa a FASE_2 (ataques más
      rápidos, cohete rápido rojo con desvío por línea recta, plataformas rápidas y caída con ondas).
    - Al perder toda la vida de Fase 2: diálogo [SI]/[NO] -> Transformación e Instakill.
    """

    VIDA_MAX_TOTAL = 32
    DANO_ESPADA = 2
    DANO_PARRY = 2

    def __init__(self, w_arena=Imagen.W_DEFAULT, h_arena=Imagen.H_DEFAULT, rng=None, activar_escudo_inicial=True):
        self.w_arena = int(w_arena)
        self.h_arena = int(h_arena)
        self.suelo_y = self.h_arena - 40
        self.rng = rng or random

        self.ancho = 56
        self.alto = 76
        self.x = float(self.w_arena - 160)
        self.y_base = float(self.suelo_y - self.alto)
        self.y = self.y_base

        self.fase = "FASE_1"
        self.vida = self.VIDA_MAX_TOTAL
        self.ticks = 0
        self.ticks_en_fase = 0
        self.ticks_transformacion = 0
        self.ticks_animacion_muerte = 0
        self.decision_jugador = "SI"

        self.particulas = SistemaParticulas()
        self.proyectiles = []
        self.rayos = []
        self.rayos_cielo = []
        self.ondas = []
        self.escudo = EscudoInvulnerabilidad(
            self.VIDA_MAX_TOTAL,
            duracion_ticks=EscudoInvulnerabilidad.DURACION_DEFAULT_TICKS,
            umbrales=(1.0, 0.75, 0.50, 0.25),
        )

        self.instakill_registrado = False
        self.derrota_registrada = False
        self._ultimo_ataque_golpeado = -1
        self._ataque_bloqueado_dialogo = -1

        self.destino_teleport = None
        self.ticks_aviso_teleport = 0
        self.cayendo_con_onda = False
        self.vy_jefe = 0.0
        self.ticks_prox_teleport = 150
        self.ticks_prox_abanico = 75
        self.ticks_prox_rayo = 135
        self.ticks_prox_caida = 140

        self.opcion_si = {"etiqueta": "SI", "x": self.w_arena // 2 - 170, "y": self.h_arena - 145, "w": 110, "h": 55}
        self.opcion_no = {"etiqueta": "NO", "x": self.w_arena // 2 + 60, "y": self.h_arena - 145, "w": 110, "h": 55}

        if activar_escudo_inicial:
            self._activar_escudo_si_corresponde()
        else:
            self.escudo.umbrales_activados.add(1.0)

    @property
    def esta_en_fase_2_combate(self):
        return self.fase == "FASE_2"

    def obtener_hitbox(self):
        return float(self.x), float(self.y), float(self.ancho), float(self.alto)

    def _posiciones_teleport(self):
        return [
            (float(self.w_arena - 160), float(self.suelo_y - self.alto)),
            (110.0, float(self.suelo_y - self.alto)),
            (float(self.w_arena - 220), 185.0),
            (170.0, 185.0),
            (float(self.w_arena // 2 - self.ancho // 2), 160.0),
            (float(self.w_arena - 180), 305.0),
            (130.0, 305.0),
        ]

    def _programar_teleport(self):
        candidatos = self._posiciones_teleport()
        lejanos = [p for p in candidatos if math.hypot(p[0] - self.x, p[1] - self.y) > 120.0]
        elegido = self.rng.choice(lejanos or candidatos)
        self.destino_teleport = elegido
        self.ticks_aviso_teleport = 14 if self.esta_en_fase_2_combate else 24

    def _lanzar_trio_flechas(self):
        nuevas = crear_trio_flechas_lateral(
            self.w_arena,
            self.h_arena,
            en_fase_2=self.esta_en_fase_2_combate,
            rng=self.rng,
        )
        self.proyectiles.extend(nuevas)

    def _lanzar_rayo_horizontal(self):
        alturas = (float(self.suelo_y - 48), 458.0, 364.0, 270.0, 430.0, 230.0)
        y_rayo = self.rng.choice(alturas)
        aviso = 36 if self.esta_en_fase_2_combate else 45
        self.rayos.append(RayoHorizontal(y=y_rayo, alto=22.0, ticks_aviso=aviso, ticks_activo=18))

    def _iniciar_caida_onda(self):
        self.destino_teleport = None
        self.ticks_aviso_teleport = 0
        self.y = 110.0
        self.y_base = 110.0
        self.cayendo_con_onda = True
        self.vy_jefe = 1.0

    def _limpiar_ataques_activos(self, incluir_cielo=True):
        self.proyectiles.clear()
        self.rayos.clear()
        self.ondas.clear()
        if incluir_cielo:
            self.rayos_cielo.clear()
        self.destino_teleport = None
        self.ticks_aviso_teleport = 0
        self.cayendo_con_onda = False

    def _activar_escudo_si_corresponde(self):
        umbral = self.escudo.verificar_activacion(self.vida)
        if umbral is None:
            return None
        self._limpiar_ataques_activos(incluir_cielo=False)
        ida_y_vuelta = self.esta_en_fase_2_combate or (umbral <= 0.50)
        self.rayos_cielo = generar_ola_rayos_cielo(self.w_arena, ida_y_vuelta=ida_y_vuelta, rng=self.rng)
        self.ticks_prox_abanico = 45
        self.ticks_prox_rayo = 95
        return umbral

    def _manejar_derrota_jugador(self, callback_registrar_muerte):
        self._limpiar_ataques_activos(incluir_cielo=True)
        self.fase = "DERROTA"
        if not self.derrota_registrada:
            self.derrota_registrada = True
            if callback_registrar_muerte:
                callback_registrar_muerte()
        return "derrota"

    def _aplicar_dano_al_jefe(self, cantidad, jugador):
        if cantidad <= 0:
            return
        if self.escudo.activo:
            self.escudo.registrar_bloqueo()
            return

        self.vida = max(0, self.vida - cantidad)
        if self.vida <= 0:
            if self.fase == "FASE_1":
                self.fase = "FASE_2"
                self.vida = self.VIDA_MAX_TOTAL
                self.ticks_en_fase = 0
                self.ticks_prox_teleport = 60
                self.ticks_prox_abanico = 55
                self.ticks_prox_rayo = 95
                self.ticks_prox_caida = 110
                self.escudo = EscudoInvulnerabilidad(
                    self.VIDA_MAX_TOTAL,
                    duracion_ticks=EscudoInvulnerabilidad.DURACION_DEFAULT_TICKS,
                    umbrales=(1.0, 0.75, 0.50, 0.25),
                )
                self._activar_escudo_si_corresponde()
                return

            self.fase = "DIALOGO_INTERFASE"
            self._limpiar_ataques_activos(incluir_cielo=True)
            self._ataque_bloqueado_dialogo = jugador.ataque_id if jugador.atacando_ticks > 0 else -1
            return

        self._activar_escudo_si_corresponde()

    def _actualizar_movimiento_combate(self, gestor_muros=None):
        if self.cayendo_con_onda:
            y_prev = self.y
            self.vy_jefe = min(15.0, self.vy_jefe + 0.9)
            self.y += self.vy_jefe

            if gestor_muros is not None:
                gestor_muros.aplicar_dano_laser_rect(
                    self.x + 2.0,
                    y_prev,
                    self.ancho - 4.0,
                    (self.y + self.alto) - y_prev,
                    instantaneo=True,
                )

            if self.y + self.alto >= self.suelo_y:
                self.y = float(self.suelo_y - self.alto)
                self.y_base = self.y
                self.cayendo_con_onda = False
                self.vy_jefe = 0.0
                cx_jefe = self.x + self.ancho / 2.0
                y_onda = float(self.suelo_y - 28)
                self.ondas.append(OndaSuelo(x=cx_jefe - 22.0, y=y_onda, vx=-7.5))
                self.ondas.append(OndaSuelo(x=cx_jefe, y=y_onda, vx=7.5))
            return

        self.y = self.y_base - abs(math.sin(self.ticks * 0.045)) * 22.0
        if self.ticks_aviso_teleport > 0:
            self.ticks_aviso_teleport -= 1
            if self.ticks_aviso_teleport == 0 and self.destino_teleport is not None:
                self.x, self.y_base = self.destino_teleport
                self.y = self.y_base
                self.destino_teleport = None
        else:
            self.ticks_prox_teleport -= 1
            if self.ticks_prox_teleport <= 0:
                self._programar_teleport()
                self.ticks_prox_teleport = 95 if self.esta_en_fase_2_combate else 180

    def actualizar_tick(self, jugador, callback_registrar_muerte=None, gestor_muros=None):
        """Actualiza al jefe, escudo/ola de rayos del cielo, ataques y transiciones de fase."""
        self.ticks += 1
        self.ticks_en_fase += 1
        hitbox_espada = jugador.obtener_hitbox_espada()

        if self.fase in ("FASE_1", "FASE_2"):
            estaba_escudo_activo = self.escudo.activo
            if estaba_escudo_activo:
                self.escudo.actualizar()
                if not self.escudo.activo:
                    self.rayos_cielo.clear()
                    self.ticks_prox_abanico = 40
                    self.ticks_prox_rayo = 90

            if self.escudo.activo:
                # Durante los 10s de escudo, no lanza proyectiles/rayos horizontales; cae la ola del cielo
                self.y = self.y_base - abs(math.sin(self.ticks * 0.045)) * 18.0
            else:
                self._actualizar_movimiento_combate(gestor_muros=gestor_muros)

                self.ticks_prox_abanico -= 1
                if self.ticks_prox_abanico <= 0:
                    self._lanzar_trio_flechas()
                    self.ticks_prox_abanico = 85 if self.esta_en_fase_2_combate else 110

                self.ticks_prox_rayo -= 1
                if self.ticks_prox_rayo <= 0:
                    self._lanzar_rayo_horizontal()
                    self.ticks_prox_rayo = 135 if self.esta_en_fase_2_combate else 175

                if self.esta_en_fase_2_combate:
                    self.ticks_prox_caida -= 1
                    if self.ticks_prox_caida <= 0 and not self.cayendo_con_onda:
                        self._iniciar_caida_onda()
                        self.ticks_prox_caida = 190

            boss_rect = self.obtener_hitbox()
            dano_acumulado = 0

            if (
                hitbox_espada is not None
                and jugador.ataque_id != self._ultimo_ataque_golpeado
                and aabb_colisiona(*hitbox_espada, *boss_rect)
            ):
                self._ultimo_ataque_golpeado = jugador.ataque_id
                if self.escudo.activo:
                    # En invulnerabilidad no recibe daño y el picado sigue pasando hacia abajo sin rebotar
                    self.escudo.registrar_bloqueo()
                else:
                    dano_acumulado += self.DANO_ESPADA
                    if jugador.atacando_abajo:
                        jugador.rebotar_ataque_abajo()

            dano_acumulado += jugador.actualizar_boomerang(boss_rect)

            coberturas_muros = gestor_muros.obtener_obstaculos_solidos() if gestor_muros is not None else []

            self.proyectiles, impactos_parry, murio_proj = actualizar_proyectiles(
                self.proyectiles,
                jugador,
                boss_rect,
                self.w_arena,
                self.h_arena,
                vel_retorno=11.5,
                plataformas=coberturas_muros,
                gestor_muros=gestor_muros,
            )
            dano_acumulado += impactos_parry * self.DANO_PARRY

            self.rayos, murio_rayo = actualizar_rayos(
                self.rayos,
                jugador,
                self.w_arena,
                gestor_muros=gestor_muros,
            )
            self.ondas, murio_onda = actualizar_ondas_suelo(
                self.ondas,
                jugador,
                self.w_arena,
                gestor_muros=gestor_muros,
            )
            self.rayos_cielo, murio_cielo = actualizar_rayos_cielo(
                self.rayos_cielo,
                jugador,
                coberturas_muros,
                y_techo=30.0,
                suelo_y=float(self.suelo_y),
                gestor_muros=gestor_muros,
            )

            if murio_proj or murio_rayo or murio_onda or murio_cielo:
                return self._manejar_derrota_jugador(callback_registrar_muerte)

            self._aplicar_dano_al_jefe(dano_acumulado, jugador)

        elif self.fase == "DIALOGO_INTERFASE":
            jugador.actualizar_boomerang(None)
            if hitbox_espada is not None and jugador.ataque_id != self._ataque_bloqueado_dialogo:
                for clave, op in (("SI", self.opcion_si), ("NO", self.opcion_no)):
                    if aabb_colisiona(*hitbox_espada, op["x"], op["y"], op["w"], op["h"]):
                        self.decision_jugador = clave
                        self.fase = "FASE_2_TRANSFORMACION"
                        self.ticks_transformacion = 0
                        break

        elif self.fase == "FASE_2_TRANSFORMACION":
            self.ticks_transformacion += 1
            self.ancho = min(140, 56 + self.ticks_transformacion * 2)
            self.alto = min(190, 76 + self.ticks_transformacion * 2)
            self.x = float(self.w_arena - 90 - self.ancho)
            self.y = float(self.suelo_y - self.alto)

            if self.ticks_transformacion >= 55:
                jugador.medios_corazones = 0
                if not self.instakill_registrado:
                    self.instakill_registrado = True
                    if callback_registrar_muerte:
                        callback_registrar_muerte()
                self.ticks_animacion_muerte = 0
                self.particulas.generar_explosion(
                    jugador.x + jugador.ancho / 2.0,
                    jugador.y + jugador.alto / 2.0,
                    cantidad=26,
                    colores=COLORES_CABALLERO,
                )
                self.fase = "ANIMACION_MUERTE_INSTAKILL"

        elif self.fase == "ANIMACION_MUERTE_INSTAKILL":
            self.ticks_animacion_muerte += 1
            self.particulas.actualizar(suelo_y=self.suelo_y, gravedad=0.38)
            if self.ticks_animacion_muerte >= 48:
                self.fase = "PANTALLA_INSTAKILL"

        return None

    def renderizar(self, img, jugador, muertes_totales, gestor_muros=None):
        h, w = img.shape[:2]

        if self.fase == "DERROTA":
            color_marco = (45, 45, 140)
            color_borde = (25, 25, 90)
            cv2.rectangle(img, (0, 0), (w - 1, h - 1), color_marco, 40)
            cv2.rectangle(img, (40, 40), (w - 41, h - 41), color_borde, 4)

            Imagen.dibujar_texto_centrado(
                img,
                "HAS CAIDO EN MODO NORMAL",
                w // 2,
                h // 2 - 40,
                escala=1.0,
                color=(30, 30, 140),
                grosor=2,
                fondo_color=(245, 240, 240),
                borde_color=color_borde,
                padding_x=24,
                padding_y=18,
            )
            Imagen.dibujar_texto_centrado(
                img,
                f"MUERTES TOTALES: {muertes_totales}",
                w // 2,
                h // 2 + 25,
                escala=0.75,
                color=(60, 40, 120),
                grosor=2,
            )
            Imagen.dibujar_texto_centrado(
                img,
                "ESPACIO / R: REINTENTAR PELEA   |   ENTER: VOLVER AL LABERINTO",
                w // 2,
                h // 2 + 75,
                escala=0.7,
                color=(35, 75, 35),
                grosor=2,
                fondo_color=(235, 250, 235),
                borde_color=(50, 120, 50),
                padding_x=18,
                padding_y=10,
            )
            return

        if self.fase == "PANTALLA_INSTAKILL":
            color_marco = (60, 60, 170)
            color_borde = (30, 30, 110)
            cv2.rectangle(img, (0, 0), (w - 1, h - 1), color_marco, 40)
            cv2.rectangle(img, (40, 40), (w - 41, h - 41), color_borde, 4)

            if self.decision_jugador == "NO":
                mensaje_instakill = "instakill, esto es solo normal, debias seguir"
            else:
                mensaje_instakill = "instakill, esto es solo normal, hubieras jugado el dificil"

            Imagen.dibujar_texto_centrado(
                img,
                mensaje_instakill,
                w // 2,
                h // 2 - 25,
                escala=0.92,
                color=(30, 30, 140),
                grosor=2,
                fondo_color=(240, 240, 255),
                borde_color=color_borde,
                padding_x=24,
                padding_y=18,
            )
            Imagen.dibujar_texto_centrado(
                img,
                f"MUERTES TOTALES: {muertes_totales} | PRESS ENTER PARA VOLVER AL LABERINTO",
                w // 2,
                h // 2 + 55,
                escala=0.72,
                color=(60, 60, 130),
                grosor=2,
            )
            return

        mirando_der = (jugador.x + jugador.ancho * 0.5) > (self.x + self.ancho * 0.5)

        if self.destino_teleport is not None and self.ticks_aviso_teleport > 0:
            tx, ty = int(round(self.destino_teleport[0])), int(round(self.destino_teleport[1]))
            if (self.ticks_aviso_teleport // 2) % 2 == 0:
                _, mask_tp = SpriteJefe.obtener_pose("idle_1", mirando_derecha=mirando_der)
                th, tw = mask_tp.shape[:2]
                rx1, ry1 = max(0, tx), max(0, ty)
                rx2, ry2 = min(w, tx + tw), min(h, ty + th)
                if rx2 > rx1 and ry2 > ry1:
                    sub_m = mask_tp[ry1 - ty : ry2 - ty, rx1 - tx : rx2 - tx]
                    color_sombra = (210, 120, 245) if self.esta_en_fase_2_combate else (140, 215, 160)
                    img[ry1:ry2, rx1:rx2][sub_m] = color_sombra
            cv2.rectangle(img, (tx, ty), (tx + self.ancho, ty + self.alto), (180, 120, 230), 1)

        bx, by, bw, bh = int(round(self.x)), int(round(self.y)), int(self.ancho), int(self.alto)
        if self.fase in ("FASE_2_TRANSFORMACION", "ANIMACION_MUERTE_INSTAKILL"):
            pose_coloso = "canalizar_1" if ((self.ticks // 8) % 2 == 0) else "canalizar_2"
            cv2.circle(img, (bx + bw // 2, by + bh // 2), bw // 2 + 22, (40, 35, 190), 3)
            SpriteJefe.dibujar_en_lienzo(
                img,
                bx,
                by,
                bw,
                bh,
                nombre_pose=pose_coloso,
                nombre_paleta="coloso",
                mirando_derecha=mirando_der,
            )

            jx, jy, jw, jh = jugador.obtener_hitbox()
            cx_j = int(round(jx + jw / 2.0))
            cy_j = int(round(jy + jh / 2.0))

            if self.fase == "FASE_2_TRANSFORMACION" and self.ticks_transformacion > 30:
                cv2.line(img, (bx + bw // 2, by + bh // 2), (cx_j, cy_j), (40, 40, 255), 28)
                cv2.line(img, (bx + bw // 2, by + bh // 2), (cx_j, cy_j), (200, 255, 255), 10)

            if self.fase == "ANIMACION_MUERTE_INSTAKILL":
                if self.ticks_animacion_muerte < 18:
                    radio_onda = self.ticks_animacion_muerte * 7
                    cv2.circle(img, (cx_j, cy_j), radio_onda, (80, 120, 255), 4)
                    cv2.circle(img, (cx_j, cy_j), max(2, radio_onda // 2), (220, 255, 255), -1)
                self.particulas.dibujar(img)
        else:
            en_fase_2 = self.esta_en_fase_2_combate
            paleta_jefe = "fase_2" if en_fase_2 else "fase_1"
            color_barra = (40, 40, 235) if en_fase_2 else (50, 60, 210)

            canalizando = self.escudo.activo or any(r.ticks_aviso > 0 for r in self.rayos)
            if self.cayendo_con_onda:
                pose_jefe = "caida"
            elif canalizando:
                pose_jefe = "canalizar_1" if ((self.ticks // 10) % 2 == 0) else "canalizar_2"
            else:
                pose_jefe = ("idle_1", "idle_2", "idle_3", "idle_4")[(self.ticks // 11) % 4]

            if en_fase_2:
                radio_aura = bw // 2 + 12 + int(round(math.sin(self.ticks * 0.12) * 3))
                cv2.circle(img, (bx + bw // 2, by + bh // 2), radio_aura, (95, 50, 175), 2)

            SpriteJefe.dibujar_en_lienzo(
                img,
                bx,
                by,
                bw,
                bh,
                nombre_pose=pose_jefe,
                nombre_paleta=paleta_jefe,
                mirando_derecha=mirando_der,
            )
            dibujar_barra_vida(
                img,
                bx + bw // 2,
                by - 20,
                self.vida,
                self.VIDA_MAX_TOTAL,
                ancho=96,
                color_relleno=color_barra,
                divisiones=4,
            )
            self.escudo.dibujar(img, bx, by, bw, bh)

        coberturas_cielo = gestor_muros.obtener_obstaculos_solidos() if gestor_muros is not None else []

        dibujar_rayos_cielo(
            img,
            self.rayos_cielo,
            coberturas_cielo,
            y_techo=30.0,
            suelo_y=float(self.suelo_y),
        )
        dibujar_rayos(img, self.rayos, self.w_arena)
        dibujar_ondas_suelo(img, self.ondas)
        dibujar_proyectiles(img, self.proyectiles)

        if self.fase == "DIALOGO_INTERFASE":
            Imagen.dibujar_texto_centrado(
                img,
                "esto fue bastante normal, deseas seguir?",
                w // 2,
                h // 2 - 50,
                escala=0.9,
                color=(35, 80, 35),
                grosor=2,
                fondo_color=(240, 252, 240),
                borde_color=(60, 140, 60),
                padding_x=22,
                padding_y=16,
            )
            Imagen.dibujar_texto_centrado(
                img,
                "(Golpea SI o NO con un ESPADAZO - Click Izquierdo)",
                w // 2,
                h // 2 + 5,
                escala=0.62,
                color=(70, 120, 70),
                grosor=2,
            )

            for op in (self.opcion_si, self.opcion_no):
                x1, y1 = op["x"], op["y"]
                x2, y2 = x1 + op["w"], y1 + op["h"]
                cv2.rectangle(img, (x1, y1), (x2, y2), (235, 250, 235), -1)
                cv2.rectangle(img, (x1, y1), (x2, y2), (50, 130, 50), 3)
                Imagen.dibujar_texto_centrado(
                    img,
                    op["etiqueta"],
                    x1 + op["w"] // 2,
                    y1 + op["h"] // 2,
                    escala=0.85,
                    color=(35, 95, 35),
                    grosor=2,
                )
