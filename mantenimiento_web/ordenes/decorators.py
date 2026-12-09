from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied


def requiere_rol(*roles_permitidos):
    """Exige autenticacion y pertenencia a alguno de los grupos indicados; lanza 403 si no aplica."""

    def decorador(vista_func):
        @wraps(vista_func)
        def _wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())

            if request.user.is_superuser:
                return vista_func(request, *args, **kwargs)

            grupos = set(request.user.groups.values_list("name", flat=True))
            if grupos.intersection(roles_permitidos):
                return vista_func(request, *args, **kwargs)

            raise PermissionDenied("No tienes permiso para acceder a esta seccion.")

        return _wrapped

    return decorador