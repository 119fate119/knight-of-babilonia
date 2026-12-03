"""Escena de dificultad Normal: órbita de 4 plataformas, escudo cada 25%, ola de rayos y giro Instakill."""

from backend.generar_imagen.combate.hud import dibujar_corazones
from backend.generar_imagen.escenas.base import ArenaCombateBase
from backend.generar_imagen.jefes.JefeNormal import JefeNormal


class DificultadNormal(ArenaCombateBase):
    """Modo Normal: combate 2 fases contra JefeNormal + diálogo final Instakill + pantalla de derrota."""

    nombre = "NORMAL"
    clave_cache = "normal"
    color_relleno = (100, 200, 100)
    color_borde = (60, 140, 60)
    spawn_x = 90.0
    plataformas_en_cache = False

    def iniciar(self, estado, jugador):
        super().iniciar(estado, jugador)
        estado.jefe = JefeNormal(w_arena=estado.w_real, h_arena=estado.h_real)

    def actualizar_tick(self, teclas_activas, estado, jugador, callback_registrar_muerte=None):
        jefe = estado.jefe
        if jefe is None:
            self.iniciar(estado, jugador)
            jefe = estado.jefe

        if "enter" in teclas_activas:
            return "selector"

        if jefe.fase == "PANTALLA_INSTAKILL":
            return None

        if jefe.fase == "DERROTA":
            if (" " in teclas_activas) or ("space" in teclas_activas) or ("r" in teclas_activas):
                teclas_activas.clear()
                self.iniciar(estado, jugador)
            return None

        w = estado.w_real
        h = estado.h_real
        solidos = self.obtener_obstaculos_solidos(w, h)

        if jefe.fase in ("FASE_1", "FASE_2"):
            jefe.gestor_plataformas.actualizar()
            deltas = jefe.gestor_plataformas.ultimos_deltas
        else:
            deltas = None

        atravesables = jefe.gestor_plataformas.plataformas_actuales
        x, y = jugador.actualizar_con_gravedad(
            teclas_activas,
            limites=(w, h),
            obstaculos=solidos,
            plataformas_atravesables=atravesables,
            deltas_plataformas=deltas,
        )
        estado.pos_x = x
        estado.pos_y = y

        evento = jefe.actualizar_tick(jugador, callback_registrar_muerte=callback_registrar_muerte)
        if evento == "volver_selector":
            return "selector"

        return None

    def renderizar(self, img, estado, jugador, base_path, muertes_totales):
        jefe = estado.jefe
        if jefe and jefe.fase in ("PANTALLA_INSTAKILL", "DERROTA"):
            jefe.renderizar(img, jugador, muertes_totales)
            return

        self._asegurar_fondo_cache(img, estado, muertes_totales)
        if jefe:
            jefe.gestor_plataformas.dibujar(img, self.color_relleno, self.color_borde)

        dibujar_corazones(img, jugador.medios_corazones, x_inicio=45, y_inicio=42)

        if not (jefe and jefe.fase in ("ANIMACION_MUERTE_INSTAKILL", "PANTALLA_INSTAKILL")):
            jugador.dibujar(img, base_path)
        if jefe:
            jefe.renderizar(img, jugador, muertes_totales)
