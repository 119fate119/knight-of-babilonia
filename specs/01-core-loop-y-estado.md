# Spec 01: Core Loop y Estados del Juego

## Objetivo
Definir las transiciones de estado válidas para una sesión de **Knight of Babilonia** de forma determinista y verificable sin interfaz gráfica.

## Estados
- `INIT`: estado inicial antes de seleccionar personaje o laberinto.
- `READY`: personaje y laberinto seleccionados; partida lista para iniciar.
- `ACTIVE`: partida en curso; se aceptan acciones de movimiento y combate.
- `FINISHED`: partida terminada por victoria o derrota; no se aplican más acciones de combate/movimiento hasta reiniciar.

## Reglas y Criterios de Aceptación
1. No se puede pasar de `INIT` a `ACTIVE` sin tener un personaje y un laberinto válidos.
2. En `FINISHED`, cualquier intento de movimiento o ataque debe ser ignorado o rechazado sin alterar vida ni posición final.
3. Reiniciar desde `FINISHED` debe restaurar vida inicial y estado `READY` o `INIT` según corresponda.
