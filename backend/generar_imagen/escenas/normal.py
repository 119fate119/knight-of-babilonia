"""Escena de dificultad Normal: arena limpia donde las únicas plataformas/muros son hasta 4 creados con [E]."""

from backend.generar_imagen.combate.hud import dibujar_corazones, dibujar_indicador_escudo
from backend.generar_imagen.combate.muros_tacticos import GestorMurosTacticos
from backend.generar_imagen.escenas.base import ArenaCombateBase
from backend.generar_imagen.jefes.JefeNormal import JefeNormal


class DificultadNormal(ArenaCombateBase):
    """Modo Normal: combate 2 fases contra JefeNormal usando únicamente hasta 4 muros creados con [E]."""

    nombre = "NORMAL"
    clave_cache = "normal"
    color_relleno = (100, 200, 100)
    color_borde = (60, 140, 60)
    spawn_x = 90.0
    plataformas_en_cache = False

    def iniciar(self, estado, jugador):
        super().iniciar(estado, jugador)
        estado.jefe = JefeNormal(w_arena=estado.w_real, h_arena=estado.h_real)
        estado.gestor_muros = GestorMurosTacticos(w_arena=estado.w_real, h_arena=estado.h_real)
        estado.gestor_muros.actualizar_cursor(estado.cursor_x, estado.cursor_y)
        estado.eventos_raton.clear()

    def actualizar_tick(self, teclas_activas, estado, jugador, callback_registrar_muerte=None):
        jefe = estado.jefe
        if jefe is None:
            self.iniciar(estado, jugador)
            jefe = estado.jefe

        if estado.gestor_muros is None:
            estado.gestor_muros = GestorMurosTacticos(w_arena=estado.w_real, h_arena=estado.h_real)
        gestor_muros = estado.gestor_muros

        if "enter" in teclas_activas:
            gestor_muros.pausa_activa = False
            return "selector"

        if jefe.fase == "PANTALLA_INSTAKILL":
            gestor_muros.pausa_activa = False
            return None

        if jefe.fase == "DERROTA":
            gestor_muros.pausa_activa = False
            if (" " in teclas_activas) or ("space" in teclas_activas) or ("r" in teclas_activas):
                teclas_activas.clear()
                self.iniciar(estado, jugador)
            return None

        gestor_muros.actualizar_cursor(estado.cursor_x, estado.cursor_y)

        if jefe.fase in ("FASE_1", "FASE_2"):
            gestor_muros.procesar_teclas_sistema(teclas_activas)
        else:
            gestor_muros.pausa_activa = False
            teclas_activas.discard("e")

        if gestor_muros.pausa_activa:
            while estado.eventos_raton:
                boton, accion, ex, ey = estado.eventos_raton.pop(0)
                gestor_muros.manejar_evento_raton_en_pausa(boton, accion, ex, ey, jugador, jefe)

            if "click_der" in teclas_activas:
                teclas_activas.discard("click_der")
                gestor_muros.rotar_orientacion()
            if "click_izq" in teclas_activas:
                teclas_activas.discard("click_izq")
                gestor_muros.manejar_evento_raton_en_pausa(
                    "click_izq", "press", estado.cursor_x, estado.cursor_y, jugador, jefe
                )
            return None

        estado.eventos_raton.clear()

        w = estado.w_real
        h = estado.h_real
        solidos = self.obtener_obstaculos_solidos(w, h)

        if jefe.fase in ("FASE_1", "FASE_2"):
            gestor_muros.actualizar_tick(jugador, solidos, boss_rect=jefe.obtener_hitbox())
        elif gestor_muros.muros:
            gestor_muros.limpiar_todo()

        solidos_totales = solidos + gestor_muros.obtener_obstaculos_solidos()
        x, y = jugador.actualizar_con_gravedad(
            teclas_activas,
            limites=(w, h),
            obstaculos=solidos_totales,
        )
        estado.pos_x = x
        estado.pos_y = y

        evento = jefe.actualizar_tick(
            jugador,
            callback_registrar_muerte=callback_registrar_muerte,
            gestor_muros=gestor_muros,
        )
        if evento == "volver_selector":
            return "selector"

        return None

    def renderizar(self, img, estado, jugador, base_path, muertes_totales):
        jefe = estado.jefe
        gestor_muros = estado.gestor_muros

        if jefe and jefe.fase in ("PANTALLA_INSTAKILL", "DERROTA"):
            jefe.renderizar(img, jugador, muertes_totales)
            return

        self._asegurar_fondo_cache(img, estado, muertes_totales)
        if gestor_muros:
            gestor_muros.dibujar_muros(img)

        dibujar_corazones(img, jugador.medios_corazones, x_inicio=45, y_inicio=42)

        if not (jefe and jefe.fase in ("ANIMACION_MUERTE_INSTAKILL", "PANTALLA_INSTAKILL")):
            jugador.dibujar(img, base_path)
        if jefe:
            jefe.renderizar(img, jugador, muertes_totales, gestor_muros=gestor_muros)
        if gestor_muros and jefe and jefe.fase in ("FASE_1", "FASE_2"):
            gestor_muros.dibujar_hud_y_overlay_pausa(img, jugador, jefe)
            if not gestor_muros.pausa_activa:
                dibujar_indicador_escudo(img, jugador)
