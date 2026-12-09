from django.conf import settings
from django.db import models


class PerfilTecnico(models.Model):
    """Vincula un usuario de Django (en SQLite) con IdTecnico de SQL Server."""

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="perfil_tecnico",
    )
    id_tecnico = models.IntegerField(unique=True)

    class Meta:
        db_table = "ordenes_perfil_tecnico"

    def __str__(self):
        return f"{self.usuario.username} -> IdTecnico {self.id_tecnico}"
class BitacoraAccion(models.Model):
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bitacora_acciones",
    )
    rol = models.CharField(max_length=40, blank=True, default="")
    accion = models.CharField(max_length=120)
    detalle = models.TextField(blank=True, default="")
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha", "-id"]
        verbose_name = "Bitácora de acción"
        verbose_name_plural = "Bitácoras de acciones"

    def __str__(self):
        return f"[{self.fecha:%Y-%m-%d %H:%M}] {self.usuario} ({self.rol}): {self.accion}"