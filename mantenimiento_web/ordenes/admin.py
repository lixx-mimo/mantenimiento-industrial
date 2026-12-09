from django.contrib import admin

from .models import PerfilTecnico


@admin.register(PerfilTecnico)
class PerfilTecnicoAdmin(admin.ModelAdmin):
    list_display = ("id", "usuario", "id_tecnico")
    search_fields = ("usuario__username", "usuario__first_name", "id_tecnico")
    list_select_related = ("usuario",)