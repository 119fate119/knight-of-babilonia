"""URL configuration for juego project."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path

from backend.views import (
    generar_imagen,
    input_tecla,
    stream_juego,
    tablero,
)

urlpatterns = [
    path('', tablero, name='home'),
    path('admin/', admin.site.urls),
    path('api/generar-imagen', generar_imagen, name='generar_imagen'),
    path('api/stream-juego', stream_juego, name='stream_juego'),
    path('api/input-tecla', input_tecla, name='input_tecla'),
    path('tablero', tablero, name='tablero'),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
