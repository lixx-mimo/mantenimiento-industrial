def rol_actual(request):
    usuario = request.user
    if not usuario.is_authenticated:
        return {"rol": None}
    if usuario.is_superuser:
        return {"rol": "Administrador"}
    grupos = set(usuario.groups.values_list("name", flat=True))
    for rol in ("Administrador", "Supervisor", "Tecnico"):
        if rol in grupos:
            return {"rol": rol}
    return {"rol": None}