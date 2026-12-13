from django.contrib import admin
from backend.models import Personaje, PersonajeSeleccionado, EstadisticaGlobal
# Register your models here.

admin.site.register(Personaje)
admin.site.register(PersonajeSeleccionado)
admin.site.register(EstadisticaGlobal)
