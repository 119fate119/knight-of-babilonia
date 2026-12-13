from backend.generar_imagen.escenas.base import ArenaCombateBase, DificultadBase
from backend.generar_imagen.escenas.dificil import DificultadDificil
from backend.generar_imagen.escenas.facil import DificultadFacil
from backend.generar_imagen.escenas.normal import DificultadNormal
from backend.generar_imagen.escenas.tutorial import DificultadTutorial

REGISTRO_DIFICULTADES = {
    "tutorial": DificultadTutorial(),
    "facil": DificultadFacil(),
    "normal": DificultadNormal(),
    "dificil": DificultadDificil(),
}

__all__ = [
    "ArenaCombateBase",
    "DificultadBase",
    "DificultadDificil",
    "DificultadFacil",
    "DificultadNormal",
    "DificultadTutorial",
    "REGISTRO_DIFICULTADES",
]
