"""Modo Tutorial interactivo: guía completa de botones y sala de práctica segura en tiempo real."""

import cv2
from backend.generar_imagen.Imagen import Imagen
from backend.generar_imagen.SpriteJefe import SpriteJefe
from backend.generar_imagen.combate.escudo import EscudoInvulnerabilidad
from backend.generar_imagen.combate.hud import (
    dibujar_barra_vida,
    dibujar_corazones,
    dibujar_indicador_escudo,
)
from backend.generar_imagen.combate.muros_tacticos import GestorMurosTacticos
from backend.generar_imagen.combate.proyectiles import (
    Proyectil,
    actualizar_proyectiles,
    dibujar_proyectiles,
)
from backend.generar_imagen.escenas.base import ArenaCombateBase
from backend.generar_imagen.fisica.colisiones import aabb_colisiona


class DificultadTutorial(ArenaCombateBase):
    """
    Sala interactiva de entrenamiento (sin muertes):
    - Carteles claros en pantalla explicando todos los botones y combinaciones.
    - Pilar vertical para practicar Wall-Slide y Wall-Jump.
    - Muñeco vulnerable (con lanzador suave de cohetes para practicar Espadazo, Parry, Boomerang
      y Rebote Pogo con S + Click Izq en el aire).
    - Gólem con Escudo permanente en el aire para comprobar que S + Click Izq no hace daño y
      sigue cayendo hacia abajo cuando el enemigo es invulnerable.
    - Mecánica completa de mantener [E] (hasta 10s, CD 3s, hasta 4 muros móviles).
    """

    nombre = "TUTORIAL"
    clave_cache = "tutorial"
    color_relleno = (115, 185, 140)
    color_borde = (55, 120, 80)
    spawn_x = 85.0
    plataformas_en_cache = False

    PILAR_PRACTICA = (230, 310, 24, 250)
    MUNECO_RECT = (690.0, 484.0, 56.0, 76.0)
    ESTATUA_ESCUDO_RECT = (985.0, 385.0, 56.0, 76.0)
    VIDA_MAX_MUNECO = 16

    def obtener_obstaculos_solidos(self, w, h):
        solidos = super().obtener_obstaculos_solidos(w, h)
        solidos.append(self.PILAR_PRACTICA)
        return solidos

    def titulo_hud(self, muertes_totales):
        return "MODO TUTORIAL - SALA DE PRACTICA (ENTER: VOLVER)"

    def iniciar(self, estado, jugador):
        super().iniciar(estado, jugador)
        estado.gestor_muros = GestorMurosTacticos(w_arena=estado.w_real, h_arena=estado.h_real)
        estado.gestor_muros.actualizar_cursor(estado.cursor_x, estado.cursor_y)
        estado.eventos_raton.clear()

        escudo_estatua = EscudoInvulnerabilidad(32, duracion_ticks=999999)
        escudo_estatua.verificar_activacion(32)

        estado.estado_tutorial = {
            "ticks": 0,
            "vida_muneco": self.VIDA_MAX_MUNECO,
            "ultimo_ataque_id": -1,
            "ultimo_ataque_escudo_id": -1,
            "mensaje_accion": "PRUEBA LOS BOTONES LIBREMENTE!",
            "ticks_mensaje": 180,
            "proyectiles": [],
            "ticks_prox_flecha": 120,
            "escudo_estatua": escudo_estatua,
        }

    def _dibujar_paneles_guia(self, fondo, w):
        paneles = (
            (
                44,
                78,
                398,
                196,
                "1. MOVIMIENTO Y PAREDES",
                (
                    "A / D : Moverse izquierda / derecha",
                    "W / ESPACIO : Saltar",
                    "TOCAR MURO EN AIRE : Pegarse y deslizar",
                    "W / ESPACIO EN MURO : Wall-Jump (trepar)",
                    "S : Agacharse o soltarse rapido del muro",
                ),
            ),
            (
                412,
                78,
                816,
                196,
                "2. ATAQUES Y REBOTE EN AIRE",
                (
                    "CLICK IZQ : Espadazo y devolver cohetes",
                    "  -> El cohete sale hacia tu espadazo",
                    "S + CLICK IZQ (AIRE) : Caida con espada",
                    "  -> Rebota si dana; atraviesa escudos",
                    "CLICK DER : Lanzar Boomerang",
                ),
            ),
            (
                830,
                78,
                w - 44,
                196,
                "3. MUROS [E], ESCUDO [Q] Y SALIDA",
                (
                    "MANTENER E : Congela tiempo (max 10s, CD 3s)",
                    "CLICK IZQ + ARRASTRAR : Poner muro movil (4)",
                    "CLICK DER o R (en pausa) : Rotar Horiz/Lateral",
                    "Q : Escudo 2s (quieto e invulnerable, CD 6s)",
                    "ENTER : Volver al Laberinto Selector",
                ),
            ),
        )

        for x1, y1, x2, y2, titulo, lineas in paneles:
            cv2.rectangle(fondo, (x1, y1), (x2, y2), (244, 250, 246), -1)
            cv2.rectangle(fondo, (x1, y1), (x2, y2), self.color_borde, 2)
            cv2.rectangle(fondo, (x1, y1), (x2, y1 + 24), (218, 240, 226), -1)
            cv2.line(fondo, (x1, y1 + 24), (x2, y1 + 24), self.color_borde, 1)
            cv2.putText(
                fondo,
                titulo,
                (x1 + 10, y1 + 17),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45,
                (30, 80, 50),
                1,
                cv2.LINE_AA,
            )
            for idx, texto in enumerate(lineas):
                cv2.putText(
                    fondo,
                    texto,
                    (x1 + 10, y1 + 42 + idx * 18),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.39,
                    (40, 55, 45),
                    1,
                    cv2.LINE_AA,
                )

        # Etiqueta del pilar de práctica de Wall-Jump
        px, py, pw, _ = self.PILAR_PRACTICA
        Imagen.dibujar_texto_centrado(
            fondo,
            "PILAR WALL-JUMP",
            px + pw // 2,
            py - 14,
            escala=0.42,
            color=(40, 95, 60),
            grosor=1,
        )

    def _asegurar_fondo_cache(self, img, estado, muertes_totales):
        h, w = img.shape[:2]
        cache_key = (self.clave_cache, w, h)
        if estado.cache_fondo_key != cache_key or estado.cache_fondo_modo is None:
            super()._asegurar_fondo_cache(img, estado, muertes_totales)
            fondo = estado.cache_fondo_modo.copy()
            self._dibujar_paneles_guia(fondo, w)
            estado.cache_fondo_modo = fondo
            estado.cache_fondo_key = cache_key
        img[:] = estado.cache_fondo_modo

    def actualizar_tick(self, teclas_activas, estado, jugador, callback_registrar_muerte=None):
        if "enter" in teclas_activas:
            if estado.gestor_muros is not None:
                estado.gestor_muros.pausa_activa = False
            return "selector"

        if not estado.estado_tutorial or estado.gestor_muros is None:
            self.iniciar(estado, jugador)

        tut = estado.estado_tutorial
        gm = estado.gestor_muros
        gm.actualizar_cursor(estado.cursor_x, estado.cursor_y)
        gm.procesar_teclas_sistema(teclas_activas)

        if gm.pausa_activa:
            while estado.eventos_raton:
                boton, accion, ex, ey = estado.eventos_raton.pop(0)
                gm.manejar_evento_raton_en_pausa(boton, accion, ex, ey, jugador, None)
            if "click_der" in teclas_activas:
                teclas_activas.discard("click_der")
                gm.rotar_orientacion()
            if "click_izq" in teclas_activas:
                teclas_activas.discard("click_izq")
                gm.manejar_evento_raton_en_pausa(
                    "click_izq", "press", estado.cursor_x, estado.cursor_y, jugador, None
                )
            return None

        estado.eventos_raton.clear()
        tut["ticks"] += 1
        if tut["ticks_mensaje"] > 0:
            tut["ticks_mensaje"] -= 1

        escudo_est = tut["escudo_estatua"]
        escudo_est.ticks_restantes = 999999
        escudo_est.actualizar()

        w = estado.w_real
        h = estado.h_real
        solidos = self.obtener_obstaculos_solidos(w, h)
        gm.actualizar_tick(jugador, solidos, boss_rect=self.MUNECO_RECT)

        solidos_totales = solidos + gm.obtener_obstaculos_solidos()
        x, y = jugador.actualizar_con_gravedad(
            teclas_activas,
            limites=(w, h),
            obstaculos=solidos_totales,
        )
        estado.pos_x = x
        estado.pos_y = y

        # Evaluar golpes del Caballero sobre el Muñeco Vulnerable y la Estatua con Escudo
        hitbox_espada = jugador.obtener_hitbox_espada()
        mx, my, mw, mh = self.MUNECO_RECT
        ex, ey, ew, eh = self.ESTATUA_ESCUDO_RECT

        if hitbox_espada is not None:
            if jugador.ataque_id != tut["ultimo_ataque_id"] and aabb_colisiona(*hitbox_espada, mx, my, mw, mh):
                tut["ultimo_ataque_id"] = jugador.ataque_id
                tut["vida_muneco"] -= 2
                if jugador.atacando_abajo:
                    jugador.rebotar_ataque_abajo()
                    tut["mensaje_accion"] = "PICADO CON REBOTE POGO! (-2 HP)"
                else:
                    tut["mensaje_accion"] = "ESPADAZO! (-2 HP)"
                tut["ticks_mensaje"] = 110

            if (
                jugador.ataque_id != tut["ultimo_ataque_escudo_id"]
                and aabb_colisiona(*hitbox_espada, ex, ey, ew, eh)
            ):
                tut["ultimo_ataque_escudo_id"] = jugador.ataque_id
                escudo_est.registrar_bloqueo()
                if jugador.atacando_abajo:
                    tut["mensaje_accion"] = "ESCUDO BLOQUEA (0 DANO): SIGUES CAYENDO!"
                else:
                    tut["mensaje_accion"] = "ESCUDO INVULNERABLE (0 DANO)"
                tut["ticks_mensaje"] = 120

        dano_boom = jugador.actualizar_boomerang(self.MUNECO_RECT)
        if dano_boom > 0:
            tut["vida_muneco"] -= dano_boom
            tut["mensaje_accion"] = "IMPACTO DE BOOMERANG! (-1 HP)"
            tut["ticks_mensaje"] = 110

        # Cohete lento periódica de práctica (sin muerte: restaura corazones si toca al jugador)
        tut["ticks_prox_flecha"] -= 1
        if tut["ticks_prox_flecha"] <= 0 and len(tut["proyectiles"]) < 2:
            tut["proyectiles"].append(
                Proyectil(x=mx - 10.0, y=my + 36.0, vx=-4.3, vy=0.0, radio=10, devolvible=True)
            )
            tut["ticks_prox_flecha"] = 165

        tut["proyectiles"], parries, _ = actualizar_proyectiles(
            tut["proyectiles"],
            jugador,
            self.MUNECO_RECT,
            w,
            h,
            vel_retorno=11.0,
            gestor_muros=gm,
        )
        if parries > 0:
            tut["vida_muneco"] -= parries * 2
            tut["mensaje_accion"] = "COHETE DEVUELTO (PARRY)! (-2 HP)"
            tut["ticks_mensaje"] = 120

        # En el tutorial el jugador nunca muere
        jugador.medios_corazones = jugador.MAX_MEDIOS_CORAZONES

        if tut["vida_muneco"] <= 0:
            tut["vida_muneco"] = self.VIDA_MAX_MUNECO
            tut["mensaje_accion"] = "MUNECO RESTAURADO! SIGUE PRACTICANDO"
            tut["ticks_mensaje"] = 120

        return None

    def renderizar(self, img, estado, jugador, base_path, muertes_totales):
        if not estado.estado_tutorial:
            self.iniciar(estado, jugador)

        tut = estado.estado_tutorial
        gm = estado.gestor_muros
        self._asegurar_fondo_cache(img, estado, muertes_totales)

        if gm:
            gm.dibujar_muros(img)

        dibujar_corazones(img, jugador.medios_corazones, x_inicio=45, y_inicio=42)

        # 1) Dibujar Muñeco Vulnerable
        mx, my, mw, mh = (int(round(v)) for v in self.MUNECO_RECT)
        pose_m = ("idle_1", "idle_2", "idle_3", "idle_4")[(tut["ticks"] // 12) % 4]
        SpriteJefe.dibujar_en_lienzo(
            img,
            mx,
            my,
            mw,
            mh,
            nombre_pose=pose_m,
            nombre_paleta="fase_1",
            mirando_derecha=jugador.x > mx,
        )
        dibujar_barra_vida(
            img,
            mx + mw // 2,
            my - 18,
            tut["vida_muneco"],
            self.VIDA_MAX_MUNECO,
            ancho=84,
            color_relleno=(50, 160, 70),
            divisiones=4,
        )
        Imagen.dibujar_texto_centrado(
            img,
            "MUNECO (REBOTE S+CLICK)",
            mx + mw // 2,
            my - 30,
            escala=0.40,
            color=(35, 95, 45),
            grosor=1,
        )

        # 2) Dibujar Estatua flotante con Escudo Invulnerable
        ex, ey, ew, eh = (int(round(v)) for v in self.ESTATUA_ESCUDO_RECT)
        pose_e = "canalizar_1" if ((tut["ticks"] // 12) % 2 == 0) else "canalizar_2"
        SpriteJefe.dibujar_en_lienzo(
            img,
            ex,
            ey,
            ew,
            eh,
            nombre_pose=pose_e,
            nombre_paleta="fase_2",
            mirando_derecha=False,
        )
        tut["escudo_estatua"].dibujar(img, ex, ey, ew, eh)
        Imagen.dibujar_texto_centrado(
            img,
            "CON ESCUDO (ATRAVIESAS)",
            ex + ew // 2,
            ey - 28,
            escala=0.40,
            color=(95, 45, 130),
            grosor=1,
        )

        dibujar_proyectiles(img, tut["proyectiles"])
        jugador.dibujar(img, base_path)

        if tut["ticks_mensaje"] > 0 and tut["mensaje_accion"]:
            Imagen.dibujar_texto_centrado(
                img,
                tut["mensaje_accion"],
                img.shape[1] // 2,
                222,
                escala=0.52,
                color=(30, 85, 50),
                grosor=2,
                fondo_color=(235, 252, 238),
                borde_color=self.color_borde,
                padding_x=12,
                padding_y=5,
            )

        if gm:
            gm.dibujar_hud_y_overlay_pausa(img, jugador, None)
            if not gm.pausa_activa:
                dibujar_indicador_escudo(img, jugador)
