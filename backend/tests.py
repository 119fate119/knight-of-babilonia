"""Tests unitarios de física, plataformas por alturas, tríos de flechas, escudos y motor 60 FPS."""

import math
import random
from types import SimpleNamespace
import unittest

from backend.generar_imagen.Imagen import Imagen
from backend.generar_imagen.Jugador import Jugador
from backend.generar_imagen.LaberintoSelector import LaberintoSelector
from backend.generar_imagen.MotorTiempoReal import MotorTiempoReal
from backend.generar_imagen.combate.ataques_arena import (
    OndaSuelo,
    RayoCielo,
    RayoHorizontal,
    actualizar_rayos_cielo,
    calcular_segmentos_rayo_cielo,
)
from backend.generar_imagen.combate.escudo import EscudoInvulnerabilidad
from backend.generar_imagen.combate.plataformas_dinamicas import GestorPlataformasDinamicas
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

        for _ in range(35):
            jugador.actualizar_con_gravedad({"d", "s"}, limites=(w, h), obstaculos=solidos, plataformas_atravesables=atravesables)
        self.assertTrue(jugador.agachado)
        self.assertGreater(jugador.x, 540.0)
        self.assertLess(jugador.x + jugador.ancho, 720.0)

        jugador.actualizar_con_gravedad({"w"}, limites=(w, h), obstaculos=solidos, plataformas_atravesables=atravesables)
        self.assertTrue(jugador.agachado)
        self.assertTrue(jugador.en_suelo)

        for _ in range(45):
            jugador.actualizar_con_gravedad({"d", "s"}, limites=(w, h), obstaculos=solidos, plataformas_atravesables=atravesables)
        self.assertGreater(jugador.x, 725.0)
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


class PlataformasNivelesTests(unittest.TestCase):
    def test_cuatro_niveles_horizontales_sin_giro_y_arrastre(self):
        w, h = 1240, 600
        solidos = DificultadNormal().obtener_obstaculos_solidos(w, h)
        gestor = GestorPlataformasDinamicas(w, h, rng=random.Random(9))
        self.assertEqual(len(gestor.plataformas_actuales), 4)

        alturas_iniciales = [p[1] for p in gestor.plataformas_actuales]
        self.assertEqual(len(set(alturas_iniciales)), 4)

        # Verificar separación vertical alcanzable (< 133 px) y movimiento puramente horizontal con rebote
        ys_ord = sorted(alturas_iniciales, reverse=True)
        self.assertLessEqual((h - 40) - ys_ord[0], 115.0)
        for i in range(len(ys_ord) - 1):
            self.assertLessEqual(ys_ord[i] - ys_ord[i + 1], 115.0)

        for _ in range(260):
            gestor.actualizar()
            for idx, (px, py, pw, ph) in enumerate(gestor.plataformas_actuales):
                self.assertAlmostEqual(py, alturas_iniciales[idx])
                self.assertAlmostEqual(gestor.ultimos_deltas[idx][1], 0.0)
                self.assertGreater(px, 30.0)
                self.assertLess(px + pw, w - 30.0)

        # Arrastre horizontal del jugador parado encima de la plataforma 0
        px0, py0, pw0, _ = gestor.plataformas_actuales[0]
        jugador = Jugador(_crear_personaje_dummy(), velocidad=6.0)
        jugador.configurar_modo_combate(spawn_x=px0 + pw0 / 2.0 - 14.0, spawn_y=py0 - jugador.ALTO_DE_PIE)
        jugador.actualizar_con_gravedad(
            set(),
            limites=(w, h),
            obstaculos=solidos,
            plataformas_atravesables=gestor.plataformas_actuales,
        )
        self.assertTrue(jugador.en_suelo)
        x_inicial = jugador.x

        for _ in range(25):
            gestor.actualizar()
            jugador.actualizar_con_gravedad(
                set(),
                limites=(w, h),
                obstaculos=solidos,
                plataformas_atravesables=gestor.plataformas_actuales,
                deltas_plataformas=gestor.ultimos_deltas,
            )
            self.assertTrue(jugador.en_suelo)

        px_final, py_final, _, _ = gestor.plataformas_actuales[0]
        self.assertNotAlmostEqual(jugador.x, x_inicial, places=1)
        self.assertAlmostEqual(jugador.y + jugador.alto, py_final, places=3)
        self.assertGreaterEqual(jugador.x, px_final - 1.0)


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

        for modo in ("facil", "normal", "dificil"):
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


if __name__ == "__main__":
    unittest.main()
