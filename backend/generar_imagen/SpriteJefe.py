"""Generador procedural de Pixel-Art en NumPy/OpenCV para el Jefe Normal (Fases 1, 2 y Coloso)."""

import cv2
import numpy as np


class SpriteJefe:
    """
    Sprites Pixel-Art pre-cacheados en RAM para el Jefe (28 x 38 bloques a escala 2x2 = 56 x 76 px):
    - Ciclo Idle de 4 frames (respiración de armadura, pulso del núcleo arcano, garras y manto ondeando).
    - Ciclo de Canalización de 2 frames (durante escudo / tormenta de rayos del cielo).
    - Pose de Caída Meteórica (durante el golpe descendente con onda en Fase 2).
    - 3 paletas: 'fase_1' (Guardián Esmeralda), 'fase_2' (Sobrecarga Abisal) y 'coloso' (Transformación).
    """

    _CACHE = {}

    PALETAS = {
        "fase_1": {
            "K": (18, 22, 18),      # Contorno hierro negro
            "S": (34, 48, 36),      # Sombra profunda de armadura
            "D": (52, 80, 54),      # Placa esmeralda oscura
            "A": (78, 120, 80),     # Armadura esmeralda media
            "L": (122, 172, 118),   # Borde iluminado de armadura
            "W": (215, 245, 210),   # Brillo especular
            "G": (52, 178, 232),    # Cuernos / ornamentos bronce-oro
            "g": (30, 112, 160),    # Bronce sombreado
            "E": (50, 72, 245),     # Visor / núcleo carmesí vivo
            "e": (28, 36, 165),     # Sombra carmesí del núcleo
            "N": (140, 220, 255),   # Centro incandescente del núcleo/visor
            "C": (95, 185, 255),    # Chispas arcanas
            "M": (58, 70, 138),     # Manto iluminado
            "R": (38, 45, 96),      # Manto de guerra
            "r": (22, 26, 58),      # Manto sombra profunda
        },
        "fase_2": {
            "K": (18, 12, 24),      # Contorno obsidiana
            "S": (42, 24, 56),      # Sombra abisal
            "D": (72, 38, 92),      # Armadura violeta oscura
            "A": (112, 60, 140),    # Armadura amatista
            "L": (164, 102, 194),   # Filo iluminado violeta
            "W": (240, 215, 255),   # Destello cristalino
            "G": (135, 85, 245),    # Cuernos sobrecargados magenta-oro
            "g": (82, 42, 168),     # Cuerno sombra
            "E": (255, 225, 40),    # Visor / núcleo cian eléctrico
            "e": (195, 135, 15),    # Aro cian profundo
            "N": (255, 255, 205),   # Centro blanco-cian cegador
            "C": (255, 240, 120),   # Chispas eléctricas cian
            "M": (105, 55, 235),    # Manto energía carmesí-magenta
            "R": (68, 32, 175),     # Manto abisal
            "r": (38, 18, 105),     # Manto sombra
        },
        "coloso": {
            "K": (12, 10, 18),
            "S": (28, 18, 36),
            "D": (45, 25, 65),
            "A": (75, 35, 125),
            "L": (120, 60, 215),
            "W": (235, 245, 255),
            "G": (60, 95, 255),
            "g": (35, 45, 185),
            "E": (255, 245, 60),
            "e": (220, 160, 20),
            "N": (255, 255, 255),
            "C": (180, 245, 255),
            "M": (65, 65, 245),
            "R": (40, 35, 185),
            "r": (24, 18, 110),
        },
    }

    # --- MATRICES DE PIXEL ART (28 columnas x 38 filas -> 56 x 76 px a escala 2) ---
    # Mirando a la DERECHA por convención (se invierte horizontalmente cuando mira a la izquierda).

    # 1A. IDLE 1 - Levitación imponente base
    GRID_IDLE_1 = [
        "....WG................GW....",
        "...GggK..............KggG...",
        "...GgKK......GG......KKgG...",
        "....KKG.....GWWG.....GKK....",
        ".....KGG...KGGGGK...GGK.....",
        "......KKKKKLLLLLLKKKKK......",
        "......KLLAAKKKKKKAAALK......",
        "......KLAKKeENNEEKKALK......",
        "......KLAAKKKKKKKKAALK......",
        "....KKKDDDAAKSSKAADDDKKK....",
        "..KKGGLKDDDDKKKKDDDDKLGGKK..",
        ".KGGLLAKLAAADDDDAAALKALLGGK.",
        ".KgKAAAKLAAKeeeeKAALKAAAKgK.",
        "..KKDDDKAAKeENNEeKAAKDDDKK..",
        "...rKSSKAAKeENNEeKAAKSSKr...",
        "..rrKKKKDDDKeeeeKDDDKKKKrr..",
        "..rrR..KLLAAKKKKAAALK..Rrr..",
        ".rrrR..KAAADSSSSDAALK..Rrrr.",
        ".rrMR.KKDDDKGGGGKDDDKK.RMrr.",
        ".rrR.KLLAKKgGGGGgKKALLK.Rrr.",
        ".rr..KLAKK.KDDDDK.KKALK..rr.",
        ".r...KSSK..KAAAAK..KSSK...r.",
        "..C..KKKK.KLAWWALK.KKKK..C..",
        ".........KLLAKKALLK.........",
        "........rKAAKSSKAAKr........",
        ".......rrKDDKrrKDDKrr.......",
        "......rrrKAAKrrKAAKrrr......",
        ".....rrrMKSSKrrKSSKMrrr.....",
        ".....rrrRKDDKrrKDDKRrrr.....",
        "....rrrrRKAAKrrKAAKRrrrr....",
        "....rrr.RKSSKrrKSSKR.rrr....",
        "...rrr..rKKKKrrKKKKr..rrr...",
        "...rr...rr..rrrr..rr...rr...",
        "..rr....r...rMMr...r....rr..",
        "..r.........rRRr.........r..",
        ".............rr.............",
        "......e..............e......",
        "............................",
    ]

    # 1B. IDLE 2 - Inhalación arcana: núcleo se expande, chispas suben y manto se abre
    GRID_IDLE_2 = [
        "....GW................WG....",
        "...GggK..............KggG...",
        "...GgKK......WW......KKgG...",
        "....KKG.....GGGG.....GKK....",
        ".....KGG...KGGGGK...GGK.....",
        "......KKKKKLLLLLLKKKKK......",
        "......KLLAAKKKKKKAAALK......",
        "......KLAKKEENNNEEKALK......",
        "......KLAAKKKKKKKKAALK......",
        "...KKKKDDDAAKSSKAADDDKKKK...",
        ".KKGGLLKDDDDKKKKDDDDKLLGGKK.",
        ".KGGLAAKLAAADDDDAAALKAALGGK.",
        ".KgKAAAKLAAKEEEeKAALKAAAKgK.",
        "..KKDDDKAAKENNNNEKAAKDDDKK..",
        "..rrKSSKAAKENNNNEKAAKSSKrr..",
        ".rrrKKKKDDDKEEEeKDDDKKKKrrr.",
        ".rrrR..KLLAAKKKKAAALK..Rrrr.",
        ".rrMR..KAAADSSSSDAALK..RMrr.",
        ".rrR..KKDDDKGGGGKDDDKK..Rrr.",
        ".rr..KLLAKKgGWWGgKKALLK..rr.",
        "..C..KLAKK.KDDDDK.KKALK..C..",
        "....CKSSK..KAAAAK..KSSKC....",
        ".....KKKK.KLAWWALK.KKKK.....",
        ".........KLLAKKALLK.........",
        ".......rrKAAKSSKAAKrr.......",
        "......rrrKDDKrrKDDKrrr......",
        ".....rrrMKAAKrrKAAKMrrr.....",
        "....rrrrRKSSKrrKSSKRrrrr....",
        "....rrr.RKDDKrrKDDKR.rrr....",
        "...rrr..RKAAKrrKAAKR..rrr...",
        "...rr...rKSSKrrKSSKr...rr...",
        "..rr....rKKKKrrKKKKr....rr..",
        "..r.....rr..rMMr..rr.....r..",
        "........r...rRRr...r........",
        "....C.......rrrr.......C....",
        ".............rr.............",
        "............................",
        ".........e........e.........",
    ]

    # 1C. IDLE 3 - Descenso pesado de levitación (1 bloque abajo), destello en cuernos y manto ondeando
    GRID_IDLE_3 = [
        "............................",
        "....WG................GW....",
        "...WggK..............KggW...",
        "...GgKK......GG......KKgG...",
        "....KKG.....GWWG.....GKK....",
        ".....KGG...KGGGGK...GGK.....",
        "......KKKKKWLLLLWKKKKK......",
        "......KLLAAKKKKKKAAALK......",
        "......KLAKKNNNNNEEKALK......",
        "......KLAAKKKKKKKKAALK......",
        "...KKKKDDDAAKSSKAADDDKKKK...",
        ".KKGGLLKDDDDKKKKDDDDKLLGGKK.",
        ".KGGLAAKLAAADDDDAAALKAALGGK.",
        ".KgKAAAKLAAKEEEEKAALKAAAKgK.",
        "..KKDDDKAAKENNNNEKAAKDDDKK..",
        ".rrrKSSKAAKEENNEeKAAKSSKrrr.",
        ".rrrKKKKDDDKEEEEKDDDKKKKrrr.",
        "rrrrR..KLLAAKKKKAAALK..Rrrrr",
        "rrrMR.KKAAADSSSSDAALKK.RMrrr",
        "rrrR.KLLDDDKGGGGKDDDLLK.Rrrr",
        ".rr..KLAKK.KgGGgK.KKALK..rr.",
        ".r..CKSSK..KDDDDK..KSSKC..r.",
        "....KKKK.KLLAAAALLK.KKKK....",
        ".........KLLAKKALLK.........",
        "........rKAAKSSKAAKr........",
        ".......rrKDDKrrKDDKrr.......",
        "......rrrKAAKrrKAAKrrr......",
        "......rrMKSSKrrKSSKMrr......",
        ".....rrrRKDDKrrKDDKRrrr.....",
        ".....rr.RKAAKrrKAAKR.rr.....",
        "....rr..rKSSKrrKSSKr..rr....",
        "....r....KKKKrrKKKK....r....",
        "...r.....rr.rMMr.rr.....r...",
        "..........r.rRRr.r..........",
        "............rrrr............",
        ".....e.......rr.......e.....",
        ".............CC.............",
        "............................",
    ]

    # 1D. IDLE 4 - Exhalación y cierre del ciclo de energía
    GRID_IDLE_4 = [
        "....GG................GG....",
        "...GggK..............KggG...",
        "...GgKK......GG......KKgG...",
        "....KKG.....GGGG.....GKK....",
        ".....KGG...KGWWGK...GGK.....",
        "......KKKKKLLLLLLKKKKK......",
        "......KLLAAKKKKKKAAALK......",
        "......KLAKKeENNEeKKALK......",
        "......KLAAKKKKKKKKAALK......",
        "....KKKDDDAAKSSKAADDDKKK....",
        "..KKGGLKDDDDKKKKDDDDKLGGKK..",
        ".KGGLLAKLAAADDDDAAALKALLGGK.",
        ".KgKAAAKLAAKeeeeKAALKAAAKgK.",
        "..KKDDDKAAKeENNEeKAAKDDDKK..",
        "..rrKSSKAAKeEEEEeKAAKSSKrr..",
        ".rrrKKKKDDDKeeeeKDDDKKKKrrr.",
        ".rrMR..KLLAAKKKKAAALK..RMrr.",
        ".rrrR..KAAADSSSSDAALK..Rrrr.",
        "..rrR.KKDDDKGGGGKDDDKK.Rrr..",
        "..rr.KLLAKKgGGGGgKKALLK.rr..",
        "..r..KLAKK.KDDDDK.KKALK..r..",
        ".....KSSK..KAAAAK..KSSK.....",
        "...C.KKKK.KLAWWALK.KKKK.C...",
        ".........KLLAKKALLK.........",
        "........rKAAKSSKAAKr........",
        ".......rrKDDKrrKDDKrr.......",
        "......rrrKAAKrrKAAKrrr......",
        ".....rrrrKSSKrrKSSKrrrr.....",
        "....rrrrMKDDKrrKDDKMrrrr....",
        "....rrr.RKAAKrrKAAKR.rrr....",
        "...rrr..RKSSKrrKSSKR..rrr...",
        "...rr...rKKKKrrKKKKr...rr...",
        "..rr.....r..rrrr..r.....rr..",
        ".........r..rMMr..r.........",
        "............rRRr............",
        "....C........rr........C....",
        "............................",
        "............................",
    ]

    # 2A. CANALIZAR 1 - Brazos alzados invocando escudo / rayos del cielo
    GRID_CANALIZAR_1 = [
        "..CC.WG..............GW.CC..",
        ".CNNCggK............KggCNNC.",
        "..CCGgKK.....WW.....KKgGCC..",
        "..KK.KKG....GGGG....GKK.KK..",
        ".KLLK.KGG..KGGGGK..GGK.KLLK.",
        ".KLAK..KKKKWLLLLWKKKK..KALK.",
        ".KAAK..KLLAAKKKKAAALK..KAAK.",
        ".KDDKK.KLAKNNNNNNKALK.KKDDK.",
        "..KSSKKKLAAKKKKKKAALKKKSSK..",
        "..KKKKGGDDDAKSSKADDDGGKKKK..",
        "...KKGGLKDDDDKKDDDDKLGGKK...",
        "...KgKAAKLAAADDAAALKAAKgK...",
        "..rrKDDKLAAKEEEEKAALKDDKrr..",
        "..rrrKSSKAAKENNNEKAAKSSKrrr.",
        "..rrrKKKKDDDKEEEKDDDKKKKrrr.",
        ".rrrrR.KLLAAKKKKAAALK.Rrrrr.",
        ".rrrMR.KAAADSSSSDAALK.RMrrr.",
        ".rrrR...KDDDKGGGGKDDDK..Rrrr",
        "..rr....KAAKgGWWGgKAAK...rr.",
        "..r.....KDDK.KDDK.KDDK....r.",
        "........KAAK.KAAK.KAAK......",
        ".......KLLAK.KSSK.KALLK.....",
        ".......KAAK..KKKK..KAAK.....",
        "......rKDDK........KDDKr....",
        ".....rrKAAK..rrrr..KAAKrr...",
        "....rrrKSSK.rrMMrr.KSSKrrr..",
        "....rrMKDDK.rrRRrr.KDDKMrr..",
        "...rrrRKAAK..rrrr..KAAKRrrr.",
        "...rr.RKSSK...rr...KSSKR.rr.",
        "..rr..rKKKK........KKKKr..rr",
        "..r....rr...C....C...rr....r",
        "........r..CNC..CNC..r......",
        "............C....C..........",
        "............................",
        ".....e................e.....",
        "............................",
        "............................",
        "............................",
    ]

    # 2B. CANALIZAR 2 - Pulso alterno de tormenta arcana
    GRID_CANALIZAR_2 = [
        ".CNNCWG..............GWCNNC.",
        ".CNNCggK............KggCNNC.",
        "..CCGgKK.....GG.....KKgGCC..",
        "..KK.KKG....GWWG....GKK.KK..",
        ".KWLK.KGG..KGWWGK..GGK.KLWK.",
        ".KLAK..KKKKLLLLLLKKKK..KALK.",
        ".KAAK..KLLAAKKKKAAALK..KAAK.",
        ".KDDKK.KLAKENNNNNEALK.KKDDK.",
        "..KSSKKKLAAKKKKKKAALKKKSSK..",
        "..KKKKGGDDDAKSSKADDDGGKKKK..",
        "...KKGGLKDDDDKKDDDDKLGGKK...",
        "...KgKAAKLAAADDAAALKAAKgK...",
        "..rrrKDDKLAAKNNNKAALKDDKrrr.",
        ".rrrrKSSKAAKNNNNNKAAKSSKrrrr",
        ".rrrrKKKKDDDKEEEKDDDKKKKrrrr",
        ".rrrMR.KLLAAKKKKAAALK.RMrrr.",
        ".rrrR..KAAADSSSSDAALK..Rrrr.",
        ".rrR....KDDDKGWWGKDDDK...Rrr",
        ".rr.....KAAKgGGGGgKAAK...rr.",
        "........KDDK.KDDK.KDDK......",
        "...C....KAAK.KAAK.KAAK....C.",
        ".......KLLAK.KSSK.KALLK.....",
        ".......KAAK..KKKK..KAAK.....",
        "......rKDDK..rrrr..KDDKr....",
        ".....rrKAAK.rrMMrr.KAAKrr...",
        "....rrrKSSK.rrRRrr.KSSKrrr..",
        "...rrrMKDDK..rrrr..KDDKMrrr.",
        "...rr.RKAAK...rr...KAAKR.rr.",
        "..rr..RKSSK........KSSKR..rr",
        "..r...rKKKK........KKKKr...r",
        ".......rr.....CC.....rr.....",
        ".............CNNC...........",
        "..............CC............",
        "...C....................C...",
        "............................",
        ".........e........e.........",
        "............................",
        "............................",
    ]

    # 3. CAIDA - Picado meteórico hacia el suelo (manto hacia arriba, garras hacia abajo)
    GRID_CAIDA = [
        "...rr....rr..rMMr..rr....rr.",
        "...rrr..rrr.rrRRrr.rrr..rrr.",
        "....rrrrrrr.rrrrrr.rrrrrrr..",
        ".....rrrrMR..rrrr..RMrrrr...",
        "....WG.rrrR...rr...Rrrr.GW..",
        "...WggK.rrr........rrr.KggW.",
        "...GgKK..r....GG....r..KKgG.",
        "....KKG......GWWG......GKK..",
        ".....KGG....KGGGGK....GGK...",
        "......KKKKKKWLLLLWKKKKKK....",
        "......KLLAAKKKKKKKKAAALK....",
        "......KLAKKNNNNNNNEEKALK....",
        "....KKKLAAKKKKKKKKKKAALKKK..",
        "..KKGGLDDDAAAKSSKAAADDDLGGKK",
        ".KGGLLAKDDDDKKKKKKDDDDKALLGG",
        ".KgKAAAKLAAADDDDDDAAALKAAAKg",
        "..KKDDDKLAAKEENNNEEKAALKDDKK",
        "...KSSSKAAKKENNNNNEKKAAKSSK.",
        "...KKKKKDDDKEEEEEEKDDDKKKKK.",
        "......KLLAAKKKKKKKKAAALK....",
        ".....KKAAADSSSSSSSSDAALKK...",
        "....KLLDDDKGGGGGGGGKDDDLLK..",
        "...KLLAKK..KgGWWGgK..KKALLK.",
        "...KLAK....KDDDDDDK....KALK.",
        "..CKSSK....KAAAAAAK....KSSKC",
        "..CKKKK...KLLAWWALLK...KKKKC",
        "...CC.....KAAKSSKAAK.....CC.",
        "..........KDDK..KDDK........",
        "..........KAAK..KAAK........",
        ".........KLLAK..KALLK.......",
        ".........KSSK....KSSK.......",
        ".........KKKK....KKKK.......",
        "........CC..C....C..CC......",
        ".......CNNC........CNNC.....",
        "........CC..........CC......",
        "............................",
        "............................",
        "............................",
    ]

    @classmethod
    def _compilar_grid(cls, grid, nombre_paleta="fase_1", escala=2):
        paleta = cls.PALETAS.get(nombre_paleta, cls.PALETAS["fase_1"])
        filas = 38
        cols = 28
        h = filas * escala
        w = cols * escala

        img = np.zeros((h, w, 3), dtype=np.uint8)
        mask = np.zeros((h, w), dtype=bool)

        for y in range(min(filas, len(grid))):
            fila = grid[y]
            for x in range(min(cols, len(fila))):
                ch = fila[x]
                if ch != "." and ch in paleta:
                    y1, y2 = y * escala, (y + 1) * escala
                    x1, x2 = x * escala, (x + 1) * escala
                    img[y1:y2, x1:x2] = paleta[ch]
                    mask[y1:y2, x1:x2] = True

        return img, mask

    @classmethod
    def obtener_pose(cls, nombre_pose, nombre_paleta="fase_1", mirando_derecha=False):
        key = (nombre_pose, nombre_paleta, mirando_derecha)
        if key in cls._CACHE:
            return cls._CACHE[key]

        mapa_grids = {
            "idle": cls.GRID_IDLE_1,
            "idle_1": cls.GRID_IDLE_1,
            "idle_2": cls.GRID_IDLE_2,
            "idle_3": cls.GRID_IDLE_3,
            "idle_4": cls.GRID_IDLE_4,
            "canalizar_1": cls.GRID_CANALIZAR_1,
            "canalizar_2": cls.GRID_CANALIZAR_2,
            "caida": cls.GRID_CAIDA,
        }
        grid = mapa_grids.get(nombre_pose, cls.GRID_IDLE_1)
        img, mask = cls._compilar_grid(grid, nombre_paleta=nombre_paleta, escala=2)

        if not mirando_derecha:
            img = np.ascontiguousarray(img[:, ::-1])
            mask = np.ascontiguousarray(mask[:, ::-1])

        cls._CACHE[key] = (img, mask)
        return img, mask

    @classmethod
    def dibujar_en_lienzo(
        cls,
        img,
        x,
        y,
        ancho,
        alto,
        nombre_pose="idle_1",
        nombre_paleta="fase_1",
        mirando_derecha=False,
    ):
        """Dibuja el sprite del jefe en (x, y) escalando con INTER_NEAREST si cambia el tamaño (ej. Coloso)."""
        sprite, mask = cls.obtener_pose(
            nombre_pose,
            nombre_paleta=nombre_paleta,
            mirando_derecha=mirando_derecha,
        )
        h_sp, w_sp = sprite.shape[:2]
        bw, bh = int(round(ancho)), int(round(alto))

        if (w_sp, h_sp) != (bw, bh) and bw > 0 and bh > 0:
            sprite = cv2.resize(sprite, (bw, bh), interpolation=cv2.INTER_NEAREST)
            mask_u8 = cv2.resize(mask.astype(np.uint8), (bw, bh), interpolation=cv2.INTER_NEAREST)
            mask = mask_u8 > 0
            h_sp, w_sp = bh, bw

        h_img, w_img = img.shape[:2]
        ix, iy = int(round(x)), int(round(y))

        x1 = max(0, ix)
        y1 = max(0, iy)
        x2 = min(w_img, ix + w_sp)
        y2 = min(h_img, iy + h_sp)

        if x2 <= x1 or y2 <= y1:
            return

        sx1 = x1 - ix
        sy1 = y1 - iy
        sx2 = sx1 + (x2 - x1)
        sy2 = sy1 + (y2 - y1)

        region = img[y1:y2, x1:x2]
        sub_sprite = sprite[sy1:sy2, sx1:sx2]
        sub_mask = mask[sy1:sy2, sx1:sx2]
        region[sub_mask] = sub_sprite[sub_mask]
