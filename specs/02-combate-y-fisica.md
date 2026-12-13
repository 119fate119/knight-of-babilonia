# Spec 02: Combate, Vida y Límites

## Objetivo
Establecer reglas puras y libres de efectos secundarios visuales para vida, daño y límites espaciales.

## Reglas y Criterios de Aceptación
1. La vida (`hp`) nunca puede bajar de `0` (clamp en `0`).
2. Un daño negativo o cero no debe curar ni aumentar la vida actual; debe tratarse como `0` de daño efectivo.
3. Una entidad con `hp == 0` está derrotada (`is_alive == False`) y no puede ejecutar ataques.
4. Las coordenadas o pasos dentro del tablero/laberinto deben respetar los límites definidos (nunca salir de `[0, ancho)` o `[0, alto)`).
