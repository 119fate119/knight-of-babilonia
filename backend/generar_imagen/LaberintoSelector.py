import random
import cv2
from backend.generar_imagen.Imagen import Imagen
from backend.generar_imagen.fisica.colisiones import aabb_colisiona


class LaberintoSelector:
    """
    Laberinto dinámico que funciona como Hub/Menú de Selección de Dificultad.
    - El tamaño de las celdas se adapta a las dimensiones del personaje.
    - El personaje aparece en el centro exacto del laberinto.
    - Los 3 botones de dificultad (FACIL, NORMAL, DIFICIL) se ubican en 3 bordes distintos.
    - Garantiza matemáticamente que siempre exista un camino accesible desde el centro hasta cada botón.
    """

    COLOR_PARED = (100, 200, 100)       # Verde original del laberinto (BGR)
    COLOR_BORDE_BOTON = (60, 140, 60)   # Verde oscuro para enmarcar los botones
    COLOR_FONDO_BOTON = (235, 250, 235) # Fondo suave para lectura clara

    @classmethod
    def generar_estado(cls, ancho_pers, alto_pers):
        cols, filas, tam_celda, w_real, h_real = Imagen.calcular_grilla_dinamica(
            ancho_pers, alto_pers
        )

        grid = [[1 for _ in range(cols)] for _ in range(filas)]

        # Centro exacto impar para iniciar el DFS (garantiza que sea celda de pasillo)
        cx = cols // 2
        if cx % 2 == 0:
            cx -= 1
        cy = filas // 2
        if cy % 2 == 0:
            cy -= 1

        def obtener_vecinos(x, y):
            vecinos = []
            direcciones = [(0, -2), (0, 2), (-2, 0), (2, 0)]
            for dx, dy in direcciones:
                nx, ny = x + dx, y + dy
                if 0 < nx < cols - 1 and 0 < ny < filas - 1:
                    if grid[ny][nx] == 1:
                        vecinos.append((nx, ny, dx // 2, dy // 2))
            return vecinos

        stack = [(cx, cy)]
        grid[cy][cx] = 0

        while stack:
            x, y = stack[-1]
            vecinos = obtener_vecinos(x, y)
            if vecinos:
                nx, ny, pdx, pdy = random.choice(vecinos)
                grid[y + pdy][x + pdx] = 0
                grid[ny][nx] = 0
                stack.append((nx, ny))
            else:
                stack.pop()

        # Despejar pequeña plaza central 3x3 alrededor de (cx, cy) para que el spawn sea cómodo
        for dy in range(-1, 2):
            for dx in range(-1, 2):
                if 0 < cx + dx < cols - 1 and 0 < cy + dy < filas - 1:
                    grid[cy + dy][cx + dx] = 0

        # Definir los 4 botones en los 4 bordes (Izquierdo, Superior, Derecho e Inferior para TUTORIAL)
        botones = {
            "tutorial": {
                "etiqueta": "TUTORIAL",
                "celda_x": cx - 1,
                "celda_y": filas - 2,
                "ancho_celdas": 3,
                "alto_celdas": 1,
            },
            "facil": {
                "etiqueta": "FACIL",
                "celda_x": 1,
                "celda_y": cy,
                "ancho_celdas": 3,
                "alto_celdas": 1,
            },
            "normal": {
                "etiqueta": "NORMAL",
                "celda_x": cx - 1,
                "celda_y": 1,
                "ancho_celdas": 3,
                "alto_celdas": 1,
            },
            "dificil": {
                "etiqueta": "DIFICIL",
                "celda_x": cols - 4,
                "celda_y": cy,
                "ancho_celdas": 3,
                "alto_celdas": 1,
            },
        }

        # Abrir las celdas de cada botón y su celda vecina hacia el centro para garantizar 100% accesibilidad
        for clave, b in botones.items():
            bx, by = b["celda_x"], b["celda_y"]
            bw, bh = b["ancho_celdas"], b["alto_celdas"]
            for dy in range(bh):
                for dx in range(bw):
                    gx, gy = bx + dx, by + dy
                    if 0 < gx < cols - 1 and 0 < gy < filas - 1:
                        grid[gy][gx] = 0
                        # Abrir también la celda adyacente hacia el interior
                        if gy == 1 and gy + 1 < filas - 1:
                            grid[gy + 1][gx] = 0
                        if gy == filas - 2 and gy - 1 > 0:
                            grid[gy - 1][gx] = 0
                        if gx == 1 and gx + 1 < cols - 1:
                            grid[gy][gx + 1] = 0
                        if gx == cols - 2 and gx - 1 > 0:
                            grid[gy][gx - 1] = 0

            # Guardar hitbox en píxeles de cada botón
            b["px"] = bx * tam_celda
            b["py"] = by * tam_celda
            b["pw"] = bw * tam_celda
            b["ph"] = bh * tam_celda

        # Posición inicial del jugador centrada en la celda central (cx, cy)
        offset_x = (tam_celda - ancho_pers) // 2
        offset_y = (tam_celda - alto_pers) // 2
        spawn_x = cx * tam_celda + offset_x
        spawn_y = cy * tam_celda + offset_y

        return {
            "grid": grid,
            "cols": cols,
            "filas": filas,
            "tam_celda": tam_celda,
            "w_real": w_real,
            "h_real": h_real,
            "spawn_x": spawn_x,
            "spawn_y": spawn_y,
            "botones": botones,
        }

    @classmethod
    def obtener_obstaculos(cls, estado):
        grid = estado["grid"]
        tam = estado["tam_celda"]
        obstaculos = []
        for y, fila in enumerate(grid):
            for x, valor in enumerate(fila):
                if valor == 1:
                    obstaculos.append((x * tam, y * tam, tam, tam))
        return obstaculos

    @classmethod
    def detectar_boton_pisado(cls, estado, jugador):
        hx, hy, hw, hh = jugador.obtener_hitbox()
        for dificultad_key, b in estado["botones"].items():
            if aabb_colisiona(hx, hy, hw, hh, b["px"], b["py"], b["pw"], b["ph"]):
                return dificultad_key
        return None

    @classmethod
    def renderizar(cls, img, estado, muertes_totales):
        grid = estado["grid"]
        tam = estado["tam_celda"]
        w_real = estado["w_real"]

        # 1. Dibujar paredes del laberinto
        for y, fila in enumerate(grid):
            for x, valor in enumerate(fila):
                if valor == 1:
                    pt1 = (x * tam, y * tam)
                    pt2 = ((x + 1) * tam, (y + 1) * tam)
                    cv2.rectangle(img, pt1, pt2, cls.COLOR_PARED, -1)

        # 2. Dibujar los botones repartidos en los bordes con el estilo del laberinto
        for clave, b in estado["botones"].items():
            x1, y1 = b["px"] + 2, b["py"] + 2
            x2, y2 = b["px"] + b["pw"] - 2, b["py"] + b["ph"] - 2
            es_tutorial = clave == "tutorial"
            fondo_btn = (225, 246, 255) if es_tutorial else cls.COLOR_FONDO_BOTON
            borde_btn = (45, 130, 185) if es_tutorial else cls.COLOR_BORDE_BOTON
            color_txt = (25, 95, 145) if es_tutorial else (40, 110, 40)

            cv2.rectangle(img, (x1, y1), (x2, y2), fondo_btn, -1)
            cv2.rectangle(img, (x1, y1), (x2, y2), borde_btn, 3)

            cx = b["px"] + b["pw"] // 2
            cy = b["py"] + b["ph"] // 2
            Imagen.dibujar_texto_centrado(
                img,
                b["etiqueta"],
                cx,
                cy,
                escala=0.62 if es_tutorial else 0.65,
                color=color_txt,
                grosor=2,
            )

        # 3. Dibujar el contador global de muertes en la barra inferior/superior del laberinto
        Imagen.dibujar_texto_centrado(
            img,
            f"MUERTES: {muertes_totales}",
            w_real // 2,
            estado["h_real"] - (tam // 2),
            escala=0.7,
            color=(30, 70, 30),
            grosor=2,
            fondo_color=(240, 252, 240),
            borde_color=cls.COLOR_BORDE_BOTON,
            padding_x=16,
            padding_y=6,
        )
