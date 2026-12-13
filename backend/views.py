"""Vistas HTTP del juego: tablero directo, stream MJPEG e inputs de baja latencia."""

from django.http import HttpResponse, JsonResponse, StreamingHttpResponse
from django.shortcuts import render
from backend.generar_imagen.MotorTiempoReal import MOTOR_GLOBAL


def stream_juego(request):
    return StreamingHttpResponse(
        MOTOR_GLOBAL.generador_stream_mjpeg(),
        content_type="multipart/x-mixed-replace; boundary=frame",
    )


def input_tecla(request):
    tecla = request.GET.get("tecla", "")
    accion = request.GET.get("accion", "down")
    raw_x = request.GET.get("x")
    raw_y = request.GET.get("y")
    try:
        x = float(raw_x) if raw_x is not None else None
        y = float(raw_y) if raw_y is not None else None
    except (TypeError, ValueError):
        x, y = None, None
    MOTOR_GLOBAL.actualizar_input(tecla, accion, x=x, y=y)
    return JsonResponse({"ok": True})


def generar_imagen(request):
    tecla = request.GET.get("tecla", "").lower().strip()
    if tecla:
        frame_bytes = MOTOR_GLOBAL.ejecutar_tick_y_renderizar(tecla_puntual=tecla)
    else:
        MOTOR_GLOBAL.iniciar_productor()
        frame_bytes, _ = MOTOR_GLOBAL.obtener_ultimo_frame(timeout=0.5)
    if frame_bytes is None:
        return HttpResponse("Error al generar fotograma", status=500)
    return HttpResponse(frame_bytes, content_type="image/jpeg")


def tablero(request):
    return render(request, "tablero.html")
