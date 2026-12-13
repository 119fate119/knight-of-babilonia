"""Motor de juego en RAM con estado tipado y persistencia desacoplada de EstadisticaGlobal."""

from dataclasses import dataclass, field
from pathlib import Path
import threading
import time
import cv2
from backend.generar_imagen.Imagen import Imagen
from backend.generar_imagen.Jugador import Jugador
from backend.generar_imagen.LaberintoSelector import LaberintoSelector
from backend.generar_imagen.escenas import REGISTRO_DIFICULTADES


@dataclass
class EstadoJuego:
    """Estado explícito de la sesión activa del motor en memoria."""

    modo_actual: str = "selector"
    estado_selector: dict = field(default_factory=dict)
    pos_x: int = 0
    pos_y: int = 0
    w_real: int = Imagen.W_DEFAULT
    h_real: int = Imagen.H_DEFAULT
    cache_fondo_modo: object = None
    cache_fondo_key: tuple | None = None
    jefe: object = None
    gestor_muros: object = None
    eventos_raton: list = field(default_factory=list)
    cursor_x: float = 620.0
    cursor_y: float = 300.0
    estado_tutorial: dict = field(default_factory=dict)
    estado_facil: str | None = None


def _obtener_muertes_orm():
    from backend.models import EstadisticaGlobal

    return EstadisticaGlobal.obtener().muertes


def _registrar_muerte_orm(cantidad=1):
    from backend.models import EstadisticaGlobal

    return EstadisticaGlobal.registrar_muerte(cantidad)


class MotorTiempoReal:
    """
    Motor de juego en memoria RAM usando Django + OpenCV (cv2) + NumPy.
    """

    FPS = 60
    FRAME_TIME = 1.0 / FPS

    def __init__(
        self,
        base_path,
        obtener_muertes_fn=None,
        registrar_muerte_fn=None,
    ):
        self.base_path = base_path
        self.lock = threading.Lock()
        self.ancho_pers = Jugador.TAM_TOP_DOWN
        self.alto_pers = Jugador.TAM_TOP_DOWN

        self._obtener_muertes_fn = obtener_muertes_fn or _obtener_muertes_orm
        self._registrar_muerte_fn = registrar_muerte_fn or _registrar_muerte_orm

        self.teclas_activas = set()
        self.estado = EstadoJuego()
        self.jugador = None
        self.muertes_totales = 0
        self._muertes_pendientes_db = 0
        self.fondo_selector_cache = None
        self._selector_cache_sucio = False
        self.inicializado = False

        self._frame_cond = threading.Condition()
        self._ultimo_frame_bytes = None
        self._ultimo_frame_seq = 0
        self._productor_hilo = None
        self._productor_activo = False

    def sincronizar_muertes_db(self):
        try:
            self.muertes_totales = int(self._obtener_muertes_fn())
        except Exception:
            pass
        return self.muertes_totales

    def registrar_muerte(self):
        self.muertes_totales += 1
        self._muertes_pendientes_db += 1
        # Limpiar caché obsoleta del selector; se regenerará al volver al selector.
        self.fondo_selector_cache = None
        self._selector_cache_sucio = True
        return self.muertes_totales

    def flush_muertes_db(self):
        """Persiste en DB las muertes acumuladas en memoria fuera del tick."""
        with self.lock:
            pendientes = self._muertes_pendientes_db
            if pendientes <= 0:
                return self.muertes_totales
            self._muertes_pendientes_db = 0

        try:
            try:
                total = int(self._registrar_muerte_fn(pendientes))
            except TypeError:
                total = self.muertes_totales
                for _ in range(pendientes):
                    total = int(self._registrar_muerte_fn())
            with self.lock:
                self.muertes_totales = total
        except Exception:
            with self.lock:
                self._muertes_pendientes_db += pendientes
        return self.muertes_totales

    def _regenerar_cache_fondo_selector(self):
        estado_lab = self.estado.estado_selector
        if not estado_lab:
            return
        w_real = estado_lab["w_real"]
        h_real = estado_lab["h_real"]
        lienzo = Imagen(w=w_real, h=h_real)
        img_fondo = lienzo.crear_lienzo(color=(255, 255, 255))
        LaberintoSelector.renderizar(img_fondo, estado_lab, self.muertes_totales)
        self.fondo_selector_cache = img_fondo
        self._selector_cache_sucio = False

    def reiniciar_a_selector(self, sincronizar_db=False):
        if sincronizar_db:
            self.sincronizar_muertes_db()
        self.fondo_selector_cache = None
        self._selector_cache_sucio = True
        estado_lab = LaberintoSelector.generar_estado(self.ancho_pers, self.alto_pers)
        self.estado = EstadoJuego(
            modo_actual="selector",
            estado_selector=estado_lab,
            pos_x=estado_lab["spawn_x"],
            pos_y=estado_lab["spawn_y"],
            w_real=estado_lab["w_real"],
            h_real=estado_lab["h_real"],
        )

        self.jugador = Jugador(
            velocidad=6.0,
            ancho=self.ancho_pers,
            alto=self.alto_pers,
        )
        self.jugador.configurar_modo_top_down(estado_lab["spawn_x"], estado_lab["spawn_y"])
        self.teclas_activas.clear()
        self._regenerar_cache_fondo_selector()
        self.inicializado = True
        return True

    def asegurar_inicializado(self):
        if not self.inicializado or self.jugador is None:
            return self.reiniciar_a_selector(sincronizar_db=True)
        return True

    def actualizar_input(self, tecla, accion, x=None, y=None):
        tecla = (tecla or "").lower().strip()
        if not tecla:
            return
        with self.lock:
            if x is not None:
                self.estado.cursor_x = float(x)
            if y is not None:
                self.estado.cursor_y = float(y)

            if tecla == "cursor":
                if self.estado.gestor_muros is not None:
                    self.estado.gestor_muros.actualizar_cursor(x, y)
                return

            if tecla in ("click_izq", "click_der") and (
                self.estado.gestor_muros is not None and self.estado.gestor_muros.pausa_activa
            ):
                self.estado.eventos_raton.append((tecla, accion, x, y))
                self.teclas_activas.discard(tecla)
                return

            if accion in ("down", "press"):
                self.teclas_activas.add(tecla)
            elif accion == "up":
                self.teclas_activas.discard(tecla)

    def avanzar_tick(self, tecla_puntual=None):
        """Avanza 1 tick de lógica sin codificar JPEG (útil para tests y renderizado)."""
        if not self.asegurar_inicializado():
            return False

        teclas = {tecla_puntual.lower().strip()} if tecla_puntual else self.teclas_activas
        estado_lab = self.estado.estado_selector
        w_real = estado_lab["w_real"]
        h_real = estado_lab["h_real"]
        modo_actual = self.estado.modo_actual

        if modo_actual == "selector":
            if teclas:
                obstaculos = LaberintoSelector.obtener_obstaculos(estado_lab)
                x, y = self.jugador.actualizar_top_down(
                    teclas,
                    limites=(w_real, h_real),
                    obstaculos=obstaculos,
                )
                self.estado.pos_x = x
                self.estado.pos_y = y

                boton_pisado = LaberintoSelector.detectar_boton_pisado(estado_lab, self.jugador)
                if boton_pisado and boton_pisado in REGISTRO_DIFICULTADES:
                    self.estado.modo_actual = boton_pisado
                    self.teclas_activas.clear()
                    self.estado.eventos_raton.clear()
                    REGISTRO_DIFICULTADES[boton_pisado].iniciar(self.estado, self.jugador)
            else:
                self.jugador.ticks_animacion += 1
        else:
            clase_dif = REGISTRO_DIFICULTADES.get(modo_actual)
            if clase_dif is None:
                self.reiniciar_a_selector()
            else:
                nuevo_estado = clase_dif.actualizar_tick(
                    teclas,
                    self.estado,
                    self.jugador,
                    callback_registrar_muerte=self.registrar_muerte,
                )
                if nuevo_estado == "selector":
                    self.reiniciar_a_selector()

        return True

    def renderizar_frame(self):
        """Renderiza el frame actual en BGR (NumPy) sin codificar."""
        modo_actual = self.estado.modo_actual
        if modo_actual == "selector":
            if self.fondo_selector_cache is None or self._selector_cache_sucio:
                self._regenerar_cache_fondo_selector()
            img = self.fondo_selector_cache.copy()
            self.jugador.dibujar(img, self.base_path)
            return img

        lienzo = Imagen(w=self.estado.w_real, h=self.estado.h_real)
        img = lienzo.crear_lienzo(color=(255, 255, 255))
        REGISTRO_DIFICULTADES[modo_actual].renderizar(
            img,
            self.estado,
            self.jugador,
            self.base_path,
            self.muertes_totales,
        )
        return img

    def ejecutar_tick_y_renderizar(self, tecla_puntual=None):
        """Avanza 1 tick de simulación y devuelve el frame JPEG codificado."""
        with self.lock:
            if not self.avanzar_tick(tecla_puntual=tecla_puntual):
                return None
            img = self.renderizar_frame()
            hay_pendientes = self._muertes_pendientes_db > 0

        if hay_pendientes:
            self.flush_muertes_db()

        ok, buffer = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
        if not ok:
            return None
        return buffer.tobytes()

    def _publicar_frame(self, frame_bytes):
        with self._frame_cond:
            self._ultimo_frame_bytes = frame_bytes
            self._ultimo_frame_seq += 1
            self._frame_cond.notify_all()

    def _bucle_productor(self):
        while self._productor_activo:
            t0 = time.perf_counter()
            frame_bytes = self.ejecutar_tick_y_renderizar()
            if frame_bytes is not None:
                self._publicar_frame(frame_bytes)
            transcurrido = time.perf_counter() - t0
            espera = self.FRAME_TIME - transcurrido
            if espera > 0:
                time.sleep(espera)

    def iniciar_productor(self):
        with self._frame_cond:
            if self._productor_activo and self._productor_hilo is not None and self._productor_hilo.is_alive():
                return
            self._productor_activo = True
            self._productor_hilo = threading.Thread(
                target=self._bucle_productor,
                name="MotorTiempoReal-Productor",
                daemon=True,
            )
            self._productor_hilo.start()

    def detener_productor(self):
        with self._frame_cond:
            self._productor_activo = False
            self._frame_cond.notify_all()

    def obtener_ultimo_frame(self, ultimo_seq=None, timeout=0.5):
        """Espera y devuelve (frame_bytes, seq) del último frame publicado."""
        with self._frame_cond:
            if ultimo_seq is not None and self._ultimo_frame_seq == ultimo_seq:
                self._frame_cond.wait(timeout=timeout)
            elif self._ultimo_frame_bytes is None:
                self._frame_cond.wait(timeout=timeout)
            return self._ultimo_frame_bytes, self._ultimo_frame_seq

    def generador_stream_mjpeg(self):
        """Generador continuo para StreamingHttpResponse (consumidor sin avanzar ticks)."""
        self.iniciar_productor()
        ultimo_seq = None
        while True:
            frame_bytes, seq = self.obtener_ultimo_frame(ultimo_seq=ultimo_seq, timeout=0.5)
            if frame_bytes is None or seq == ultimo_seq:
                continue
            ultimo_seq = seq
            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n" + frame_bytes + b"\r\n"
            )


MOTOR_GLOBAL = MotorTiempoReal(base_path=str(Path(__file__).resolve().parents[2]))
