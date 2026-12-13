"""Tests unitarios de física, plataformas por alturas, tríos de flechas, escudos y motor 60 FPS."""

import math
import random
from types import SimpleNamespace
import unittest

from backend.generar_imagen.Imagen import Imagen
from backend.generar_imagen.Jugador import Jugador
from backend.generar_imagen.LaberintoSelector import LaberintoSelector
from backend.generar_imagen.MotorTiempoReal import MotorTiempoReal
from backend.generar_imagen.SpriteCaballero import SpriteCaballero
from backend.generar_imagen.SpriteJefe import SpriteJefe
from backend.generar_imagen.combate.ataques_arena import (
    OndaSuelo,
    RayoCielo,
    RayoHorizontal,
    actualizar_rayos,
    actualizar_rayos_cielo,
    calcular_segmentos_rayo_cielo,
)
from backend.generar_imagen.combate.escudo import EscudoInvulnerabilidad
from backend.generar_imagen.combate.muros_tacticos import GestorMurosTacticos
from backend.generar_imagen.combate.proyectiles import (
    Proyectil,
    actualizar_proyectiles,
    crear_trio_flechas_lateral,
)
from backend.generar_imagen.escenas import DificultadDificil, DificultadNormal
from backend.generar_imagen.fisica.colisiones import (
    aabb_colisiona,
    circulo_aabb_colisiona,
    hay_linea_vision_despejada,
    mover_top_down,
    resolver_eje_x,
    resolver_eje_y,
    segmento_intersecta_aabb,
)
from backend.generar_imagen.jefes.JefeNormal import JefeNormal


def _crear_personaje_dummy():
    return SimpleNamespace(x=50, y=50, velocidad=25, nombre="CaballeroTest")


class ColisionesFisicaTests(unittest.TestCase):
    def test_aabb_bordes_tocandose_no_colisionan(self):
        self.assertFalse(aabb_colisiona(100.0, 100.0, 28.0, 42.0, 128.0, 100.0, 40.0, 40.0))
        self.assertFalse(aabb_colisiona(100.0, 100.0, 28.0, 42.0, 100.0, 142.0, 40.0, 40.0))
        self.assertTrue(aabb_colisiona(100.0, 100.0, 28.0, 42.0, 127.5, 100.0, 40.0, 40.0))

    def test_circulo_aabb_precision_esquinas(self):
        self.assertFalse(circulo_aabb_colisiona(91.0, 91.0, 10.0, 100.0, 100.0, 40.0, 40.0))
        self.assertTrue(circulo_aabb_colisiona(95.0, 95.0, 10.0, 100.0, 100.0, 40.0, 40.0))

    def test_resolver_eje_x_sin_break_temprano_elige_obstaculo_mas_cercano(self):
        obstaculos = [
            (132.0, 100.0, 20.0, 40.0),
            (129.0, 100.0, 20.0, 40.0),
        ]
        nx = resolver_eje_x(100.0, 100.0, 28.0, 42.0, 6.0, limites=(500, 500), obstaculos=obstaculos)
        self.assertAlmostEqual(nx, 101.0)

    def test_esquina_piso_y_pared_sin_teletransporte(self):
        w, h = 1240, 600
        obstaculos = DificultadNormal().obtener_obstaculos_solidos(w, h)
        x = resolver_eje_x(30.0, 518.0, 28.0, 42.0, -2.88, limites=(w, h), obstaculos=obstaculos)
        self.assertAlmostEqual(x, 30.0)
        x_der = resolver_eje_x(30.0, 518.0, 28.0, 42.0, 2.88, limites=(w, h), obstaculos=obstaculos)
        self.assertAlmostEqual(x_der, 32.88)

        ny, bloqueo, en_suelo = resolver_eje_y(30.0, 518.0, 28.0, 42.0, 0.75, limites=(w, h), obstaculos=obstaculos)
        self.assertAlmostEqual(ny, 518.0)
        self.assertTrue(bloqueo)
        self.assertTrue(en_suelo)

    def test_swept_sin_tunneling_velocidad_alta(self):
        pared_fina = [(150.0, 0.0, 8.0, 200.0)]
        nx = resolver_eje_x(100.0, 50.0, 28.0, 42.0, 80.0, limites=(500, 500), obstaculos=pared_fina)
        self.assertAlmostEqual(nx, 122.0)

    def test_top_down_deslizamiento_muro_y_asistencia_esquina(self):
        muros = [(80.0, 80.0, 40.0, 40.0)]
        nx, ny = mover_top_down(86.0, 123.0, 28.0, 28.0, 0.0, -6.0, limites=(400, 400), obstaculos=muros)
        self.assertAlmostEqual(nx, 86.0)
        self.assertAlmostEqual(ny, 120.0)

        nx2, ny2 = mover_top_down(116.0, 122.0, 28.0, 28.0, 0.0, -6.0, limites=(400, 400), obstaculos=muros)
        self.assertAlmostEqual(nx2, 120.0)
        self.assertAlmostEqual(ny2, 116.0)


class JugadorFisicaYOneWayTests(unittest.TestCase):
    def test_movimiento_agachado_subpixel_y_tunel_bajo_dificil(self):
        w, h = Imagen.W_DEFAULT, Imagen.H_DEFAULT
        escena = DificultadDificil()
        solidos = escena.obtener_obstaculos_solidos(w, h)
        atravesables = escena.obtener_plataformas_atravesables(w, h)
        jugador = Jugador(_crear_personaje_dummy(), velocidad=6.0)
        jugador.configurar_modo_combate(spawn_x=500.0, spawn_y=float(h - 40 - jugador.ALTO_DE_PIE))

        jugador.actualizar_con_gravedad(set(), limites=(w, h), obstaculos=solidos, plataformas_atravesables=atravesables)
        self.assertTrue(jugador.en_suelo)

        for _ in range(15):
            jugador.actualizar_con_gravedad({"d"}, limites=(w, h), obstaculos=solidos, plataformas_atravesables=atravesables)
        self.assertAlmostEqual(jugador.x, 512.0)

        x_inicial = jugador.x
        for _ in range(35):
            jugador.actualizar_con_gravedad({"d", "s"}, limites=(w, h), obstaculos=solidos, plataformas_atravesables=atravesables)
        self.assertTrue(jugador.agachado)
        self.assertAlmostEqual(jugador.vx, 0.0)
        self.assertAlmostEqual(jugador.x, x_inicial)

        for _ in range(45):
            jugador.actualizar_con_gravedad({"s"}, limites=(w, h), obstaculos=solidos, plataformas_atravesables=atravesables)
        self.assertTrue(jugador.agachado)
        self.assertAlmostEqual(jugador.vx, 0.0)
        self.assertAlmostEqual(jugador.x, x_inicial)

        for _ in range(45):
            jugador.actualizar_con_gravedad({"a", "s"}, limites=(w, h), obstaculos=solidos, plataformas_atravesables=atravesables)
        self.assertTrue(jugador.agachado)
        self.assertAlmostEqual(jugador.vx, 0.0)
        self.assertAlmostEqual(jugador.x, x_inicial)

        jugador.actualizar_con_gravedad(set(), limites=(w, h), obstaculos=solidos, plataformas_atravesables=atravesables)
        self.assertFalse(jugador.agachado)

    def test_plataforma_atravesable_subida_agachado_y_bajada_s_espacio(self):
        w, h = 1240, 600
        solidos = DificultadNormal().obtener_obstaculos_solidos(w, h)
        plat_one_way = [(200, 460, 200, 16)]
        jugador = Jugador(_crear_personaje_dummy(), velocidad=6.0)
        jugador.configurar_modo_combate(spawn_x=250.0, spawn_y=float(h - 40 - jugador.ALTO_DE_PIE))

        jugador.actualizar_con_gravedad(set(), limites=(w, h), obstaculos=solidos, plataformas_atravesables=plat_one_way)
        jugador.actualizar_con_gravedad({"w"}, limites=(w, h), obstaculos=solidos, plataformas_atravesables=plat_one_way)
        subio_sobre_plataforma = False
        for _ in range(40):
            jugador.actualizar_con_gravedad(set(), limites=(w, h), obstaculos=solidos, plataformas_atravesables=plat_one_way)
            if jugador.y + jugador.alto < 460.0:
                subio_sobre_plataforma = True
            if subio_sobre_plataforma and jugador.en_suelo:
                break

        self.assertTrue(subio_sobre_plataforma)
        self.assertTrue(jugador.en_suelo)
        self.assertAlmostEqual(jugador.y + jugador.alto, 460.0)

        for _ in range(5):
            jugador.actualizar_con_gravedad({"s"}, limites=(w, h), obstaculos=solidos, plataformas_atravesables=plat_one_way)
        self.assertTrue(jugador.agachado)
        self.assertTrue(jugador.en_suelo)
        self.assertAlmostEqual(jugador.y + jugador.alto, 460.0)

        jugador.actualizar_con_gravedad({"s", " "}, limites=(w, h), obstaculos=solidos, plataformas_atravesables=plat_one_way)
        self.assertFalse(jugador.en_suelo)
        for _ in range(30):
            jugador.actualizar_con_gravedad(set(), limites=(w, h), obstaculos=solidos, plataformas_atravesables=plat_one_way)
        self.assertTrue(jugador.en_suelo)
        self.assertAlmostEqual(jugador.y + jugador.alto, 560.0)

    def test_top_down_laberinto_selector_no_penetra_muros(self):
        estado_lab = LaberintoSelector.generar_estado(Jugador.TAM_TOP_DOWN, Jugador.TAM_TOP_DOWN)
        obstaculos = LaberintoSelector.obtener_obstaculos(estado_lab)
        limites = (estado_lab["w_real"], estado_lab["h_real"])
        jugador = Jugador(_crear_personaje_dummy(), velocidad=6.0)
        jugador.configurar_modo_top_down(estado_lab["spawn_x"], estado_lab["spawn_y"])

        for teclas in ({"d"}, {"w"}, {"a"}, {"s"}, {"d", "w"}, {"a", "s"}):
            for _ in range(30):
                jugador.actualizar_top_down(teclas, limites=limites, obstaculos=obstaculos)
                hx, hy, hw, hh = jugador.obtener_hitbox()
                for ox, oy, ow, oh in obstaculos:
                    self.assertFalse(aabb_colisiona(hx, hy, hw, hh, ox, oy, ow, oh))


class ArenaSinPlataformasPreviasTests(unittest.TestCase):
    def test_arena_normal_inicia_limpia_sin_plataformas_automaticas_y_limite_4(self):
        w, h = 1240, 600
        escena = DificultadNormal()
        self.assertEqual(escena.obtener_plataformas_atravesables(w, h), [])

        jefe = JefeNormal(w_arena=w, h_arena=h, rng=random.Random(9))
        self.assertFalse(hasattr(jefe, "gestor_plataformas"))
        self.assertEqual(GestorMurosTacticos.MAX_MUROS, 4)


class TrioFlechasYLineaVisionTests(unittest.TestCase):
    def test_linea_vision_bloqueada_por_plataforma_vs_despejada(self):
        plat = [(300.0, 300.0, 170.0, 16.0)]
        self.assertTrue(segmento_intersecta_aabb(200.0, 220.0, 480.0, 400.0, *plat[0]))
        self.assertFalse(hay_linea_vision_despejada(200.0, 220.0, 480.0, 400.0, plat))
        self.assertTrue(hay_linea_vision_despejada(200.0, 220.0, 260.0, 400.0, plat))

    def test_trio_fase_1_y_fase_2_adelantada_y_giro_unico_sin_teledirigir(self):
        w, h = 1240, 600
        rng = random.Random(21)

        trio_f1 = crear_trio_flechas_lateral(w, h, en_fase_2=False, rng=rng)
        self.assertEqual(len(trio_f1), 3)
        self.assertTrue(all(f.devolvible for f in trio_f1))
        self.assertFalse(any(f.es_especial_fase_2 for f in trio_f1))

        trio_f2 = crear_trio_flechas_lateral(w, h, en_fase_2=True, rng=rng)
        self.assertEqual(len(trio_f2), 3)
        self.assertTrue(all(f.devolvible for f in trio_f2))
        especiales = [f for f in trio_f2 if f.es_especial_fase_2]
        normales = [f for f in trio_f2 if not f.es_especial_fase_2]
        self.assertEqual(len(especiales), 1)
        self.assertGreater(
            math.hypot(especiales[0].vx, especiales[0].vy),
            math.hypot(normales[0].vx, normales[0].vy),
        )

        # Flecha especial: NO cambia dirección si una plataforma bloquea la recta al jugador
        jugador = Jugador(_crear_personaje_dummy(), velocidad=6.0)
        jugador.configurar_modo_combate(spawn_x=500.0, spawn_y=450.0)
        flecha_esp = Proyectil(
            x=200.0,
            y=200.0,
            vx=6.9,
            vy=0.0,
            radio=10,
            devolvible=True,
            es_especial_fase_2=True,
        )
        plat_bloqueante = [(280.0, 310.0, 220.0, 16.0)]
        boss_rect = (1000.0, 400.0, 56.0, 76.0)

        restantes, _, _ = actualizar_proyectiles(
            [flecha_esp], jugador, boss_rect, w, h, plataformas=plat_bloqueante
        )
        self.assertFalse(restantes[0].ya_cambio_direccion)
        self.assertAlmostEqual(restantes[0].vy, 0.0)

        # Cuando la línea recta queda despejada, gira UNA sola vez hacia donde estaba el jugador
        restantes, _, _ = actualizar_proyectiles(
            restantes, jugador, boss_rect, w, h, plataformas=[]
        )
        self.assertTrue(restantes[0].ya_cambio_direccion)
        vx_fijado, vy_fijado = restantes[0].vx, restantes[0].vy
        self.assertGreater(vy_fijado, 0.0)

        # Si el jugador se mueve a otro lado después, la flecha NO lo persigue teledirigidamente
        jugador.x = 100.0
        jugador.y = 100.0
        restantes, _, _ = actualizar_proyectiles(
            restantes, jugador, boss_rect, w, h, plataformas=[]
        )
        self.assertAlmostEqual(restantes[0].vx, vx_fijado)
        self.assertAlmostEqual(restantes[0].vy, vy_fijado)


class EscudoJugadorTests(unittest.TestCase):
    def _jugador_en_suelo(self):
        w, h = 1240, 600
        solidos = DificultadNormal().obtener_obstaculos_solidos(w, h)
        jugador = Jugador(velocidad=6.0)
        jugador.configurar_modo_combate(spawn_x=300.0, spawn_y=518.0)
        for _ in range(3):
            jugador.actualizar_con_gravedad(set(), limites=(w, h), obstaculos=solidos)
        return jugador, w, h, solidos

    def test_q_activa_escudo_quieto_invulnerable_y_cooldown(self):
        jugador, w, h, solidos = self._jugador_en_suelo()
        x0 = jugador.x
        jugador.actualizar_con_gravedad({"q"}, limites=(w, h), obstaculos=solidos)
        self.assertTrue(jugador.escudo_activo)

        # Invulnerable y quieto (no se mueve ni ataca) mientras dura
        self.assertFalse(jugador.recibir_dano(1))
        self.assertEqual(jugador.medios_corazones, Jugador.MAX_MEDIOS_CORAZONES)
        for _ in range(Jugador.DURACION_ESCUDO_TICKS - 1):
            jugador.actualizar_con_gravedad({"d", "click_izq"}, limites=(w, h), obstaculos=solidos)
            self.assertAlmostEqual(jugador.x, x0)
            self.assertEqual(jugador.atacando_ticks, 0)
        self.assertTrue(jugador.escudo_activo)  # frame 120 de 120 aún protegido
        jugador.actualizar_con_gravedad(set(), limites=(w, h), obstaculos=solidos)
        self.assertFalse(jugador.escudo_activo)
        self.assertEqual(jugador.cooldown_escudo_ticks, Jugador.COOLDOWN_ESCUDO_TICKS)

        # Durante el cooldown Q no lo reactiva
        jugador.actualizar_con_gravedad(set(), limites=(w, h), obstaculos=solidos)
        jugador.actualizar_con_gravedad({"q"}, limites=(w, h), obstaculos=solidos)
        self.assertFalse(jugador.escudo_activo)

        for _ in range(Jugador.COOLDOWN_ESCUDO_TICKS):
            jugador.actualizar_con_gravedad(set(), limites=(w, h), obstaculos=solidos)
        jugador.actualizar_con_gravedad({"q"}, limites=(w, h), obstaculos=solidos)
        self.assertTrue(jugador.escudo_activo)

    def test_cohete_explota_contra_el_escudo(self):
        jugador, w, h, solidos = self._jugador_en_suelo()
        jugador.actualizar_con_gravedad({"q"}, limites=(w, h), obstaculos=solidos)
        cx, cy = jugador.obtener_centro_escudo()
        cohete = Proyectil(x=cx - Jugador.RADIO_ESCUDO - 12.0, y=cy, vx=6.0, vy=0.0, radio=10)
        restantes, _, murio = actualizar_proyectiles(
            [cohete], jugador, (1000.0, 484.0, 56.0, 76.0), w, h
        )
        self.assertEqual(restantes, [])
        self.assertFalse(murio)
        self.assertEqual(len(jugador.explosiones_escudo), 1)
        self.assertEqual(jugador.medios_corazones, Jugador.MAX_MEDIOS_CORAZONES)


class BoomerangTests(unittest.TestCase):
    def test_animacion_paralisis_rango_quinto_regreso_y_dano_reducido(self):
        w, h = 1240, 600
        solidos = DificultadNormal().obtener_obstaculos_solidos(w, h)
        jugador = Jugador(_crear_personaje_dummy(), velocidad=6.0)
        jugador.configurar_modo_combate(spawn_x=150.0, spawn_y=518.0)
        jugador.actualizar_con_gravedad(set(), limites=(w, h), obstaculos=solidos)

        x_inicial = jugador.x
        jugador.actualizar_con_gravedad({"click_der"}, limites=(w, h), obstaculos=solidos)
        self.assertTrue(jugador.esta_paralizado)
        self.assertIsNone(jugador.boomerang)

        for _ in range(Jugador.DURACION_LANZAMIENTO_BOOMERANG - 1):
            jugador.actualizar_con_gravedad({"d", "click_izq"}, limites=(w, h), obstaculos=solidos)
            self.assertAlmostEqual(jugador.x, x_inicial)
            self.assertEqual(jugador.atacando_ticks, 0)

        jugador.actualizar_con_gravedad({"d"}, limites=(w, h), obstaculos=solidos)
        self.assertFalse(jugador.esta_paralizado)
        self.assertIsNotNone(jugador.boomerang)
        self.assertAlmostEqual(jugador.boomerang.rango_maximo, w / 5.0)

        jugador.actualizar_con_gravedad({"d", "click_izq"}, limites=(w, h), obstaculos=solidos)
        self.assertGreater(jugador.x, x_inicial)
        self.assertGreater(jugador.atacando_ticks, 0)

        max_x_alcanzado = jugador.boomerang.x
        origen_x = jugador.boomerang.x_origen
        for _ in range(120):
            if jugador.boomerang is None:
                break
            max_x_alcanzado = max(max_x_alcanzado, jugador.boomerang.x)
            jugador.actualizar_con_gravedad(set(), limites=(w, h), obstaculos=solidos)
            jugador.actualizar_boomerang(None)

        self.assertLessEqual(max_x_alcanzado - origen_x, (w / 5.0) + 15.0)
        self.assertIsNone(jugador.boomerang)

    def test_boomerang_hace_menos_dano_que_espada_y_no_toca_proyectiles(self):
        jefe = JefeNormal(w_arena=1240, h_arena=600, rng=random.Random(42), activar_escudo_inicial=False)
        jefe.ticks_prox_abanico = 999
        jefe.ticks_prox_rayo = 999
        jefe.ticks_prox_teleport = 999

        jugador = Jugador(_crear_personaje_dummy(), velocidad=6.0)
        jugador.configurar_modo_combate(spawn_x=jefe.x - 160.0, spawn_y=jefe.y)

        proyectil = Proyectil(x=jefe.x - 80.0, y=jefe.y + 30.0, vx=0.0, vy=0.0, radio=11, devolvible=True)
        jefe.proyectiles = [proyectil]

        jugador.actualizar_con_gravedad({"click_der"})
        for _ in range(Jugador.DURACION_LANZAMIENTO_BOOMERANG):
            jugador.actualizar_con_gravedad(set())
        for _ in range(60):
            jugador.actualizar_con_gravedad(set())
            jefe.actualizar_tick(jugador)

        self.assertEqual(jefe.vida, JefeNormal.VIDA_MAX_TOTAL - 1)
        self.assertEqual(len(jefe.proyectiles), 1)
        self.assertFalse(jefe.proyectiles[0].devuelto)


class EscudoOlaRayosYJefeNormalTests(unittest.TestCase):
    def test_escudo_10s_cada_25_por_ciento_bloquea_todo_dano(self):
        escudo = EscudoInvulnerabilidad(32, duracion_ticks=600)
        self.assertEqual(escudo.verificar_activacion(32), 1.0)
        self.assertTrue(escudo.activo)
        self.assertEqual(escudo.ticks_restantes, 600)

        for _ in range(600):
            escudo.actualizar()
        self.assertFalse(escudo.activo)

        self.assertEqual(escudo.verificar_activacion(24), 0.75)
        for _ in range(600):
            escudo.actualizar()
        self.assertEqual(escudo.verificar_activacion(16), 0.50)
        for _ in range(600):
            escudo.actualizar()
        self.assertEqual(escudo.verificar_activacion(8), 0.25)

    def test_ola_rayos_cielo_bloqueada_por_plataformas_cubre_al_jugador(self):
        plataformas = [(400.0, 420.0, 165.0, 16.0)]
        segmentos = calcular_segmentos_rayo_cielo(440.0, 56.0, 30.0, 560.0, plataformas)
        self.assertEqual(len(segmentos), 1)
        sx, sy, sw, sh, bloqueado = segmentos[0]
        self.assertTrue(bloqueado)
        self.assertAlmostEqual(sy + sh, 420.0)

        # Jugador cubierto justo debajo de la plataforma en el suelo (y=518..560) NO recibe daño
        jugador_cubierto = Jugador(velocidad=6.0)
        jugador_cubierto.configurar_modo_combate(spawn_x=450.0, spawn_y=518.0)
        rayos = [RayoCielo(x=440.0, ancho=56.0, retraso=0, ticks_aviso=0, ticks_activo=5)]
        actualizar_rayos_cielo(rayos, jugador_cubierto, plataformas, y_techo=30.0, suelo_y=560.0)
        self.assertEqual(jugador_cubierto.medios_corazones, 10)

        # Jugador descubierto en otra columna (x=200) SÍ recibe daño
        jugador_expuesto = Jugador(velocidad=6.0)
        jugador_expuesto.configurar_modo_combate(spawn_x=200.0, spawn_y=518.0)
        rayos_exp = [RayoCielo(x=190.0, ancho=56.0, retraso=0, ticks_aviso=0, ticks_activo=5)]
        actualizar_rayos_cielo(rayos_exp, jugador_expuesto, plataformas, y_techo=30.0, suelo_y=560.0)
        self.assertEqual(jugador_expuesto.medios_corazones, 9)

    def test_jefe_normal_arranca_con_escudo_y_ola_sin_proyectiles_y_bloquea_dano(self):
        jefe = JefeNormal(w_arena=1240, h_arena=600, rng=random.Random(10))
        self.assertEqual(jefe.vida, 32)
        self.assertTrue(jefe.escudo.activo)
        self.assertEqual(jefe.escudo.ticks_restantes, 600)
        self.assertGreater(len(jefe.rayos_cielo), 0)

        jugador = Jugador(_crear_personaje_dummy(), velocidad=6.0)
        jugador.configurar_modo_combate(spawn_x=jefe.x - 30.0, spawn_y=jefe.y)

        # Pegar durante el escudo no hace daño ni reduce los 10s, y el jefe no lanza proyectiles
        jugador.actualizar_con_gravedad({"click_izq"})
        jefe.actualizar_tick(jugador)
        self.assertEqual(jefe.vida, 32)
        self.assertEqual(jefe.escudo.ticks_restantes, 599)
        self.assertEqual(len(jefe.proyectiles), 0)

        for _ in range(180):
            jugador.invulnerable_ticks = 10
            jefe.actualizar_tick(jugador)
        self.assertEqual(len(jefe.proyectiles), 0)
        self.assertEqual(len(jefe.rayos), 0)

    def test_fase_2_al_perder_toda_la_vida_de_fase_1_luego_dialogo_instakill(self):
        jefe = JefeNormal(w_arena=1240, h_arena=600, rng=random.Random(3), activar_escudo_inicial=False)
        jugador = Jugador(velocidad=6.0)
        jugador.configurar_modo_combate(spawn_x=jefe.x - 30.0, spawn_y=jefe.y)

        # A 50% de vida (16 HP) sigue en FASE_1; recién al perder toda la barra actual (32 -> 0) pasa a FASE_2
        jefe._aplicar_dano_al_jefe(16, jugador)
        self.assertEqual(jefe.vida, 16)
        self.assertEqual(jefe.fase, "FASE_1")
        jefe.escudo.ticks_restantes = 0

        jefe._aplicar_dano_al_jefe(16, jugador)
        self.assertEqual(jefe.fase, "FASE_2")
        self.assertEqual(jefe.vida, JefeNormal.VIDA_MAX_TOTAL)
        self.assertTrue(jefe.escudo.activo)
        self.assertGreater(len(jefe.rayos_cielo), 0)

        # Agotar los 10s del escudo inicial de Fase 2
        for _ in range(601):
            jugador.invulnerable_ticks = 10
            jefe.actualizar_tick(jugador)
        self.assertFalse(jefe.escudo.activo)

        # Sin escudo en Fase 2 lanza proyectiles más rápidos, rayos horizontales y ondas
        vio_proyectil = False
        vio_rayo = False
        vio_onda = False
        for _ in range(220):
            jugador.invulnerable_ticks = 10
            jefe.actualizar_tick(jugador)
            vio_proyectil = vio_proyectil or len(jefe.proyectiles) > 0
            vio_rayo = vio_rayo or len(jefe.rayos) > 0
            vio_onda = vio_onda or len(jefe.ondas) > 0

        self.assertTrue(vio_proyectil)
        self.assertTrue(vio_rayo)
        self.assertTrue(vio_onda)

        # Al vaciar toda la segunda barra en Fase 2 pasa al diálogo [SI]/[NO] y luego Instakill
        jefe.escudo.ticks_restantes = 0
        jefe.vida = 2
        jefe.cayendo_con_onda = False
        jugador.x = jefe.x - 28.0
        jugador.y = jefe.y
        jugador.actualizar_con_gravedad({"click_izq"})
        jefe.actualizar_tick(jugador)
        self.assertEqual(jefe.fase, "DIALOGO_INTERFASE")

        for _ in range(Jugador.COOLDOWN_ATAQUE_FRAMES + 1):
            jugador.actualizar_con_gravedad(set())
        jugador.x = float(jefe.opcion_si["x"] - 20)
        jugador.y = float(jefe.opcion_si["y"])
        jugador.actualizar_con_gravedad({"click_izq"})

        muertes = []
        jefe.actualizar_tick(jugador, callback_registrar_muerte=lambda: muertes.append(1))
        self.assertEqual(jefe.fase, "FASE_2_TRANSFORMACION")

        for _ in range(120):
            jefe.actualizar_tick(jugador, callback_registrar_muerte=lambda: muertes.append(1))
        self.assertEqual(jefe.fase, "PANTALLA_INSTAKILL")
        self.assertEqual(len(muertes), 1)

    def test_rayo_bajo_esquivable_agachado_y_derrota_con_eleccion(self):
        muertes = [0]

        def reg_muerte():
            muertes[0] += 1
            return muertes[0]

        motor = MotorTiempoReal(
            base_path=".",
            obtener_muertes_fn=lambda: muertes[0],
            registrar_muerte_fn=reg_muerte,
        )
        motor.avanzar_tick()
        boton_normal = motor.estado.estado_selector["botones"]["normal"]
        motor.jugador.x = float(boton_normal["px"] + 2)
        motor.jugador.y = float(boton_normal["py"] + 2)
        motor.avanzar_tick(tecla_puntual="d")
        self.assertEqual(motor.estado.modo_actual, "normal")

        jefe = motor.estado.jefe
        motor.jugador.actualizar_con_gravedad(
            {"s"}, limites=(1240, 600), obstaculos=DificultadNormal().obtener_obstaculos_solidos(1240, 600)
        )
        jefe.rayos = [RayoHorizontal(y=512.0, alto=22.0, ticks_aviso=0, ticks_activo=2)]
        jefe.actualizar_tick(motor.jugador)
        self.assertEqual(motor.jugador.medios_corazones, 10)

        motor.jugador.medios_corazones = 1
        motor.jugador.invulnerable_ticks = 0
        jefe.ondas = [OndaSuelo(x=motor.jugador.x, y=motor.jugador.y + 10.0, vx=0.0)]
        motor.avanzar_tick()
        self.assertEqual(jefe.fase, "DERROTA")
        self.assertEqual(muertes[0], 1)

        motor.avanzar_tick(tecla_puntual="r")
        self.assertEqual(motor.estado.modo_actual, "normal")
        self.assertEqual(motor.estado.jefe.fase, "FASE_1")
        self.assertEqual(motor.estado.jefe.vida, JefeNormal.VIDA_MAX_TOTAL)
        self.assertEqual(motor.jugador.medios_corazones, 10)

        motor.estado.jefe.fase = "DERROTA"
        motor.avanzar_tick(tecla_puntual="enter")
        self.assertEqual(motor.estado.modo_actual, "selector")


class MotorTiempoRealIntegracionTests(unittest.TestCase):
    def test_motor_con_callbacks_inyectados_ciclo_completo(self):
        muertes = [3]

        motor = MotorTiempoReal(
            base_path=".",
            obtener_muertes_fn=lambda: muertes[0],
            registrar_muerte_fn=lambda: muertes[0],
        )

        frame_selector = motor.ejecutar_tick_y_renderizar(tecla_puntual="d")
        self.assertIsNotNone(frame_selector)
        self.assertTrue(frame_selector.startswith(b"\xff\xd8"))
        self.assertEqual(motor.estado.modo_actual, "selector")
        self.assertEqual(motor.jugador.MAX_MEDIOS_CORAZONES, 10)

        for modo in ("tutorial", "facil", "normal", "dificil"):
            boton = motor.estado.estado_selector["botones"][modo]
            motor.jugador.x = float(boton["px"] + 2)
            motor.jugador.y = float(boton["py"] + 2)
            motor.avanzar_tick(tecla_puntual="d")
            self.assertEqual(motor.estado.modo_actual, modo)

            frame_modo = motor.ejecutar_tick_y_renderizar()
            self.assertIsNotNone(frame_modo)
            self.assertTrue(frame_modo.startswith(b"\xff\xd8"))

            motor.avanzar_tick(tecla_puntual="enter")
            self.assertEqual(motor.estado.modo_actual, "selector")

    def test_limpieza_ui_hud_y_cinco_corazones(self):
        from pathlib import Path

        base_repo = Path(__file__).resolve().parent.parent
        self.assertFalse((base_repo / "backend" / "templates" / "seleccion_personaje.html").exists())

        tablero_html = (base_repo / "backend" / "templates" / "tablero.html").read_text(encoding="utf-8")
        self.assertNotIn("60 FPS", tablero_html)
        self.assertNotIn("btn-reiniciar", tablero_html)
        self.assertNotIn("personaje_seleccionado", tablero_html)
        self.assertEqual(DificultadNormal().titulo_hud(7), "MUERTES: 7")
        self.assertEqual(Jugador.MAX_MEDIOS_CORAZONES, 10)


class SpritesPixelArtYPlataformasDestructiblesTests(unittest.TestCase):
    def test_animaciones_idle_caballero_y_jefe_mantienen_dimensiones_y_cambian_frames(self):
        import numpy as np

        frames_idle_pj = [SpriteCaballero.obtener_pose(f"idle_{i}")[0] for i in range(1, 5)]
        for sp in frames_idle_pj:
            self.assertEqual(sp.shape, (SpriteCaballero.ALTO_VISUAL_PIE, SpriteCaballero.ANCHO_VISUAL, 3))
        self.assertFalse(np.array_equal(frames_idle_pj[0], frames_idle_pj[1]))
        self.assertFalse(np.array_equal(frames_idle_pj[1], frames_idle_pj[2]))

        sp_c1, _ = SpriteCaballero.obtener_pose("crouch_1")
        sp_c2, _ = SpriteCaballero.obtener_pose("crouch_2")
        self.assertEqual(sp_c1.shape, (SpriteCaballero.ALTO_VISUAL_AGACHADO, SpriteCaballero.ANCHO_VISUAL, 3))
        self.assertFalse(np.array_equal(sp_c1, sp_c2))

        sp_w1, _ = SpriteCaballero.obtener_pose("wall_slide_1")
        sp_w2, _ = SpriteCaballero.obtener_pose("wall_slide_2")
        self.assertEqual(sp_w1.shape, (SpriteCaballero.ALTO_VISUAL_PIE, SpriteCaballero.ANCHO_VISUAL, 3))
        self.assertFalse(np.array_equal(sp_w1, sp_w2))

        jugador = Jugador(velocidad=6.0)
        jugador.configurar_modo_combate(120.0, 518.0)
        self.assertEqual(jugador.obtener_hitbox(), (120.0, 518.0, 28.0, 42.0))
        jugador.en_suelo = True
        poses_vistas = set()
        for t in range(48):
            jugador.ticks_animacion = t
            poses_vistas.add(jugador._seleccionar_pose_actual())
        self.assertEqual(poses_vistas, {"idle_1", "idle_2", "idle_3", "idle_4"})

        for paleta in ("fase_1", "fase_2", "coloso"):
            frames_jefe = [SpriteJefe.obtener_pose(f"idle_{i}", nombre_paleta=paleta)[0] for i in range(1, 5)]
            for sp_j in frames_jefe:
                self.assertEqual(sp_j.shape, (76, 56, 3))
            self.assertFalse(np.array_equal(frames_jefe[0], frames_jefe[1]))
            self.assertFalse(np.array_equal(frames_jefe[1], frames_jefe[2]))

        for attr, grid in vars(SpriteCaballero).items():
            if attr.startswith("GRID_"):
                cols_esp = 16 if attr.startswith("GRID_TOP_DOWN") else 24
                self.assertTrue(all(len(fila) == cols_esp for fila in grid), attr)
        for attr, grid in vars(SpriteJefe).items():
            if attr.startswith("GRID_"):
                self.assertEqual(len(grid), 38, attr)
                self.assertTrue(all(len(fila) == 28 for fila in grid), attr)

    def test_cohete_explota_y_rompe_pedacito_en_muro_creado(self):
        w, h = 1240, 600
        gm = GestorMurosTacticos(w, h, rng=random.Random(15))
        gm.pausa_activa = True
        muro = gm.colocar_muro_directo(450.0, 420.0, 40.0, 0.0, "horizontal")
        gm.pausa_activa = False
        self.assertIsNotNone(muro)

        jugador = Jugador(velocidad=6.0)
        jugador.configurar_modo_combate(90.0, 518.0)
        boss_rect = (1000.0, 484.0, 56.0, 76.0)

        # Lanzar un cohete directo al centro del muro creado por el jugador
        cohete = Proyectil(x=muro.x + muro.ancho * 0.5, y=muro.y - 4.0, vx=0.0, vy=6.0, radio=10)
        restantes, _, murio = actualizar_proyectiles(
            [cohete],
            jugador,
            boss_rect,
            w,
            h,
            gestor_muros=gm,
        )
        self.assertFalse(murio)
        self.assertEqual(len(restantes), 0)
        self.assertEqual(len(gm.explosiones), 1)
        self.assertGreater(len(gm.particulas), 0)

        rotas = int((~muro.celdas_activas).sum())
        total = muro.filas * muro.cols
        self.assertGreater(rotas, 0)
        self.assertLess(rotas, total // 4)
        # Un solo impacto de cohete rompe un pedacito pero no divide el muro entero
        self.assertEqual(len(gm.obtener_obstaculos_solidos()), 1)

    def test_cohetes_estela_humo_vs_roja_fase_2_y_parry_direccional(self):
        w, h = 1240, 600
        jugador = Jugador(velocidad=6.0)
        jugador.configurar_modo_combate(300.0, 518.0)
        jugador.en_suelo = True
        # Jefe arriba a la derecha (lejos de la horizontal del suelo)
        boss_arriba = (1050.0, 140.0, 56.0, 76.0)

        cohete_normal = Proyectil(x=600.0, y=300.0, vx=-5.8, vy=0.0, es_especial_fase_2=False)
        cohete_rapido_f2 = Proyectil(
            x=600.0, y=240.0, vx=-6.9, vy=0.0, es_especial_fase_2=True, ya_cambio_direccion=True
        )
        activos = [cohete_normal, cohete_rapido_f2]
        for _ in range(4):
            activos, _, _ = actualizar_proyectiles(activos, jugador, boss_arriba, w, h)

        self.assertGreater(len(cohete_normal.estela), 0)
        self.assertTrue(all(p["tipo"] == "humo" for p in cohete_normal.estela))

        self.assertGreater(len(cohete_rapido_f2.estela), 0)
        self.assertTrue(all(p["tipo"] in ("roja", "roja_chispa") for p in cohete_rapido_f2.estela))

        # 1) Parry mirando a la DERECHA: sale horizontalmente a la derecha (vy == 0), NO apunta al jefe de arriba
        jugador.mirando_derecha = True
        jugador.atacando_ticks = 8
        c_der = Proyectil(x=jugador.x + jugador.ancho + 10.0, y=535.0, vx=-5.8, vy=1.5)
        res_der, _, _ = actualizar_proyectiles([c_der], jugador, boss_arriba, w, h, vel_retorno=11.5)
        self.assertTrue(res_der[0].devuelto)
        self.assertAlmostEqual(res_der[0].vx, 11.5)
        self.assertAlmostEqual(res_der[0].vy, 0.0)

        # 2) Parry mirando a la IZQUIERDA: sale horizontalmente a la izquierda (vx == -11.5, vy == 0)
        jugador.mirando_derecha = False
        c_izq = Proyectil(x=jugador.x - 10.0, y=535.0, vx=5.8, vy=-1.0)
        res_izq, _, _ = actualizar_proyectiles([c_izq], jugador, boss_arriba, w, h, vel_retorno=11.5)
        self.assertTrue(res_izq[0].devuelto)
        self.assertAlmostEqual(res_izq[0].vx, -11.5)
        self.assertAlmostEqual(res_izq[0].vy, 0.0)

        # 3) Parry cayendo en picado (S + Click Izq en el aire): el cohete sale disparado hacia ABAJO
        jugador.en_suelo = False
        jugador.y = 320.0
        jugador.atacando_ticks = 0
        jugador.atacando_abajo = True
        c_abajo = Proyectil(x=jugador.x + 12.0, y=jugador.y + jugador.alto + 8.0, vx=-5.8, vy=0.0)
        res_abajo, _, _ = actualizar_proyectiles([c_abajo], jugador, boss_arriba, w, h, vel_retorno=11.5)
        self.assertTrue(res_abajo[0].devuelto)
        self.assertAlmostEqual(res_abajo[0].vx, 0.0)
        self.assertAlmostEqual(res_abajo[0].vy, 11.5)

    def test_laser_abre_agujero_y_divide_segmentos_solidos_en_muros_creados(self):
        w, h = 1240, 600
        solidos = DificultadNormal().obtener_obstaculos_solidos(w, h)
        gm = GestorMurosTacticos(w, h, rng=random.Random(7))
        gm.pausa_activa = True
        m_horiz = gm.colocar_muro_directo(420.0, 440.0, 30.0, 0.0, "horizontal")
        m_lat = gm.colocar_muro_directo(700.0, 340.0, 0.0, -30.0, "lateral")
        gm.pausa_activa = False

        jugador = Jugador(velocidad=6.0)
        jugador.configurar_modo_combate(90.0, 518.0)
        jugador.invulnerable_ticks = 40

        # 1) Rayo horizontal que cruza tanto el muro horizontal como el lateral les abre un agujero central
        # Para que cruce ambos, alineamos un rayo horizontal a la altura de m_horiz (que también cruza o probamos cada uno)
        rayos_h1 = [RayoHorizontal(y=m_horiz.y - 2.0, alto=20.0, ticks_aviso=0, ticks_activo=4)]
        actualizar_rayos(rayos_h1, jugador, w, gestor_muros=gm)
        self.assertEqual(len(m_horiz.obtener_segmentos_solidos()), 2)

        # El caballero colocado sobre el agujero central de m_horiz cae limpiamente por el hueco
        hueco_x = m_horiz.x + m_horiz.ancho * 0.5 - jugador.ancho * 0.5
        jugador_en_hueco = Jugador(velocidad=6.0)
        jugador_en_hueco.configurar_modo_combate(hueco_x, m_horiz.y - jugador.ALTO_DE_PIE)
        for _ in range(10):
            jugador_en_hueco.actualizar_con_gravedad(
                set(),
                limites=(w, h),
                obstaculos=solidos + gm.obtener_obstaculos_solidos(),
            )
        self.assertGreater(jugador_en_hueco.y + jugador_en_hueco.alto, m_horiz.y + 8.0)

        # 2) Rayo horizontal a mitad del muro lateral vertical lo parte en tramo superior e inferior
        rayos_h2 = [RayoHorizontal(y=m_lat.y + 45.0, alto=22.0, ticks_aviso=0, ticks_activo=4)]
        actualizar_rayos(rayos_h2, jugador, w, gestor_muros=gm)
        self.assertEqual(len(m_lat.obtener_segmentos_solidos()), 2)

        # 3) Rayo del cielo sobre otro muro horizontal: protege al inicio y tras quemarlo abre agujero
        gm.pausa_activa = True
        m_techo = gm.colocar_muro_directo(920.0, 380.0, 25.0, 0.0, "horizontal")
        gm.pausa_activa = False
        hx_cielo = m_techo.x + m_techo.ancho * 0.5 - 22.0
        rayos_cielo = [RayoCielo(x=hx_cielo, ancho=44.0, retraso=0, ticks_aviso=0, ticks_activo=24)]
        jugador_bajo = Jugador(velocidad=6.0)
        jugador_bajo.configurar_modo_combate(m_techo.x + m_techo.ancho * 0.5 - 14.0, 518.0)

        actualizar_rayos_cielo(
            rayos_cielo,
            jugador_bajo,
            gm.obtener_obstaculos_solidos(),
            y_techo=30.0,
            suelo_y=560.0,
            gestor_muros=gm,
        )
        self.assertEqual(jugador_bajo.medios_corazones, 10)

        jugador_bajo.invulnerable_ticks = 50
        for _ in range(22):
            rayos_cielo[0].ticks_activo = 10
            actualizar_rayos_cielo(
                rayos_cielo,
                jugador_bajo,
                gm.obtener_obstaculos_solidos(),
                y_techo=30.0,
                suelo_y=560.0,
                gestor_muros=gm,
            )
        self.assertEqual(len(m_techo.obtener_segmentos_solidos()), 2)

    def test_pegarse_a_pared_deslizamiento_quieto_y_sin_dano_caida(self):
        w, h = 1240, 600
        solidos = DificultadNormal().obtener_obstaculos_solidos(w, h)
        jugador = Jugador(velocidad=6.0)
        jugador.configurar_modo_combate(spawn_x=42.0, spawn_y=180.0)

        # Choca en el aire contra la pared izquierda (x=30) y se adhiere automáticamente
        for _ in range(4):
            jugador.actualizar_con_gravedad({"a"}, limites=(w, h), obstaculos=solidos)
        self.assertAlmostEqual(jugador.x, 30.0)
        self.assertEqual(jugador.en_pared, -1)
        self.assertTrue(jugador.deslizando_en_pared)
        self.assertTrue(jugador.mirando_derecha)

        # Si se queda quieto (sin pulsar teclas), sigue adherido y cae deslizándose lento
        y_antes = jugador.y
        for _ in range(25):
            jugador.actualizar_con_gravedad(set(), limites=(w, h), obstaculos=solidos)
            self.assertEqual(jugador.en_pared, -1)
            self.assertLessEqual(jugador.vy, Jugador.VEL_DESLIZAMIENTO_PARED + 1e-6)
            self.assertIn(jugador._seleccionar_pose_actual(), ("wall_slide_1", "wall_slide_2"))
        self.assertGreater(jugador.y, y_antes + 15.0)
        self.assertGreater(len(jugador.particulas_pared), 0)

        # Cae hasta el suelo desde gran altura (incluso soltándose con S): 0 daño por caída
        for _ in range(90):
            jugador.actualizar_con_gravedad({"s"}, limites=(w, h), obstaculos=solidos)
            if jugador.en_suelo:
                break
        self.assertTrue(jugador.en_suelo)
        self.assertEqual(jugador.en_pared, 0)
        self.assertEqual(jugador.medios_corazones, Jugador.MAX_MEDIOS_CORAZONES)

    def test_wall_jump_encadenado_misma_pared_y_entre_dos_paredes(self):
        w, h = 1240, 600
        solidos = DificultadNormal().obtener_obstaculos_solidos(w, h)
        jugador = Jugador(velocidad=6.0)
        jugador.configurar_modo_combate(spawn_x=34.0, spawn_y=450.0)

        # 1) Encadenar saltos trepando por la MISMA pared izquierda
        jugador.actualizar_con_gravedad({"a"}, limites=(w, h), obstaculos=solidos)
        self.assertEqual(jugador.en_pared, -1)
        y_inicio = jugador.y

        for _ in range(2):
            y_prev = jugador.y
            # Impulso diagonal hacia afuera + arriba al pulsar W en la pared
            jugador.actualizar_con_gravedad({"w"}, limites=(w, h), obstaculos=solidos)
            self.assertEqual(jugador.en_pared, 0)
            self.assertGreater(jugador.vx, 5.0)
            self.assertLess(jugador.vy, -10.0)

            # Soltar W un frame y volver con 'a' hacia la misma pared para re-engancharse más arriba
            reenganchado = False
            for _ in range(28):
                jugador.actualizar_con_gravedad({"a"}, limites=(w, h), obstaculos=solidos)
                if jugador.en_pared == -1:
                    reenganchado = True
                    break
            self.assertTrue(reenganchado)
            self.assertLess(jugador.y, y_prev - 45.0)

        self.assertLess(jugador.y, y_inicio - 100.0)

        # 2) Saltar ENTRE dos paredes verticales enfrentadas (compatible con futuras paredes dinámicas)
        muros_corredor = solidos + [
            (280, 100, 20, 460),   # Cara derecha en x = 300
            (420, 100, 20, 460),   # Cara izquierda en x = 420 (hueco de 120 px)
        ]
        jumper = Jugador(velocidad=6.0)
        jumper.configurar_modo_combate(spawn_x=302.0, spawn_y=430.0)
        jumper.actualizar_con_gravedad({"a"}, limites=(w, h), obstaculos=muros_corredor)
        self.assertEqual(jumper.en_pared, -1)
        self.assertAlmostEqual(jumper.x, 300.0)

        # Salta desde el muro izquierdo (x=300) hacia el muro derecho (x=420) y se pega automáticamente
        jumper.actualizar_con_gravedad({"w"}, limites=(w, h), obstaculos=muros_corredor)
        toco_muro_opuesto = False
        for _ in range(30):
            jumper.actualizar_con_gravedad({"d"}, limites=(w, h), obstaculos=muros_corredor)
            if jumper.en_pared == 1:
                toco_muro_opuesto = True
                break
        self.assertTrue(toco_muro_opuesto)
        self.assertAlmostEqual(jumper.x + jumper.ancho, 420.0)
        self.assertLess(jumper.y, 430.0)

        # Rebota de vuelta al muro izquierdo aún más arriba
        y_muro_der = jumper.y
        jumper.actualizar_con_gravedad({"w"}, limites=(w, h), obstaculos=muros_corredor)
        volvio_muro_izq = False
        for _ in range(30):
            jumper.actualizar_con_gravedad({"a"}, limites=(w, h), obstaculos=muros_corredor)
            if jumper.en_pared == -1:
                volvio_muro_izq = True
                break
        self.assertTrue(volvio_muro_izq)
        self.assertAlmostEqual(jumper.x, 300.0)
        self.assertLess(jumper.y, y_muro_der)


class MecanicaETiempoYMurosTests(unittest.TestCase):
    def _iniciar_motor_en_normal(self):
        motor = MotorTiempoReal(
            base_path=".",
            obtener_muertes_fn=lambda: 0,
            registrar_muerte_fn=lambda: 1,
        )
        motor.avanzar_tick()
        boton_normal = motor.estado.estado_selector["botones"]["normal"]
        motor.jugador.x = float(boton_normal["px"] + 2)
        motor.jugador.y = float(boton_normal["py"] + 2)
        motor.avanzar_tick(tecla_puntual="d")
        self.assertEqual(motor.estado.modo_actual, "normal")
        return motor

    def test_mantener_e_plazo_10_segundos_y_cooldown_3_segundos(self):
        motor = self._iniciar_motor_en_normal()
        gm = motor.estado.gestor_muros
        jefe = motor.estado.jefe
        self.assertFalse(gm.pausa_activa)
        self.assertEqual(gm.cooldown_ticks, 0)
        self.assertEqual(GestorMurosTacticos.COOLDOWN_E_TICKS, 180)
        self.assertEqual(GestorMurosTacticos.MAX_PAUSA_TICKS, 600)

        # Mantener presionada E congela el mundo
        motor.actualizar_input("e", "down")
        motor.avanzar_tick()
        self.assertTrue(gm.pausa_activa)

        x_pj_0, y_pj_0 = motor.jugador.x, motor.jugador.y
        ticks_jefe_0 = jefe.ticks
        rayos_retraso_0 = [r.retraso for r in jefe.rayos_cielo]

        for _ in range(20):
            frame = motor.ejecutar_tick_y_renderizar()
            self.assertIsNotNone(frame)
        self.assertTrue(gm.pausa_activa)
        self.assertEqual((motor.jugador.x, motor.jugador.y), (x_pj_0, y_pj_0))
        self.assertEqual(jefe.ticks, ticks_jefe_0)
        self.assertEqual([r.retraso for r in jefe.rayos_cielo], rayos_retraso_0)

        # Al soltar E se reanuda el combate y arranca el cooldown de 3 segundos (180 ticks)
        motor.actualizar_input("e", "up")
        motor.avanzar_tick()
        self.assertFalse(gm.pausa_activa)
        self.assertEqual(gm.cooldown_ticks, 180)

        # Intentar mantener E durante los 3s de cooldown no congela
        motor.actualizar_input("e", "down")
        motor.avanzar_tick()
        self.assertFalse(gm.pausa_activa)
        motor.actualizar_input("e", "up")

        # Consumir los restantes ticks del cooldown de 3s
        while gm.cooldown_ticks > 0:
            motor.jugador.invulnerable_ticks = 10
            motor.avanzar_tick()
        self.assertEqual(gm.cooldown_ticks, 0)

        # Si mantiene E apretada sin soltar, dura exactamente 600 frames pausados (10.0s) y al siguiente se cierra sola
        motor.actualizar_input("e", "down")
        motor.avanzar_tick()
        self.assertTrue(gm.pausa_activa)
        for _ in range(598):
            motor.avanzar_tick()
        self.assertTrue(gm.pausa_activa)
        motor.avanzar_tick()
        self.assertFalse(gm.pausa_activa)
        self.assertEqual(gm.cooldown_ticks, 180)
        motor.actualizar_input("e", "up")

    def test_rotacion_arrastre_direccion_maximo_4_fifo_y_no_solapar_pj(self):
        motor = self._iniciar_motor_en_normal()
        gm = motor.estado.gestor_muros
        motor.actualizar_input("e", "down")
        motor.avanzar_tick()
        self.assertTrue(gm.pausa_activa)
        self.assertEqual(gm.orientacion_actual, "horizontal")

        # No permite colocar un muro encima de la hitbox actual del Caballero
        motor.actualizar_input("click_izq", "down", x=motor.jugador.x + 10, y=motor.jugador.y + 10)
        motor.actualizar_input("click_izq", "up", x=motor.jugador.x + 60, y=motor.jugador.y + 10)
        motor.avanzar_tick()
        self.assertEqual(len(gm.muros), 0)

        # Muro 1: Horizontal arrastrado hacia la derecha -> vx > 0
        motor.actualizar_input("click_izq", "down", x=360, y=410)
        motor.actualizar_input("click_izq", "up", x=470, y=410)
        motor.avanzar_tick()
        self.assertEqual(len(gm.muros), 1)
        m1 = gm.muros[0]
        self.assertEqual(m1.orientacion, "horizontal")
        self.assertGreater(m1.vx, 0.0)
        self.assertAlmostEqual(m1.vy, 0.0)

        # Rotar a Lateral con Click Derecho y arrastrar hacia arriba -> vy < 0
        motor.actualizar_input("click_der", "down", x=540, y=360)
        motor.avanzar_tick()
        self.assertEqual(gm.orientacion_actual, "lateral")

        motor.actualizar_input("click_izq", "down", x=540, y=360)
        motor.actualizar_input("click_izq", "up", x=540, y=240)
        motor.avanzar_tick()
        self.assertEqual(len(gm.muros), 2)
        m2 = gm.muros[1]
        self.assertEqual(m2.orientacion, "lateral")
        self.assertLess(m2.vy, 0.0)

        # Rotar de vuelta con tecla R (manteniendo E) y colocar Muro 3, Muro 4 y Muro 5 (reemplaza m1)
        motor.actualizar_input("r", "down")
        motor.avanzar_tick()
        motor.actualizar_input("r", "up")
        self.assertEqual(gm.orientacion_actual, "horizontal")

        motor.actualizar_input("click_izq", "down", x=680, y=300)
        motor.actualizar_input("click_izq", "up", x=600, y=300)
        motor.avanzar_tick()
        self.assertEqual(len(gm.muros), 3)
        m3 = gm.muros[2]

        motor.actualizar_input("click_izq", "down", x=820, y=250)
        motor.actualizar_input("click_izq", "up", x=820, y=340)
        motor.avanzar_tick()
        self.assertEqual(len(gm.muros), 4)
        m4 = gm.muros[3]

        motor.actualizar_input("click_izq", "down", x=920, y=210)
        motor.actualizar_input("click_izq", "up", x=860, y=210)
        motor.avanzar_tick()
        self.assertEqual(len(gm.muros), 4)
        self.assertNotIn(m1, gm.muros)
        self.assertEqual(gm.muros[0], m2)
        self.assertEqual(gm.muros[1], m3)
        self.assertEqual(gm.muros[2], m4)

        # Al soltar E, los muros se mueven según la dirección asignada
        x_m2_antes, y_m2_antes = m2.x, m2.y
        motor.actualizar_input("e", "up")
        motor.jugador.invulnerable_ticks = 10
        motor.avanzar_tick()
        self.assertAlmostEqual(m2.x, x_m2_antes)
        self.assertLess(m2.y, y_m2_antes)

    def test_muros_solidos_4_lados_wall_jump_en_muro_movil_y_bloqueo_ataques(self):
        w, h = 1240, 600
        solidos_base = DificultadNormal().obtener_obstaculos_solidos(w, h)
        gm = GestorMurosTacticos(w, h, rng=random.Random(11))

        # 1) Muro horizontal sólido por los 4 lados: bloquea salto desde ABAJO (no es one-way)
        gm.pausa_activa = True
        m_horiz = gm.colocar_muro_directo(300.0, 490.0, 40.0, 0.0, "horizontal")
        gm.pausa_activa = False
        self.assertIsNotNone(m_horiz)

        jugador = Jugador(velocidad=6.0)
        jugador.configurar_modo_combate(spawn_x=290.0, spawn_y=float(h - 40 - jugador.ALTO_DE_PIE))
        obs = solidos_base + gm.obtener_obstaculos_solidos()
        jugador.actualizar_con_gravedad(set(), limites=(w, h), obstaculos=obs)
        self.assertTrue(jugador.en_suelo)

        # Salta debajo del muro sólido horizontal (y=481..499): choca contra la cara inferior y no lo atraviesa
        jugador.actualizar_con_gravedad({"w"}, limites=(w, h), obstaculos=obs)
        min_y = jugador.y
        for _ in range(18):
            jugador.actualizar_con_gravedad(set(), limites=(w, h), obstaculos=obs)
            min_y = min(min_y, jugador.y)
        self.assertGreaterEqual(min_y, m_horiz.y + m_horiz.alto - 1e-4)

        # 2) Muro lateral móvil: permite adherirse en el aire, ser arrastrado y hacer wall-jump
        gm.limpiar_todo()
        gm.pausa_activa = True
        m_lat = gm.colocar_muro_directo(400.0, 360.0, 35.0, 0.0, "lateral")
        gm.pausa_activa = False
        self.assertGreater(m_lat.vx, 0.0)

        escalador = Jugador(velocidad=6.0)
        escalador.configurar_modo_combate(spawn_x=m_lat.x + m_lat.ancho + 1.0, spawn_y=340.0)
        escalador.actualizar_con_gravedad({"a"}, limites=(w, h), obstaculos=solidos_base + gm.obtener_obstaculos_solidos())
        self.assertEqual(escalador.en_pared, -1)

        # Mientras el muro lateral viaja hacia la derecha, arrastra al Caballero adherido con él
        x_antes = escalador.x
        for _ in range(6):
            gm.actualizar_tick(escalador, solidos_base)
            escalador.actualizar_con_gravedad(
                set(), limites=(w, h), obstaculos=solidos_base + gm.obtener_obstaculos_solidos()
            )
        self.assertGreater(escalador.x, x_antes + 5.0)
        self.assertEqual(escalador.en_pared, -1)

        # Wall-jump desde el muro lateral móvil
        escalador.actualizar_con_gravedad(
            {"w"}, limites=(w, h), obstaculos=solidos_base + gm.obtener_obstaculos_solidos()
        )
        self.assertEqual(escalador.en_pared, 0)
        self.assertGreater(escalador.vx, 5.0)
        self.assertLess(escalador.vy, -10.0)

        # 3) El muro táctico intercepta cohetes enemigos con una pequeña explosión antes de golpear al PJ
        explosiones_antes = len(gm.explosiones)
        cohete = Proyectil(x=m_lat.x - 6.0, y=m_lat.y + 40.0, vx=6.5, vy=0.0, radio=10)
        restantes, _, _ = actualizar_proyectiles(
            [cohete],
            escalador,
            (1000.0, 480.0, 56.0, 76.0),
            w,
            h,
            gestor_muros=gm,
        )
        self.assertEqual(len(restantes), 0)
        self.assertEqual(len(gm.explosiones), explosiones_antes + 1)

    def test_caida_espadazo_s_rebota_sin_escudo_y_atraviesa_con_escudo(self):
        w, h = 1240, 600
        solidos = DificultadNormal().obtener_obstaculos_solidos(w, h)

        # 1) Jefe CON escudo invulnerable: 0 daño y el Caballero sigue cayendo hacia abajo sin rebotar
        jefe_escudo = JefeNormal(w_arena=w, h_arena=h, rng=random.Random(5), activar_escudo_inicial=True)
        jefe_escudo.rayos_cielo.clear()
        self.assertTrue(jefe_escudo.escudo.activo)

        jugador_inv = Jugador(velocidad=6.0)
        jugador_inv.configurar_modo_combate(spawn_x=jefe_escudo.x + 14.0, spawn_y=jefe_escudo.y - 70.0)
        jugador_inv.actualizar_con_gravedad({"s", "click_izq"}, limites=(w, h), obstaculos=solidos)
        self.assertTrue(jugador_inv.atacando_abajo)
        self.assertEqual(jugador_inv._seleccionar_pose_actual(), "dive_attack")

        paso_a_traves = False
        for _ in range(12):
            jugador_inv.invulnerable_ticks = 20
            jugador_inv.actualizar_con_gravedad({"s"}, limites=(w, h), obstaculos=solidos)
            jefe_escudo.actualizar_tick(jugador_inv)
            if jugador_inv.y > jefe_escudo.y + 15.0:
                paso_a_traves = True
                self.assertGreater(jugador_inv.vy, 0.0)
                break

        self.assertTrue(paso_a_traves)
        self.assertEqual(jefe_escudo.vida, JefeNormal.VIDA_MAX_TOTAL)
        self.assertGreater(jefe_escudo.escudo.ticks_feedback_bloqueo, 0)

        # 2) Jefe SIN escudo (vulnerable): recibe daño y el Caballero REBOTA hacia arriba (pogo)
        jefe_vuln = JefeNormal(w_arena=w, h_arena=h, rng=random.Random(5), activar_escudo_inicial=False)
        jefe_vuln.ticks_prox_abanico = 999
        jefe_vuln.ticks_prox_rayo = 999
        jefe_vuln.ticks_prox_teleport = 999
        self.assertFalse(jefe_vuln.escudo.activo)

        jugador_pogo = Jugador(velocidad=6.0)
        jugador_pogo.configurar_modo_combate(spawn_x=jefe_vuln.x + 14.0, spawn_y=jefe_vuln.y - 60.0)
        jugador_pogo.actualizar_con_gravedad({"s", "click_izq"}, limites=(w, h), obstaculos=solidos)
        self.assertTrue(jugador_pogo.atacando_abajo)

        reboto = False
        for _ in range(10):
            jugador_pogo.actualizar_con_gravedad({"s"}, limites=(w, h), obstaculos=solidos)
            jefe_vuln.actualizar_tick(jugador_pogo)
            if jugador_pogo.vy < 0.0:
                reboto = True
                break

        self.assertTrue(reboto)
        self.assertFalse(jugador_pogo.atacando_abajo)
        self.assertAlmostEqual(jugador_pogo.vy, Jugador.IMPULSO_REBOTE_POGO)
        self.assertEqual(jefe_vuln.vida, JefeNormal.VIDA_MAX_TOTAL - JefeNormal.DANO_ESPADA)

    def test_modo_tutorial_interactivo_practica_pogo_escudo_y_muros(self):
        motor = MotorTiempoReal(
            base_path=".",
            obtener_muertes_fn=lambda: 0,
            registrar_muerte_fn=lambda: 1,
        )
        motor.avanzar_tick()
        self.assertIn("tutorial", motor.estado.estado_selector["botones"])
        btn_tut = motor.estado.estado_selector["botones"]["tutorial"]
        motor.jugador.x = float(btn_tut["px"] + 2)
        motor.jugador.y = float(btn_tut["py"] + 2)
        motor.avanzar_tick(tecla_puntual="s")
        self.assertEqual(motor.estado.modo_actual, "tutorial")

        frame = motor.ejecutar_tick_y_renderizar()
        self.assertIsNotNone(frame)
        self.assertTrue(frame.startswith(b"\xff\xd8"))

        # Probar rebote S + Click Izq sobre el Muñeco de práctica en el Tutorial
        tut = motor.estado.estado_tutorial
        vida_ini = tut["vida_muneco"]
        motor.jugador.x = 704.0
        motor.jugador.y = 420.0
        motor.jugador.en_suelo = False
        motor.actualizar_input("s", "down")
        motor.actualizar_input("click_izq", "down")
        for _ in range(6):
            motor.avanzar_tick()
            if motor.jugador.vy < 0.0:
                break
        motor.actualizar_input("s", "up")
        motor.actualizar_input("click_izq", "up")
        self.assertLess(tut["vida_muneco"], vida_ini)
        self.assertLess(motor.jugador.vy, 0.0)

        # Salir del tutorial con Enter regresa al Laberinto Selector
        motor.avanzar_tick(tecla_puntual="enter")
        self.assertEqual(motor.estado.modo_actual, "selector")
