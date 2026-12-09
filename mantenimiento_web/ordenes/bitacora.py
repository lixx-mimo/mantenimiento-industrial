import logging
from .models import BitacoraAccion

logger = logging.getLogger(__name__)


def _obtener_rol(request):
    if not request or not getattr(request, "user", None) or not request.user.is_authenticated:
        return ""

    # 1. Revisar si el rol está guardado en sesión
    rol_sesion = request.session.get("rol") or request.session.get("role")
    if rol_sesion:
        return str(rol_sesion)

    # 2. Revisar atributo directo en user o perfil
    for attr in ("rol", "role"):
        val = getattr(request.user, attr, None)
        if val:
            return str(val)

    perfil = getattr(request.user, "perfiltecnico", None) or getattr(request.user, "perfil", None)
    if perfil:
        for attr in ("rol", "role"):
            val = getattr(perfil, attr, None)
            if val:
                return str(val)

    # 3. Revisar grupos de Django o superusuario
    grupos = list(request.user.groups.values_list("name", flat=True))
    if grupos:
        return ", ".join(grupos)
    if request.user.is_superuser:
        return "Administrador"

    return ""


def registrar_bitacora(request, accion, detalle=""):
    try:
        usuario = None
        if request and getattr(request, "user", None) and request.user.is_authenticated:
            usuario = request.user

        rol = _obtener_rol(request)

        return BitacoraAccion.objects.create(
            usuario=usuario,
            rol=rol[:40],
            accion=str(accion)[:120],
            detalle=str(detalle) if detalle is not None else "",
        )
    except Exception as exc:
        logger.exception("No se pudo registrar en bitácora (%s): %s", accion, exc)
        return None