import numpy as np


class SpriteCaballero:
    """
    Generador procedural de Pixel-Art en NumPy/OpenCV con canal de transparencia (máscara booleana)
    para el Caballero.
    - Todas las poses se pre-renderizan y cachean en RAM al iniciar (0 costo de CPU a 60 FPS).
    - Escala base: cada píxel de la matriz de arte mide 2x2 px reales.
      * De pie / corriendo / saltando: 14 x 21 bloques = 28 x 42 px exactos.
      * Agachado: 14 x 11 bloques = 28 x 22 px exactos.
      * Top-Down (Laberinto Selector): 14 x 14 bloques = 28 x 28 px exactos.
    """

    _CACHE = {}

    # Paleta de colores BGR (OpenCV usa orden Blue, Green, Red)
    PALETA = {
        "K": (25, 25, 30),      # Contorno oscuro / Acero negro
        "D": (85, 80, 75),      # Armadura sombreada
        "A": (150, 145, 135),   # Armadura acero medio
        "L": (215, 210, 200),   # Armadura acero brillante
        "E": (255, 220, 80),    # Visor / Ojos brillantes (Cian-Dorado)
        "R": (40, 45, 190),     # Capa / Penacho rojo carmesí
        "r": (25, 25, 130),     # Capa sombra roja
        "G": (60, 185, 235),    # Detalle dorado (guarda / hebilla)
        "B": (235, 240, 245),   # Hoja de espada
        "C": (255, 255, 190),   # Destello de filo / corte de espada
    }

    # --- MATRICES DE PIXEL ART (14 columnas) ---
    # 1. IDLE (14 x 21 -> 28 x 42 px)
    GRID_IDLE = [
        "....RRR.......",
        "...RRRRR......",
        "....KAAKK.....",
        "...KLLLLAK....",
        "...KLKKKEK....",
        "...KLLLLAK....",
        "....KDDDK.....",
        "..rRKAAAKG....",
        ".rrRKLLLAKB...",
        ".rrRKAAADKB...",
        ".rr.KGGGGKB...",
        ".r..KAAADK....",
        ".r..KDDDDK....",
        "....KAAADK....",
        "....KDDKDK....",
        "....KAAKAK....",
        "....KAAKAK....",
        "....KDDKDK....",
        "....KAAKAK....",
        "....KDDKDK....",
        "....KKK.KKK...",
    ]

    # 2. RUN 1 - Pierna izquierda adelante, derecha atrás (14 x 21 -> 28 x 42 px)
    GRID_RUN_1 = [
        ".....RRR......",
        "....RRRRR.....",
        ".....KAAKK....",
        "....KLLLLAK...",
        "....KLKKKEK...",
        "....KLLLLAK...",
        ".....KDDDK....",
        ".rrRKAAAKG....",
        "rrrRKLLLAKB...",
        "rrr.KAAADKB...",
        "rr..KGGGGKB...",
        "....KAAADK....",
        "....KDDDDK....",
        "...KAAADK.....",
        "...KDDK.KAK...",
        "..KAAK...KAK..",
        "..KDDK...KDK..",
        "..KKK....KAAK.",
        "..........KKK.",
        "..............",
        "..............",
    ]

    # 3. RUN 2 - Piernas cruzando / paso inverso (14 x 21 -> 28 x 42 px)
    GRID_RUN_2 = [
        "..............",
        ".....RRR......",
        "....RRRRR.....",
        ".....KAAKK....",
        "....KLLLLAK...",
        "....KLKKKEK...",
        "....KLLLLAK...",
        ".....KDDDK....",
        "..rRKAAAKG....",
        ".rrRKLLLAKB...",
        ".rr.KAAADKB...",
        ".r..KGGGGKB...",
        "....KAAADK....",
        "....KDDDDK....",
        ".....KAAAK....",
        "....KAAKDK....",
        "....KDDKAK....",
        "...KAAK.KDK...",
        "...KDDK.KKK...",
        "...KKK........",
        "..............",
    ]

    # 4. JUMP / AIR (14 x 21 -> 28 x 42 px)
    GRID_JUMP = [
        "....RRR.......",
        "...RRRRR......",
        "....KAAKK..B..",
        "...KLLLLAK.B..",
        "...KLKKKEK.B..",
        "...KLLLLAK.G..",
        "....KDDDK.K...",
        ".rrRKAAAKKK...",
        "rrrRKLLLAK....",
        "rrr.KAAADK....",
        "rr..KGGGGK....",
        "r...KAAADK....",
        "....KDDDDK....",
        "...KAAKAAK....",
        "..KDDK.KDDK...",
        "..KKK...KAAK..",
        "........KDDK..",
        "........KKK...",
        "..............",
        "..............",
        "..............",
    ]

    # 5. CROUCH - Agachado compacto con escudo/espada (14 x 11 -> 28 x 22 px)
    GRID_CROUCH = [
        "....RRR.......",
        "...RRRRR......",
        "....KAAKK.....",
        "...KLLLLAK....",
        "...KLKKKEK....",
        "..rRKDDDKG....",
        ".rrRKLLLAKBBB.",
        ".rrRKGGGGK....",
        ".r..KAAADK....",
        "...KDDKKDDK...",
        "...KKKK.KKKK..",
    ]

    # 6. ATTACK - Pose de espadazo horizontal hacia donde mira (14 x 21 -> 28 x 42 px)
    GRID_ATTACK = [
        ".....RRR......",
        "....RRRRR.....",
        ".....KAAKK....",
        "....KLLLLAK...",
        "....KLKKKEK...",
        "....KLLLLAK...",
        ".....KDDDK....",
        ".rrRKAAAKG....",
        "rrrRKLLLAKGBBB",
        "rrr.KAAADKCCCC",
        "rr..KGGGGKGBBB",
        "r...KAAADK....",
        "....KDDDDK....",
        "...KAAADK.....",
        "...KDDK.KAK...",
        "..KAAK...KAK..",
        "..KDDK...KDK..",
        "..KKK....KAAK.",
        "..........KKK.",
        "..............",
        "..............",
    ]

    # 7. ATTACK_CROUCH - Pose de espadazo agachado (14 x 11 -> 28 x 22 px)
    GRID_ATTACK_CROUCH = [
        "....RRR.......",
        "...RRRRR......",
        "....KAAKK.....",
        "...KLLLLAK....",
        "...KLKKKEK....",
        "..rRKDDDKG....",
        ".rrRKLLLAKGBBB",
        ".rrRKGGGGKCCCC",
        ".r..KAAADKGBBB",
        "...KDDKKDDK...",
        "...KKKK.KKKK..",
    ]

    # 8. THROW - Postura de lanzamiento de boomerang (14 x 21 -> 28 x 42 px)
    GRID_THROW = [
        "...RRR........",
        "..RRRRR.......",
        "...KAAKK......",
        "..KLLLLAK.....",
        "..KLKKKEK.....",
        "..KLLLLAK.....",
        "...KDDDK......",
        ".rrKAAAKG.GGG.",
        "rrrKLLLAKG..G.",
        "rrrKAAADK.GGG.",
        "rr.KGGGGK.....",
        "r..KAAADK.....",
        "...KDDDDK.....",
        "..KAAADK......",
        "..KDDK.KAK....",
        ".KAAK...KAK...",
        ".KDDK...KDK...",
        ".KKK....KAAK..",
        ".........KKK..",
        "..............",
        "..............",
    ]

    # 9. THROW_CROUCH - Postura agachada de lanzamiento de boomerang (14 x 11 -> 28 x 22 px)
    GRID_THROW_CROUCH = [
        "...RRR........",
        "..RRRRR.......",
        "...KAAKK......",
        "..KLLLLAK.....",
        "..KLKKKEK.....",
        ".rRKDDDKG.GGG.",
        "rrRKLLLAKG..G.",
        "rrRKGGGGK.GGG.",
        "r..KAAADK.....",
        "..KDDKKDDK....",
        "..KKKK.KKKK...",
    ]

    # 10. TOP_DOWN - Icono compacto de yelmo de caballero para el Laberinto Selector (14 x 14 -> 28 x 28 px)
    GRID_TOP_DOWN = [
        ".....RRRR.....",
        "....RRRRRR....",
        "...KKKKKKKK...",
        "..KLLLLLLLLK..",
        "..KLLAAAAALK..",
        ".KLLAKKKKALLK.",
        ".KLLKEEEEKLLK.",
        ".KLLKKKKKKLLK.",
        ".KLLAAKKAAALK.",
        "..KLLAAKAAALK.",
        "..KDDAAKAAADK.",
        "...KDDKKKDDK..",
        "....KKKKKKK...",
        ".....GG.GG....",
    ]

    @classmethod
    def _compilar_grid(cls, grid, escala=2):
        filas = len(grid)
        cols = len(grid[0])
        h = filas * escala
        w = cols * escala

        img = np.zeros((h, w, 3), dtype=np.uint8)
        mask = np.zeros((h, w), dtype=bool)

        for y, fila in enumerate(grid):
            for x, ch in enumerate(fila):
                if ch != "." and ch in cls.PALETA:
                    y1, y2 = y * escala, (y + 1) * escala
                    x1, x2 = x * escala, (x + 1) * escala
                    img[y1:y2, x1:x2] = cls.PALETA[ch]
                    mask[y1:y2, x1:x2] = True

        return img, mask

    @classmethod
    def obtener_pose(cls, nombre_pose, mirando_derecha=True):
        key = (nombre_pose, mirando_derecha)
        if key in cls._CACHE:
            return cls._CACHE[key]

        mapa_grids = {
            "idle": cls.GRID_IDLE,
            "run_1": cls.GRID_RUN_1,
            "run_2": cls.GRID_RUN_2,
            "jump": cls.GRID_JUMP,
            "crouch": cls.GRID_CROUCH,
            "attack": cls.GRID_ATTACK,
            "attack_crouch": cls.GRID_ATTACK_CROUCH,
            "throw": cls.GRID_THROW,
            "throw_crouch": cls.GRID_THROW_CROUCH,
            "top_down": cls.GRID_TOP_DOWN,
        }
        grid = mapa_grids.get(nombre_pose, cls.GRID_IDLE)
        img, mask = cls._compilar_grid(grid, escala=2)

        if not mirando_derecha:
            img = np.ascontiguousarray(img[:, ::-1])
            mask = np.ascontiguousarray(mask[:, ::-1])

        cls._CACHE[key] = (img, mask)
        return img, mask


