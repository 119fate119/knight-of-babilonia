# Knight of Babilonia / Discretizando el tiempo continuo

Juego de plataformas y combate 2D basado en un flujo web con Django, Pygame/OpenCV y streaming de frames mediante MJPEG.

## Requisitos

- Docker y Docker Compose
- Puerto `8000` disponible para la aplicación
- Puerto `5432` disponible para PostgreSQL si se accede desde el host

## Ejecución con Docker

Desde la raíz del proyecto:

```bash
docker compose up -d --build
```

Abra `http://localhost:8000/tablero`.

Para ver los servicios activos:

```bash
docker compose ps
```

Para detener el proyecto:

```bash
docker compose down
```

Los datos de PostgreSQL se conservan en el volumen Docker `db_data`.

## Configuración de base de datos

Docker Compose usa PostgreSQL mediante:

```text
postgres://alumno:ldp@db:5432/postgres
```

Si la conexión falla desde fuera de Docker, revise el contenedor `db`, las credenciales y el nombre del servicio. También puede cambiar temporalmente `db` por `localhost` o por el nombre del host configurado por el entorno.

## Controles

- `W`, `A`, `S`, `D`: movimiento en el selector y movimiento, agacharse o mirar hacia arriba en combate.
- Barra espaciadora: salto.
- `S` durante el combate: agacharse.
- `Q`: activar escudo.
- `E`: congelar el tiempo y entrar en modo táctico de muros.
- `R`: reiniciar el modo táctico o regenerar el set de muros según el contexto.
- `Enter`: volver al selector desde una escena o confirmar algunos reinicios.
- Click izquierdo: espadazo o colocar/arrastrar un muro en el modo táctico.
- Click derecho: lanzar boomerang o rotar un muro en el modo táctico.

## Modos

- **Tutorial:** guía jugable de movimiento, paredes, salto, ataque y boomerang.
- **Normal:** combate jugable contra el jefe normal y sus distintas fases.
- **Fácil:** actualmente muestra una pantalla informativa de victoria irónica; todavía no contiene una arena independiente.
- **Difícil:** actualmente está deshabilitado por mantenimiento y muestra una pantalla de aviso; todavía no contiene una arena independiente.

Al pisar el botón correspondiente dentro del laberinto se entra en el modo seleccionado.

## Arquitectura breve

1. Django administra las rutas HTTP y entrega el tablero HTML.
2. El navegador obtiene los frames desde el endpoint de streaming MJPEG.
3. `MOTOR_GLOBAL` mantiene el estado del juego, el jugador, las escenas y los muros activos.
4. Las escenas generan frames con Pygame/OpenCV y los devuelve al navegador en tiempo real.

Las entradas principales son:

- `juego/urls.py`: rutas web y API de entrada.
- `backend/generar_imagen/MotorTiempoReal.py`: motor principal y ciclo de actualización/renderizado.
- `backend/generar_imagen/LaberintoSelector.py`: laberinto y selección de modos.
- `backend/generar_imagen/escenas/`: tutorial y modos de dificultad.
- `backend/generar_imagen/combate/`: ataques, escudo, boomerang y muros tácticos.
- `backend/generar_imagen/jefes/JefeNormal.py`: comportamiento del jefe normal.

## Estado persistente del prototipo

Este proyecto es un prototipo. El estado jugable, la posición del jugador, la escena activa y parte del contador de muertes se mantienen en memoria mientras el proceso del motor está activo.

También existe una estadística global en PostgreSQL y el motor intenta sincronizar y registrar las muertes. En caso de que el prototipo se reinicie o no pueda acceder a la base de datos, el estado operativo puede volver a su valor inicial o continuar temporalmente en memoria sin garantizar una persistencia completa.

Por ahora no se debe considerar que exista aislamiento avanzado de partidas entre usuarios ni persistencia duradera completa de todos los elementos del juego.

## Pruebas

Con Django disponible en el entorno local:

```bash
python manage.py check
python manage.py test backend
```

## Migraciones

Con Django disponible en el entorno local:

```bash
python manage.py makemigrations --check --dry-run
python manage.py migrate
```