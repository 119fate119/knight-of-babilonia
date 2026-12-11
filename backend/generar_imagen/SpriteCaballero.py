"""Generador procedural Pixel-Art estilizado (lienzo expandido 2x2 px) para el Caballero."""

import numpy as np


class SpriteCaballero:
    """
    Sprites Pixel-Art pre-cacheados en RAM para el Caballero (escala uniforme 2x2 px, 0 mixels):
    - Separa el lienzo visual de la hitbox física (28x42 de pie, 28x22 agachado, 28x28 top-down)
      para lucir capa larga con vuelo, penacho, hombreras doradas, tabardo y espada ancha:
      * De pie / corriendo / aire / pared / ataque: 24 x 25 bloques = 48 x 50 px (offset -10, -8).
        Las columnas 5..18 y filas 4..24 corresponden exactamente a la hitbox física 28x42.
      * Agachado: 24 x 15 bloques = 48 x 30 px (offset -10, -8; filas 4..14 = hitbox 28x22).
      * Top-Down (Laberinto Selector): 16 x 16 bloques = 32 x 32 px (offset -2, -2 sobre 28x28).
    """

    _CACHE = {}

    ANCHO_VISUAL = 48
    ALTO_VISUAL_PIE = 50
    ALTO_VISUAL_AGACHADO = 30
    TAM_VISUAL_TOP_DOWN = 32

    OFFSET_COMBATE = (-10, -8)
    OFFSET_TOP_DOWN = (-2, -2)

    # Paleta BGR rica estilo 16/32-bit Pixel-Art
    PALETA = {
        "K": (20, 20, 26),      # Contorno hierro negro
        "S": (52, 48, 48),      # Sombra profunda de acero / cota
        "D": (88, 82, 78),      # Armadura sombreada
        "A": (146, 140, 132),   # Armadura acero medio
        "L": (206, 202, 194),   # Armadura acero iluminado
        "W": (248, 248, 244),   # Brillo especular blanco-plata
        "E": (255, 225, 70),    # Visor cian-dorado luminoso
        "N": (255, 252, 205),   # Núcleo brillante del visor / filo
        "e": (195, 140, 30),    # Sombra cálida del visor
        "P": (85, 95, 252),     # Luz viva en penacho / capa carmesí
        "M": (55, 62, 224),     # Rojo carmesí brillante (capa / tabardo)
        "R": (36, 40, 178),     # Rojo carmesí medio
        "r": (22, 22, 112),     # Sombra profunda carmesí
        "G": (55, 192, 245),    # Oro real (hombrera / guarda / hebilla)
        "g": (30, 124, 172),    # Oro sombreado / empuñadura
        "B": (220, 232, 245),   # Hoja de espada acero templado
        "C": (255, 250, 180),   # Destello energético de corte
    }

    # =========================================================================
    # 1. CICLO IDLE (4 FRAMES, 24 cols x 25 filas -> 48 x 50 px)
    # Hitbox física: cols 5..18, filas 4..24
    # =========================================================================
    GRID_IDLE_1 = [
        "........................",
        ".......PPPMM............",
        ".....rPMMMMMR...........",
        "....rrRMMKKKKKK.........",
        "...rr..KKWWLLLLKK.......",
        "...r..GKWLAAAALWKG......",
        "......gKLAKKKKNeKG......",
        ".......KLLAKKKEEK..W....",
        ".......KKDDAAAADK..BW...",
        ".....rRKKKSSSSSKK..BB...",
        "....rrRMMKGGWGAKG..BW...",
        "...rrrRMRKgGGgLALK.BB...",
        "..rrrRMMRKLWWLAAAK.BW...",
        "..rrrRMR.KLAADSSDKGGG...",
        ".rrrRMR..KgGGGGGGKKSg...",
        ".rrrRR...KADMRMDAK..g...",
        ".rrRR....KLDMRMDLK......",
        "..rr.....KDDKRKDDK......",
        "..r......KLAK.KLAK......",
        ".........KWWK.KWLK......",
        ".........KLAK.KAAK......",
        ".........KADK.KADK......",
        "........KKDSK.KSDKK.....",
        ".......KLLSSK.KSSLAK....",
        ".......KKKKKK.KKKKKK....",
    ]

    GRID_IDLE_2 = [
        "........................",
        "......PPPMMR............",
        "....rPMMMMMRR...........",
        "...rrRMMMKKKKKK.........",
        "..rrr..KKWWLLLLKK.......",
        "..rr..GKWLAAAALWKG......",
        "..r...gKLAKKKKNNKG......",
        ".......KLLAKKKEEK..B....",
        "......rKKDDAAAADK..WW...",
        "....rrRKKKSSSSSKK..BB...",
        "...rrrRMMKGGWGAKG..BB...",
        "..rrrRMMRKgGGgLALK.BW...",
        ".rrrrRMR.KLWWLAAAK.BB...",
        ".rrrRMR..KLAADSSDKGGG...",
        ".rrrRR...KgGGGGGGKKSg...",
        "..rrRR...KADMRMDAK..g...",
        "..rrr....KLDMRMDLK......",
        "...r.....KDDKRKDDK......",
        ".........KLAK.KLAK......",
        ".........KWWK.KWLK......",
        ".........KLAK.KAAK......",
        ".........KADK.KADK......",
        "........KKDSK.KSDKK.....",
        ".......KLLSSK.KSSLAK....",
        ".......KKKKKK.KKKKKK....",
    ]

    GRID_IDLE_3 = [
        "........................",
        "........................",
        "......PPPMMR............",
        "....rPMMMMMRRR..........",
        "...rrRMMKKWWLLLKK.......",
        "..rrr.GKWLAAAALWKG......",
        "..rr..gKLAKKKKNNKG.W....",
        "..r....KLLAKKKEEK..BW...",
        "......rKKDDAAAADK..BB...",
        "....rrRKKKSSSSSKK..BB...",
        "...rrrRMPKGGWGAKG..WW...",
        "..rrrrMMRKgGGgLALK.BB...",
        ".rrrrRMR.KLWWLAAAKGGG...",
        ".rrrRMR..KLAADSSDKKSg...",
        ".rrrRR...KgGGGGGGK..g...",
        ".rrrR....KADMRMDAK......",
        "..rr.....KLDMRMDLK......",
        "..r......KDDKRKDDK......",
        ".........KLAK.KLAK......",
        ".........KWLK.KWWK......",
        ".........KAAK.KAAK......",
        ".........KDSK.KDSK......",
        "........KKSSK.KSSKK.....",
        ".......KLLSSK.KSSLAK....",
        ".......KKKKKK.KKKKKK....",
    ]

    GRID_IDLE_4 = [
        "........................",
        ".......PPPMM............",
        ".....rPMMMMMRR..........",
        "....rrRMMKKKKKK.........",
        "...rr..KKWWLLLLKK.......",
        "...r..GKWLAAAALWKG......",
        "......gKLAKKKKNeKG......",
        ".......KLLAKKKEEK..B....",
        ".......KKDDAAAADK..BB...",
        ".....rRKKKSSSSSKK..BW...",
        "....rrRMMKGGWGAKG..BB...",
        "...rrrRMRKgGGgLALK.WW...",
        "..rrrRMR.KLWWLAAAK.BB...",
        "..rrrRR..KLAADSSDKGGG...",
        "..rrRR...KgGGGGGGKKSg...",
        "..rrR....KADMRMDAK..g...",
        "...r.....KLDMRMDLK......",
        ".........KDDKRKDDK......",
        ".........KLAK.KLAK......",
        ".........KWWK.KWLK......",
        ".........KLAK.KAAK......",
        ".........KADK.KADK......",
        "........KKDSK.KSDKK.....",
        ".......KLLSSK.KSSLAK....",
        ".......KKKKKK.KKKKKK....",
    ]

    GRID_IDLE = GRID_IDLE_1

    # =========================================================================
    # 2. CICLO DE CARRERA (4 FRAMES FLUIDOS, 24 x 25 -> 48 x 50 px)
    # =========================================================================
    GRID_RUN_1 = [
        "........................",
        "........PPPMM...........",
        "......rPMMMMMR..........",
        ".....rrRMMKKKKKK........",
        "....rr..KKWWLLLLKK......",
        "........GKWLAAAALWKG....",
        "........gKLAKKKKNNKG....",
        "......rR.KLLAKKKEEK.....",
        "...rrrRMMKKDDAAAADK.....",
        ".rrrrRMMRKKKSSSSSKK.....",
        "rrrrRMMRRKGGWGAKG.......",
        "rrrRMRR..KgGGgLALKK.....",
        ".rrRR...BKLWWLAAADSK....",
        "..r....BWKLAADSSDKAAK...",
        "......BBgKgGGGGGGKKK....",
        ".....BW.gKADMRMDAK......",
        "....BB..KLLAK.KDDKK.....",
        "...KK...KWWK...KLAAK....",
        ".......KLAK.....KWWK....",
        "......KKDSK.....KAAK....",
        ".....KLLSSK......KSDK...",
        ".....KKKKK.......KSSLK..",
        ".................KKKKK..",
        "........................",
        "........................",
    ]

    GRID_RUN_2 = [
        "........................",
        "........................",
        "........PPPMMR..........",
        "......rPMMMMMR..........",
        ".....rrRMMKKKKKK........",
        "....rr..KKWWLLLLKK......",
        "........GKWLAAAALWKG....",
        ".....rrRgKLAKKKKNeKG....",
        "..rrrrRMMKLLAKKKEEK.....",
        ".rrrrRMMRKKDDAAAADK.....",
        "rrrrRMR..KKKSSSSSKK.....",
        ".rrrRR...KGGWGAKG.......",
        "..rr....BKgGGgLALKK.....",
        ".......BWKLWWLAAADSK....",
        "......BBgKLAADSSDKAK....",
        ".....BW.gKgGGGGGGKK.....",
        "....BB...KADMRMDAK......",
        ".........KDDKLLAAK......",
        ".........KAAKKWWK.......",
        ".........KWWK.KLAK......",
        ".........KLAK.KSDK......",
        "........KKDSK.KSSLK.....",
        ".......KLLSSK.KKKKK.....",
        ".......KKKKKK...........",
        "........................",
    ]

    GRID_RUN_3 = [
        "........................",
        "........PPPMM...........",
        ".....rrPMMMMMR..........",
        "....rrrRMMKKKKKK........",
        "...rrr..KKWWLLLLKK......",
        "........GKWLAAAALWKG....",
        "......rRgKLAKKKKNNKG....",
        "..rrrrRMMKLLAKKKEEK.....",
        ".rrrrRMPMKKDDAAAADK.....",
        "rrrrRMMRRKKKSSSSSKK.....",
        "rrrRMR...KGGWGAKG.......",
        ".rrRR...BKgGGgLALKK.....",
        "..r....BWKLWWLAAADSK....",
        "......BBgKLAADSSDKAAK...",
        ".....BW.gKgGGGGGGKKK....",
        "....BB...KADMRMDAK......",
        "...KK....KDDK.KLLAK.....",
        "........KLAAK..KWWK.....",
        ".......KWWK.....KLAK....",
        "......KLAK......KDSKK...",
        ".....KKSDK......KSSLAK..",
        "....KLLSSK......KKKKKK..",
        "....KKKKK...............",
        "........................",
        "........................",
    ]

    GRID_RUN_4 = [
        "........................",
        "........................",
        "........PPPMM...........",
        "......rPMMMMMRR.........",
        ".....rrRMMKKKKKK........",
        "....rr..KKWWLLLLKK......",
        "......r.GKWLAAAALWKG....",
        "...rrrRMgKLAKKKKNeKG....",
        ".rrrrRMMRKLLAKKKEEK.....",
        "rrrrRMMR.KKDDAAAADK.....",
        ".rrrRR...KKKSSSSSKK.....",
        "..rr.....KGGWGAKG.......",
        "........BKgGGgLALKK.....",
        ".......BWKLWWLAAADSK....",
        "......BBgKLAADSSDKAK....",
        ".....BW.gKgGGGGGGKK.....",
        "....BB...KADMRMDAK......",
        ".........KLAAKKDDK......",
        "..........KWWKKAAK......",
        ".........KLAK.KWLK......",
        "........KDSK..KAAK......",
        ".......KSSLK.KKDSK......",
        ".......KKKKK.KLLSSK.....",
        ".............KKKKKK.....",
        "........................",
    ]

    # =========================================================================
    # 3. SALTO ASCENDENTE Y CAÍDA LIBRE (24 x 25 -> 48 x 50 px)
    # =========================================================================
    GRID_JUMP_UP = [
        "...................W....",
        ".......PPPMM......BW....",
        ".....rPMMMMMR.....BB....",
        "....rrRMMKKKKKK..BW.....",
        "...rr..KKWWLLLLKKBB.....",
        "......GKWLAAAALWKGGG....",
        "......gKLAKKKKNNKKSg....",
        ".....rRKLLAKKKEEK.g.....",
        "....rrRKKDDAAAADKK......",
        "...rrrRKKKSSSSSKLLK.....",
        "..rrrRMMKGGWGAKGWWK.....",
        "..rrrRMRKgGGgLALKK......",
        ".rrrRMR.KLWWLAAAK.......",
        ".rrrRR..KLAADSSDK.......",
        ".rrRR...KgGGGGGGK.......",
        ".rrR....KADMRMDAK.......",
        "..r....KLLAK.KLLAK......",
        "..r...KWWK....KWWK......",
        "......KLAK....KAAK......",
        "......KSSK...KKDSK......",
        "......KKKK..KLLSSK......",
        "............KKKKKK......",
        "........................",
        "........................",
        "........................",
    ]

    GRID_FALL = [
        "..rr....PPPMM...........",
        "..rrr..PMMMMMR..........",
        "...rrrRMMMKKKKK.........",
        "...rrrrMMKWWLLLLKK......",
        "....rrrRKWLAAAALWKG.....",
        "....rrrRKLAKKKKNNKG.....",
        ".....rrRKLLAKKKEEK....W.",
        ".....rrrKKDDAAAADK...BW.",
        "......rrKKKSSSSSKK..BB..",
        "......rMKGGWGAKG...BW...",
        ".......MKgGGgLALKKGGG...",
        "........KLWWLAAADKSg....",
        "........KLAADSSDK.g.....",
        "........KgGGGGGGK.......",
        "........KADMRMDAK.......",
        ".......KLLAKRKLLAK......",
        "......KWWK....KWWK......",
        ".....KLAK......KLAK.....",
        ".....KDSK......KDSK.....",
        "....KSSLK......KSSLK....",
        "....KKKKK......KKKKK....",
        "........................",
        "........................",
        "........................",
        "........................",
    ]

    GRID_JUMP = GRID_JUMP_UP

    # =========================================================================
    # 4. WALL-SLIDE / AGARRE EN PARED (2 FRAMES, 24 x 25 -> 48 x 50 px)
    # En pared izquierda (mirando_derecha=True), col 5 es exactamente el borde del muro.
    # Cols 0..4 vacías para no penetrar el muro; guantelete y bota apoyados en col 5,
    # capa ondeando hacia arriba y visor mirando hacia la arena lista para saltar.
    # =========================================================================
    GRID_WALL_SLIDE_1 = [
        "........r..rR...........",
        ".......rr.rMMR..........",
        ".......rrrRMMPR.........",
        ".......rrrRMMMPP........",
        "......rrrrRKKKKKK.......",
        ".....KWWrrKWWLLLLKK.....",
        ".....KLAAKWLAAAALWKG....",
        ".....KSSAKLAKKKKNNKG....",
        ".....KKKKKLLAKKKEEK.....",
        "......KGGKDDAAAADK......",
        ".....KgGGgKKSSSSSK......",
        ".....KLWWLAAALGGWK......",
        ".....KLAADSSDKgGGg......",
        "......KgGGGGGGKLAK......",
        "......KADMRMDAKKSg......",
        ".....KKLDMRMDLKGGG......",
        ".....KWWKDDKDDK.BW......",
        ".....KSSK..KWWK..BB.....",
        ".....KKKK..KLAK...BW....",
        "...........KADK....BB...",
        "..........KKDSK.....W...",
        ".........KLLSSK.........",
        ".........KKKKKK.........",
        "........................",
        "........................",
    ]

    GRID_WALL_SLIDE_2 = [
        ".......rr...r...........",
        ".......rrr.rMR..........",
        "......rrrrRMMPR.........",
        "......rrrRMMMPPP........",
        "......rrrRRKKKKKK.......",
        ".....KWLrrKWWLLLLKK.....",
        ".....KLAAKWLAAAALWKG....",
        ".....KSSAKLAKKKKNeKG....",
        ".....KKKKKLLAKKKEEK.....",
        "......KGGKDDAAAADK......",
        ".....KgGGgKKSSSSSK......",
        ".....KLWWLAAALGGWK......",
        ".....KLAADSSDKgGGg......",
        "......KgGGGGGGKLAK......",
        "......KADMRMDAKKSg......",
        ".....KKLDMRMDLKGGG......",
        ".....KWWKDDKDDK.BW......",
        ".....KSSK..KWWK..BB.....",
        ".....KKKK..KLAK...BW....",
        "...........KADK....BB...",
        "..........KKDSK.....W...",
        ".........KLLSSK.........",
        ".........KKKKKK.........",
        "........................",
        "........................",
    ]

    # =========================================================================
    # 5. AGACHADO EN GUARDIA (2 FRAMES, 24 x 15 -> 48 x 30 px, offset -10, -8)
    # Filas 4..14 = 11 filas = 22 px exactos de hitbox agachada
    # =========================================================================
    GRID_CROUCH_1 = [
        "........................",
        ".......PPPMM............",
        ".....rPMMMMMR...........",
        "....rrRMMKKKKKK.........",
        "...rr..KKWWLLLLKK.......",
        "..rr..GKWLAAAALWKG......",
        "..r...gKLAKKKKNeKG......",
        ".....rRKLLAKKKEEK.......",
        "...rrrRKKGGWGAAADK.g....",
        "..rrrRMMKgGGgWWLALKGGG..",
        ".rrrrRMRKLAADSSSDKWWWWB.",
        ".rrrRRR.KgGGGGGGK.BBBB..",
        "..rrR...KADMRMDAK..G....",
        ".......KLLSSKKSSLAK.....",
        ".......KKKKKK.KKKKK.....",
    ]

    GRID_CROUCH_2 = [
        "........................",
        "......PPPMMR............",
        "....rPMMMMMRR...........",
        "...rrRMMMKKKKKK.........",
        "..rrr..KKWWLLLLKK.......",
        "..rr..GKWLAAAALWKG......",
        "..r...gKLAKKKKNNKG......",
        "....rrRKLLAKKKEEK.......",
        "..rrrrRKKGGWGAAADK.g....",
        ".rrrrRMMKgGGgWWLALKGGG..",
        ".rrrRMR.KLAADSSSDKBWWWW.",
        "..rrRR..KgGGGGGGK.BBBB..",
        "..rr....KADMRMDAK..G....",
        ".......KLLSSKKSSLAK.....",
        ".......KKKKKK.KKKKK.....",
    ]

    GRID_CROUCH = GRID_CROUCH_1

    # =========================================================================
    # 6. ATAQUE DE ESPADA (2 FASES + AGACHADO)
    # =========================================================================
    GRID_ATTACK_1 = [
        "........................",
        "........PPPMM...........",
        "......rPMMMMMR..........",
        ".....rrRMMKKKKKK........",
        "....rr..KKWWLLLLKK......",
        "........GKWLAAAALWKG....",
        "......r.gKLAKKKKNNKG....",
        "....rrR..KLLAKKKEEK.....",
        "..rrrRMM.KKDDAAAADK.....",
        ".rrrrRMR.KKKSSSSSKK..CC.",
        ".rrrRMR..KGGWGAKG..CCWWC",
        "..rrRR...KgGGgLALKGWWWWC",
        "..rr.....KLWWLAAAKGGBBBC",
        ".........KLAADSSDKG..CC.",
        ".........KgGGGGGGK......",
        ".........KADMRMDAK......",
        "........KLDMRMDLK.......",
        ".......KLLAK.KDDKK......",
        "......KWWK....KLAAK.....",
        "......KLAK.....KWWK.....",
        "......KADK.....KAAK.....",
        ".....KKDSK.....KDSKK....",
        "....KLLSSK.....KSSLAK...",
        "....KKKKKK.....KKKKKK...",
        "........................",
    ]

    GRID_ATTACK_2 = [
        "........................",
        "........................",
        "........PPPMMR..........",
        ".....rrPMMMMMR..........",
        "....rrrRMMKKKKKK........",
        "...rrr..KKWWLLLLKK......",
        "........GKWLAAAALWKG....",
        ".....rrRgKLAKKKKNNKG....",
        "...rrrRMMKLLAKKKEEK.....",
        "..rrrRMMRKKDDAAAADK.....",
        ".rrrrRMR.KKKSSSSSKK.....",
        ".rrrRR...KGGWGAKG.GWWWWW",
        "..rr.....KgGGgLALKCCCCCC",
        ".........KLWWLAAAKGBBBBB",
        ".........KLAADSSDK.G....",
        ".........KgGGGGGGK......",
        ".........KADMRMDAK......",
        "........KLLAK.KDDKK.....",
        ".......KWWK....KLAAK....",
        "......KLAK......KWWK....",
        "......KADK......KAAK....",
        ".....KKDSK......KDSKK...",
        "....KLLSSK......KSSLAK..",
        "....KKKKKK......KKKKKK..",
        "........................",
    ]

    GRID_ATTACK = GRID_ATTACK_1

    # Estocada vertical hacia abajo en el aire (S + Click Izquierdo, 24 x 25 -> 48 x 50 px)
    GRID_DIVE_ATTACK = [
        "........rr...rr.........",
        "........rrr.rrr.........",
        "........rrrrMMrr........",
        ".........rrrMMPR........",
        ".........rrRPPPM........",
        "........KKWWLLLLKK......",
        ".......GKWLAAAALWKG.....",
        ".......gKLAKKKKNNKG.....",
        "........KLLAKKKEEK......",
        "......KKGGDDAAAADGGKK...",
        ".....KGGWKgSSSSSgKWGGK..",
        ".....KgAAKLWWLAAALKAAg..",
        "......KSSKLAADSSDKSSK...",
        ".......KKKgGGGGGGKKK....",
        ".........KADKgKDAK......",
        "........KLLAGGGALLK.....",
        ".......KWWK.BWB.KWWK....",
        ".......KSSK.CWC.KSSK....",
        ".......KKKK.BWB.KKKK....",
        "............CWC.........",
        "............BWB.........",
        "............CWC.........",
        "............BWB.........",
        ".............W..........",
        ".............C..........",
    ]

    GRID_ATTACK_CROUCH = [
        "........................",
        ".......PPPMM............",
        ".....rPMMMMMR...........",
        "....rrRMMKKKKKK.........",
        "...rr..KKWWLLLLKK.......",
        "..rr..GKWLAAAALWKG......",
        "..r...gKLAKKKKNNKG......",
        "....rrRKLLAKKKEEK.......",
        "..rrrrRKKGGWGAAADK.GWWWW",
        ".rrrrRMMKgGGgWWLALKCCCCC",
        ".rrrRMR.KLAADSSSDK.GBBBB",
        "..rrRR..KgGGGGGGK..G....",
        "..rr....KADMRMDAK.......",
        ".......KLLSSKKSSLAK.....",
        ".......KKKKKK.KKKKK.....",
    ]

    # =========================================================================
    # 7. LANZAMIENTO DE BOOMERANG (DE PIE Y AGACHADO)
    # =========================================================================
    GRID_THROW = [
        "........................",
        "......PPPMM.............",
        "....rPMMMMMR............",
        "...rrRMMKKKKKK..........",
        "..rr..KKWWLLLLKK........",
        "......GKWLAAAALWKG......",
        "......gKLAKKKKNNKG......",
        "....rR.KLLAKKKEEK.......",
        "..rrrR.KKDDAAAADK..GGG..",
        ".rrrrRMKKKSSSSSKK.GWWWG.",
        ".rrrRMMKGGWGAKG...G..WG.",
        "..rrRMRKgGGgLALKK..GGG..",
        "..rrRR.KLWWLAAADSK......",
        "...r...KLAADSSDK........",
        ".......KgGGGGGGK........",
        ".......KADMRMDAK........",
        "......KLDMRMDLK.........",
        ".....KLLAK.KDDKK........",
        "....KWWK....KLAAK.......",
        "....KLAK.....KWWK.......",
        "....KADK.....KAAK.......",
        "...KKDSK.....KDSKK......",
        "..KLLSSK.....KSSLAK.....",
        "..KKKKKK.....KKKKKK.....",
        "........................",
    ]

    GRID_THROW_CROUCH = [
        "........................",
        "......PPPMM.............",
        "....rPMMMMMR............",
        "...rrRMMKKKKKK..........",
        "..rr..KKWWLLLLKK........",
        ".rr..GKWLAAAALWKG.......",
        ".r...gKLAKKKKNNKG..GGG..",
        "...rrRKLLAKKKEEK..GWWWG.",
        ".rrrrRKKGGWGAAADK.G..WG.",
        ".rrrRMMKgGGgWWLALK.GGG..",
        "..rrRMRKLAADSSSDK.......",
        "..rrR..KgGGGGGGK........",
        ".......KADMRMDAK........",
        "......KLLSSKKSSLAK......",
        "......KKKKKK.KKKKK......",
    ]

    # =========================================================================
    # 8. TOP-DOWN SELECTOR (16 x 16 -> 32 x 32 px, offset -2, -2)
    # =========================================================================
    GRID_TOP_DOWN_1 = [
        ".....PPPMMM.....",
        "....rPMMMMMr....",
        "...rKKKKKKKKr...",
        "..KKWWLLLLWWKK..",
        "..KWLAAAAAALWK..",
        ".GKLAKKKKKKALKW.",
        ".GKLKNNEEEENLKB.",
        ".gKLKKKKKKKKLKB.",
        "..KLLAAKKAAALKGG",
        ".rKGGAAKKAAAGGK.",
        ".rrKDDAAAAADDK..",
        ".rrRKKKKKKKKKr..",
        "..rrRMMRRMMRr...",
        "...rrrRRRRrr....",
        ".....GG..GG.....",
        "................",
    ]

    GRID_TOP_DOWN_2 = [
        "....PPPMMMM.....",
        "...rPMMMMMMr....",
        "...rKKKKKKKKr...",
        "..KKLLLLLLLLKK..",
        "..KWWAAAAAALWK..",
        ".GKLAKKKKKKALKB.",
        ".GKLKEENNNNELKW.",
        ".gKLKKKKKKKKLKB.",
        "..KLLAAKKAAALKGG",
        ".rKGGAAKKAAAGGK.",
        ".rrKDDAAAAADDK..",
        ".rrrKKKKKKKKKrr.",
        "..rrrMMRRMMRrr..",
        "...rrRRRRRRr....",
        ".....gG..Gg.....",
        "................",
    ]

    GRID_TOP_DOWN = GRID_TOP_DOWN_1

    @classmethod
    def obtener_offset_dibujo(cls, nombre_pose):
        """Retorna el desplazamiento (dx, dy) del lienzo visual respecto a (x, y) de la hitbox."""
        if nombre_pose.startswith("top_down"):
            return cls.OFFSET_TOP_DOWN
        return cls.OFFSET_COMBATE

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
            "idle": cls.GRID_IDLE_1,
            "idle_1": cls.GRID_IDLE_1,
            "idle_2": cls.GRID_IDLE_2,
            "idle_3": cls.GRID_IDLE_3,
            "idle_4": cls.GRID_IDLE_4,
            "run_1": cls.GRID_RUN_1,
            "run_2": cls.GRID_RUN_2,
            "run_3": cls.GRID_RUN_3,
            "run_4": cls.GRID_RUN_4,
            "jump": cls.GRID_JUMP_UP,
            "jump_up": cls.GRID_JUMP_UP,
            "fall": cls.GRID_FALL,
            "wall_slide": cls.GRID_WALL_SLIDE_1,
            "wall_slide_1": cls.GRID_WALL_SLIDE_1,
            "wall_slide_2": cls.GRID_WALL_SLIDE_2,
            "crouch": cls.GRID_CROUCH_1,
            "crouch_1": cls.GRID_CROUCH_1,
            "crouch_2": cls.GRID_CROUCH_2,
            "attack": cls.GRID_ATTACK_1,
            "attack_1": cls.GRID_ATTACK_1,
            "attack_2": cls.GRID_ATTACK_2,
            "attack_crouch": cls.GRID_ATTACK_CROUCH,
            "dive_attack": cls.GRID_DIVE_ATTACK,
            "throw": cls.GRID_THROW,
            "throw_crouch": cls.GRID_THROW_CROUCH,
            "top_down": cls.GRID_TOP_DOWN_1,
            "top_down_1": cls.GRID_TOP_DOWN_1,
            "top_down_2": cls.GRID_TOP_DOWN_2,
        }
        grid = mapa_grids.get(nombre_pose, cls.GRID_IDLE_1)
        img, mask = cls._compilar_grid(grid, escala=2)

        if not mirando_derecha:
            img = np.ascontiguousarray(img[:, ::-1])
            mask = np.ascontiguousarray(mask[:, ::-1])

        cls._CACHE[key] = (img, mask)
        return img, mask
