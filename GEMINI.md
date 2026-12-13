# Reglas Globales del Espacio de Trabajo (`/home/zeroone`)

Siempre que el usuario inicie una conversación con `agy` o hable sobre un tema, proyecto, materia o idea, **clasifica y guarda automáticamente** cualquier archivo, código, nota o documentación (`.md` modular) en la carpeta correspondiente dentro de `/home/zeroone/Projects/`:

## Estructura de Clasificación (`/home/zeroone/Projects`)

1. **`/home/zeroone/Projects/IA/`**
   - Sigue la jerarquía: `Concepto Principal` (`orquestadores/`, `modelos_y_tokens/`, `prompts_y_reglas/`) ➔ `Subclasificación Técnica` (ej. `delegacion_subagentes/`, `flujos_paralelos_workflows/`, `enjambres_multiagente/`) ➔ `Carpeta del Modelo/Ecosistema` (ej. `gemini_agy/`, `claude/`, `openai/`) ➔ `.md` modular.
   - Ver mapa completo en [README.md](file:///home/zeroone/Projects/IA/README.md).
2. **`/home/zeroone/Projects/proyecto bot automatizacion/`**
   - Todo lo relacionado con el bot de automatización (`inventory-bot-service`), arquitectura, flujos, scripts y su documentación.
3. **`/home/zeroone/Projects/universidad/`**
   - Materias universitarias clasificadas por semestre (ej. `cuarto semestre/`):
     - `diseño de software/`
     - `estadistica/`
     - `fisica mecanica/`
     - `sistema operativo/`
     - `taller de lenguaje de programacion/`
4. **`/home/zeroone/Projects/dron/`**
   - Proyectos, cálculos, control, firmware o documentación sobre drones.
5. **`/home/zeroone/Projects/electronica/`**
   - Circuitos, microcontroladores, sensores, diseño electrónico y pruebas de hardware.
6. **`/home/zeroone/Projects/temas generales/`**
   - Cualquier consulta, investigación, nota rápida, script suelto o tema que no encaje en las categorías anteriores.

## Identidad de GitHub del Usuario
- **Cuenta personal de GitHub:** **`119fate119`** (`https://github.com/119fate119` | `git@github.com:119fate119/<repo>.git`).
- **Importante:** La cuenta `mistlxrd` (presente en el remoto de `inventory-bot-service`) es de un amigo/colaborador y **nunca** debe asumirse como la cuenta del usuario.

## Comportamiento Esperado del Agente
- **Pregunta primero antes de actuar:** Si el usuario hace una pregunta o plantea una idea, primero da tu opinión y análisis antes de crear, editar o borrar archivos.
- Mantén archivos `.md` modulares dentro de cada carpeta para documentar el avance sin mezclar contextos.
- Cuando el usuario quiera explicaciones línea por línea de muchos archivos de código, propón o delega la generación de guías `.md` a subagentes o workflows con modelo `flash` / `flash_lite` para no inflar el contexto principal del modelo grande.
