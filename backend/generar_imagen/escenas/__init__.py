from backend.generar_imagen.escenas.base import ArenaCombateBase, DificultadBase
from backend.generar_imagen.escenas.dificil import DificultadDificil
from backend.generar_imagen.escenas.facil import DificultadFacil
from backend.generar_imagen.escenas.normal import DificultadNormal

REGISTRO_DIFICULTADES = {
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
    "REGISTRO_DIFICULTADES",
]
