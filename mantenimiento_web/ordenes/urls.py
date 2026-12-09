from django.urls import path
from . import views

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("registro/", views.registro, name="registro"),
    path("supervisor/ordenes", views.supervisor_ordenes, name="supervisor_ordenes"),
    path("supervisor/ordenes/abrir", views.supervisor_abrir_orden, name="supervisor_abrir_orden"),
    path(
        "supervisor/ordenes/<int:id_orden>/asignar",
        views.supervisor_asignar_tecnico,
        name="supervisor_asignar_tecnico",
    ),
    path(
        "supervisor/ordenes/<int:id_orden>/priorizar",
        views.supervisor_priorizar_orden,
        name="supervisor_priorizar_orden",
    ),
    path(
        "supervisor/ordenes/<int:id_orden>/notas",
        views.supervisor_notas_orden,
        name="supervisor_notas_orden",
    ),
    path("supervisor/historial", views.supervisor_historial, name="supervisor_historial"),
    path("supervisor/reportes", views.supervisor_reportes, name="supervisor_reportes"),
    path("administrador/cuentas", views.administrador_cuentas, name="administrador_cuentas"),
    path(
        "administrador/catalogos",
        views.administrador_catalogos,
        name="administrador_catalogos",
    ),
    path(
        "administrador/catalogos/areas/crear",
        views.crear_area,
        name="crear_area",
    ),
    path(
        "administrador/catalogos/equipos/registrar",
        views.registrar_equipo,
        name="registrar_equipo",
    ),
    path(
        "administrador/catalogos/tecnicos/crear",
        views.crear_tecnico,
        name="crear_tecnico",
    ),
    path(
        "administrador/catalogos/tecnicos/estado",
        views.cambiar_estado_tecnico,
        name="cambiar_estado_tecnico",
    ),
    path(
        "administrador/catalogos/repuestos/registrar",
        views.registrar_repuesto,
        name="registrar_repuesto",
    ),
    path(
        "administrador/catalogos/inventario/ajustar",
        views.ajustar_existencia,
        name="ajustar_existencia",
    ),
    path(
        "administrador/catalogos/areas/eliminar",
        views.eliminar_area,
        name="eliminar_area",
    ),
    path(
        "administrador/catalogos/equipos/eliminar",
        views.eliminar_equipo,
        name="eliminar_equipo",
    ),
    path(
        "administrador/catalogos/repuestos/eliminar",
        views.eliminar_repuesto,
        name="eliminar_repuesto",
    ),
    path(
        "administrador/catalogos/tecnicos/eliminar",
        views.eliminar_tecnico,
        name="eliminar_tecnico",
    ),
    path(
        "administrador/bitacora",
        views.administrador_bitacora,
        name="administrador_bitacora",
    ),
    path(
        "tecnico/ordenes",
        views.tecnico_ordenes,
        name="tecnico_ordenes",
    ),
    path(
        "tecnico/ordenes/<int:id_orden>/cerrar",
        views.tecnico_cerrar_orden,
        name="tecnico_cerrar_orden",
    ),
]
