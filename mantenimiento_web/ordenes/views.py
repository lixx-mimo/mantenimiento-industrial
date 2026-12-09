from datetime import datetime
from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from . import db
from .db import ESTADOS_ORDEN, ErrorNegocio
from .decorators import requiere_rol
from django.contrib.auth.decorators import login_required

from django.contrib.auth.models import Group, User
from django.db import IntegrityError, transaction

from .models import PerfilTecnico
from .models import BitacoraAccion, PerfilTecnico
from .forms import AdminCrearCuentaForm, AdminResetPasswordForm, RegistroCuentaForm
from django.core.exceptions import PermissionDenied, ValidationError
from .bitacora import registrar_bitacora
from .validaciones import LIMITE_INVENTARIO, MENSAJE_LIMITE, limpiar_texto

@requiere_rol("Supervisor")
def supervisor_ordenes(request):
    estado = request.GET.get("estado", "").strip()
    if estado not in ESTADOS_ORDEN:
        estado = ""

    try:
        ordenes = db.listar_ordenes(estado=estado or None)
        equipos = db.listar_equipos()
        tecnicos = db.listar_tecnicos(solo_activos=True)
    except ErrorNegocio as exc:
        messages.error(request, str(exc))
        ordenes, equipos, tecnicos = [], [], []

    contexto = {
        "ordenes": ordenes,
        "equipos": equipos,
        "tecnicos": tecnicos,
        "estado_actual": estado,
        "estados_validos": ESTADOS_ORDEN,
    }
    return render(request, "ordenes/supervisor_ordenes.html", contexto)



def _prioridad_valida(valor):
    prioridad = int(valor)
    if not 1 <= prioridad <= 5:
        raise ValueError("Prioridad fuera de rango")
    return prioridad
@require_POST
@requiere_rol("Supervisor")
def supervisor_abrir_orden(request):
    try:
        id_equipo = int(request.POST.get("id_equipo", ""))
        prioridad = _prioridad_valida(request.POST.get("prioridad", "3"))
        folio = db.abrir_orden(id_equipo, prioridad)
        messages.success(request, f"Orden abierta correctamente. Folio: {folio}")
        registrar_bitacora(
            request,
            "Abrir orden",
            f"Folio {folio} en equipo {id_equipo} con prioridad {prioridad}",
        )
    except (ValueError, TypeError):
        messages.error(request, "Debes seleccionar un equipo y una prioridad valida (1 a 5).")
    except ErrorNegocio as exc:
        messages.error(request, str(exc))
    return redirect("supervisor_ordenes")

def _etiqueta_orden(id_orden):
    try:
        orden = db.obtener_orden(id_orden)
        if orden and orden.get("Folio") is not None:
            return f"folio {orden['Folio']}"
    except ErrorNegocio:
        pass
    return f"orden #{id_orden}"
@require_POST
@requiere_rol("Supervisor")
def supervisor_asignar_tecnico(request, id_orden):
    try:
        id_tecnico = int(request.POST.get("id_tecnico", ""))
        db.asignar_tecnico(id_orden, id_tecnico)
        messages.success(request, f"Tecnico asignado a la {_etiqueta_orden(id_orden)}.")
        registrar_bitacora(
            request,
            "Asignar técnico",
            f"{_etiqueta_orden(id_orden).capitalize()} asignada a técnico #{id_tecnico}",
        )
    except (ValueError, TypeError):
        messages.error(request, "Debes seleccionar un tecnico valido.")
    except ErrorNegocio as exc:
        messages.error(request, str(exc))
    return redirect("supervisor_ordenes")


@require_POST
@requiere_rol("Supervisor")
def supervisor_priorizar_orden(request, id_orden):
    try:
        prioridad = _prioridad_valida(request.POST.get("prioridad", ""))
        db.priorizar_orden(id_orden, prioridad)
        messages.success(request, f"Prioridad actualizada en la {_etiqueta_orden(id_orden)}.")
        registrar_bitacora(
            request,
            "Cambiar prioridad",
            f"{_etiqueta_orden(id_orden).capitalize()} actualizada a prioridad {prioridad}",
        )
    except (ValueError, TypeError):
        messages.error(request, "La prioridad debe ser un numero entre 1 y 5.")
    except ErrorNegocio as exc:
        messages.error(request, str(exc))
    return redirect("supervisor_ordenes")


@requiere_rol("Supervisor")
def supervisor_notas_orden(request, id_orden):
    try:
        notas = db.notas_descifradas(id_orden)
    except ErrorNegocio as exc:
        messages.error(request, str(exc))
        notas = []

    return render(
        request,
        "ordenes/supervisor_notas.html",
        {"id_orden": id_orden, "notas": notas},
    )


@requiere_rol("Supervisor")
def supervisor_historial(request):
    codigo_equipo = request.GET.get("codigo_equipo", "").strip()
    try:
        equipos = db.listar_equipos()
        if not codigo_equipo and equipos:
            codigo_equipo = equipos[0]["Codigo"]
        ordenes = db.historial_equipo(codigo_equipo) if codigo_equipo else []
    except ErrorNegocio as exc:
        messages.error(request, str(exc))
        equipos, ordenes = [], []

    return render(
        request,
        "ordenes/supervisor_historial.html",
        {
            "equipos": equipos,
            "codigo_actual": codigo_equipo,
            "ordenes": ordenes,
        },
    )


@requiere_rol("Supervisor")
def supervisor_reportes(request):
    anio_raw = request.GET.get("anio", "").strip()
    anio_actual = datetime.now().year
    try:
        anio = int(anio_raw) if anio_raw else anio_actual
    except ValueError:
        anio = anio_actual

    try:
        ranking = db.reporte_ranking_equipos()
        fallas_area = db.reporte_fallas_por_area()
        matriz_pivot = db.reporte_matriz_pivot(anio)
    except ErrorNegocio as exc:
        messages.error(request, str(exc))
        ranking, fallas_area, matriz_pivot = [], [], []

    columnas_pivot = list(matriz_pivot[0].keys()) if matriz_pivot else []
    filas_pivot = [list(fila.values()) for fila in matriz_pivot]

    return render(
        request,
        "ordenes/supervisor_reportes.html",
        {
            "anio": anio,
            "ranking": ranking,
            "fallas_area": fallas_area,
            "columnas_pivot": columnas_pivot,
            "filas_pivot": filas_pivot,
        },
    )
@login_required
def inicio(request):
    if request.user.is_superuser:
        return redirect("administrador_cuentas")
    grupos = set(request.user.groups.values_list("name", flat=True))
    if "Administrador" in grupos:
        return redirect("administrador_cuentas")
    if "Supervisor" in grupos:
        return redirect("supervisor_ordenes")
    if "Tecnico" in grupos:
        return redirect("tecnico_ordenes")
    return render(request, "ordenes/inicio.html")
def registro(request):
    if request.user.is_authenticated:
        return redirect("inicio")

    if request.method == "POST":
        form = RegistroCuentaForm(request.POST)
        if form.is_valid():
            tipo = form.cleaned_data["tipo"]
            nombre_completo = form.cleaned_data["nombre_completo"]
            username = form.cleaned_data["username"]
            correo = (form.cleaned_data.get("correo") or "").strip()
            password = form.cleaned_data["password1"]

            try:
                with transaction.atomic():
                    usuario = User.objects.create_user(
                        username=username,
                        password=password,
                        email=correo if tipo == RegistroCuentaForm.TIPO_TECNICO else "",
                        first_name=nombre_completo[:150],
                    )
                    grupo = Group.objects.get(name=tipo)
                    usuario.groups.add(grupo)

                    id_tecnico = db.registrar_usuario(
                        nombre_usuario=username,
                        nombre_completo=nombre_completo,
                        rol=tipo,
                        correo=correo if tipo == RegistroCuentaForm.TIPO_TECNICO else None,
                    )

                    if tipo == RegistroCuentaForm.TIPO_TECNICO:
                        PerfilTecnico.objects.create(
                            usuario=usuario,
                            id_tecnico=id_tecnico,
                        )

                messages.success(request, "Cuenta creada")
                return redirect("login")
            except ErrorNegocio as exc:
                messages.error(request, str(exc))
            except IntegrityError:
                messages.error(request, "Ese nombre de usuario ya está registrado.")
    else:
        form = RegistroCuentaForm()

    return render(request, "ordenes/registro.html", {"form": form})

@requiere_rol("Administrador")
def administrador_cuentas(request):

    form_crear = AdminCrearCuentaForm()
    form_reset = AdminResetPasswordForm()

    if request.method == "POST":
        accion = request.POST.get("accion", "").strip()

        if accion == "crear":
            form_crear = AdminCrearCuentaForm(request.POST)
            if form_crear.is_valid():
                rol = form_crear.cleaned_data["rol"]
                nombre_completo = form_crear.cleaned_data["nombre_completo"]
                username = form_crear.cleaned_data["username"]
                correo = (form_crear.cleaned_data.get("correo") or "").strip()
                password = form_crear.cleaned_data["password1"]

                try:
                    with transaction.atomic():
                        usuario = User.objects.create_user(
                            username=username,
                            password=password,
                            email=correo if rol == AdminCrearCuentaForm.ROL_TECNICO else "",
                            first_name=nombre_completo[:150],
                            is_staff=(rol == AdminCrearCuentaForm.ROL_ADMIN),
                        )
                        grupo, _ = Group.objects.get_or_create(name=rol)
                        usuario.groups.add(grupo)

                        id_tecnico = db.registrar_usuario(
                            nombre_usuario=username,
                            nombre_completo=nombre_completo,
                            rol=rol,
                            correo=correo if rol == AdminCrearCuentaForm.ROL_TECNICO else None,
                        )

                        if rol == AdminCrearCuentaForm.ROL_TECNICO:
                            PerfilTecnico.objects.create(
                                usuario=usuario,
                                id_tecnico=id_tecnico,
                            )

                    messages.success(request, f"Cuenta '{username}' creada correctamente.")
                    registrar_bitacora(
                        request,
                        "Crear cuenta",
                        f"Cuenta '{username}' creada con rol '{rol}'",
                    )
                    return redirect("administrador_cuentas")
                except ErrorNegocio as exc:
                    messages.error(request, str(exc))
                except IntegrityError:
                    messages.error(request, "Ese nombre de usuario ya está registrado.")
            else:
                for campo, errores in form_crear.errors.items():
                    for err in errores:
                        if "ya existe" in str(err).lower() or "exists" in str(err).lower():
                            messages.error(request, "El usuario ya está registrado.")
                        else:
                            messages.error(request, err)

        elif accion == "cambiar_estado":
            nombre_usuario = (request.POST.get("nombre_usuario") or "").strip()
            nuevo_activo = request.POST.get("nuevo_activo") == "1"

            if not nombre_usuario:
                messages.error(request, "Usuario no especificado.")
            elif nombre_usuario == request.user.username and not nuevo_activo:
                messages.error(request, "No puedes desactivar tu propia cuenta.")
            else:
                usuario_obj = User.objects.filter(username__iexact=nombre_usuario).first()
                if not usuario_obj:
                    messages.error(request, "El usuario no existe en Django.")
                else:
                    try:
                        with transaction.atomic():
                            usuario_obj.is_active = nuevo_activo
                            usuario_obj.save(update_fields=["is_active"])
                            db.cambiar_estado_usuario(nombre_usuario, nuevo_activo)

                        estado_texto = "activada" if nuevo_activo else "desactivada"
                        messages.success(request, f"Cuenta '{nombre_usuario}' {estado_texto}.")
                        registrar_bitacora(
                            request,
                            "Cambiar estado de cuenta",
                            f"Cuenta '{nombre_usuario}' {estado_texto}",
                        )
                    except ErrorNegocio as exc:
                        messages.error(request, str(exc))
            return redirect("administrador_cuentas")

        elif accion == "eliminar":
            nombre_usuario = (request.POST.get("nombre_usuario") or "").strip()

            if not nombre_usuario:
                messages.error(request, "Usuario no especificado.")
            elif nombre_usuario.lower() == request.user.username.lower():
                messages.error(request, "No puedes eliminar tu propia cuenta.")
            else:
                try:
                    db.eliminar_usuario(nombre_usuario)
                    User.objects.filter(username__iexact=nombre_usuario).delete()
                    messages.success(request, f"Cuenta '{nombre_usuario}' eliminada definitivamente.")
                    registrar_bitacora(
                        request,
                        "Eliminar cuenta",
                        f"Cuenta '{nombre_usuario}' eliminada definitivamente",
                    )
                except ErrorNegocio as exc:
                    messages.error(request, str(exc))
            return redirect("administrador_cuentas")

        elif accion == "reset_password":
            form_reset = AdminResetPasswordForm(request.POST)
            if form_reset.is_valid():
                nombre_usuario = (form_reset.cleaned_data.get("username") or "").strip()
                nueva_clave = form_reset.cleaned_data["nueva_password1"]
                usuario_obj = User.objects.filter(username__iexact=nombre_usuario).first()
                if not usuario_obj:
                    messages.error(request, "El usuario no existe en Django.")
                else:
                    usuario_obj.set_password(nueva_clave)
                    usuario_obj.save(update_fields=["password"])
                    messages.success(request, f"Contraseña actualizada para '{nombre_usuario}'.")
                    registrar_bitacora(
                        request,
                        "Restablecer contraseña",
                        f"Contraseña restablecida para '{nombre_usuario}'",
                    )
                    return redirect("administrador_cuentas")

    try:
        cuentas_sql = db.listar_usuarios_app()
    except ErrorNegocio as exc:
        messages.error(request, str(exc))
        cuentas_sql = []

    usuarios_django = {u.username.lower(): u for u in User.objects.all()}
    cuentas = []
    for fila in cuentas_sql:
        nombre_u = fila.get("NombreUsuario", "")
        u_dj = usuarios_django.get(nombre_u.lower())
        cuentas.append({
            **fila,
            "is_active_django": u_dj.is_active if u_dj else None,
            "es_propia": nombre_u == request.user.username,
        })

    return render(
        request,
        "ordenes/administrador_cuentas.html",
        {
            "cuentas": cuentas,
            "form_crear": form_crear,
            "form_reset": form_reset,
        },
    )
@requiere_rol("Administrador")
def administrador_catalogos(request):
    try:
        areas = db.listar_areas()
        equipos = db.listar_equipos()
        tecnicos = db.listar_tecnicos(solo_activos=False)
        repuestos = db.listar_repuestos()
    except ErrorNegocio as exc:
        messages.error(request, str(exc))
        areas, equipos, tecnicos, repuestos = [], [], [], []

    return render(
        request,
        "ordenes/administrador_catalogos.html",
        {
            "areas": areas,
            "equipos": equipos,
            "tecnicos": tecnicos,
            "repuestos": repuestos,
        },
    )


@require_POST
@requiere_rol("Administrador")
def crear_area(request):
    try:
        nombre = limpiar_texto(request.POST.get("nombre"), "nombre del área")
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
        return redirect("administrador_catalogos")

    try:
        db.crear_area(nombre)
        messages.success(request, f"Área '{nombre}' creada correctamente.")
        registrar_bitacora(request, "Crear área", f"Área '{nombre}' creada")
    except ErrorNegocio as exc:
        messages.error(request, str(exc))

    return redirect("administrador_catalogos")


@require_POST
@requiere_rol("Administrador")
def registrar_equipo(request):
    try:
        id_area = int(request.POST.get("id_area", ""))
        codigo = db.registrar_equipo(id_area)
        messages.success(request, f"Equipo registrado correctamente. Código generado: {codigo}")
        registrar_bitacora(request, "Registrar equipo", f"Código {codigo} en área #{id_area}")
    except (ValueError, TypeError):
        messages.error(request, "Debes seleccionar un área válida.")
    except ErrorNegocio as exc:
        messages.error(request, str(exc))

    return redirect("administrador_catalogos")


@require_POST
@requiere_rol("Administrador")
def crear_tecnico(request):
    nombre = (request.POST.get("nombre") or "").strip()
    correo = (request.POST.get("correo") or "").strip()
    username = (request.POST.get("username") or "").strip()
    password = request.POST.get("password") or ""

    if nombre:
        try:
            nombre = limpiar_texto(nombre, "nombre del técnico")
        except ValidationError as exc:
            messages.error(request, exc.messages[0])
            return redirect("administrador_catalogos")

    if not nombre or not correo or not username or not password:
        messages.error(
            request,
            "Nombre, correo, usuario y contraseña son obligatorios para crear el técnico y su cuenta.",
        )
        return redirect("administrador_catalogos")

    if len(password) < 8:
        messages.error(request, "La contraseña debe tener al menos 8 caracteres.")
        return redirect("administrador_catalogos")

    if User.objects.filter(username__iexact=username).exists():
        messages.error(request, "Ese nombre de usuario ya existe en el sistema.")
        return redirect("administrador_catalogos")

    id_tecnico = None
    try:
        id_tecnico = db.registrar_usuario(username, nombre, "Tecnico", correo)
    except ErrorNegocio as exc:
        messages.error(request, str(exc))
        return redirect("administrador_catalogos")

    try:
        with transaction.atomic():
            user = User.objects.create_user(
                username=username,
                email=correo,
                password=password,
                first_name=nombre,
                is_active=True,
            )
            grupo_tecnico, _ = Group.objects.get_or_create(name="Tecnico")
            user.groups.add(grupo_tecnico)
            if id_tecnico is not None:
                PerfilTecnico.objects.create(usuario=user, id_tecnico=id_tecnico)
    except Exception as exc:
        # Si la cuenta de Django falla, se deshace el registro en SQL Server
        try:
            db.eliminar_usuario(username)
        except ErrorNegocio:
            pass
        if isinstance(exc, IntegrityError):
            messages.error(request, "Ese nombre de usuario ya está registrado.")
        else:
            messages.error(request, f"No se pudo crear la cuenta del técnico: {exc}")
        return redirect("administrador_catalogos")

    messages.success(
        request,
        f"Técnico '{nombre}' creado y vinculado con cuenta '{username}' (ID técnico: {id_tecnico}).",
    )
    registrar_bitacora(
        request,
        "Crear técnico y cuenta",
        f"Técnico '{nombre}' y usuario '{username}' (ID técnico: {id_tecnico})",
    )
    return redirect("administrador_catalogos")


@require_POST
@requiere_rol("Administrador")
def cambiar_estado_tecnico(request):
    try:
        id_tecnico = int(request.POST.get("id_tecnico", ""))
        activo_raw = request.POST.get("activo", "").strip()
        if activo_raw not in ("0", "1"):
            raise ValueError("Estado inválido")
        activo = activo_raw == "1"

        perfil = (
            PerfilTecnico.objects.select_related("usuario")
            .filter(id_tecnico=id_tecnico)
            .first()
        )
        cuentas_sql = db.listar_usuarios_app()
        cuenta_sql = next(
            (c for c in cuentas_sql if c.get("IdTecnico") == id_tecnico),
            None,
        )

        if cuenta_sql and cuenta_sql.get("NombreUsuario"):
            nombre_usuario = cuenta_sql["NombreUsuario"]
            db.cambiar_estado_usuario(nombre_usuario, activo)

            usuario_django = perfil.usuario if perfil else None
            if usuario_django is None:
                usuario_django = User.objects.filter(username__iexact=nombre_usuario).first()
            if usuario_django is not None:
                usuario_django.is_active = activo
                usuario_django.save(update_fields=["is_active"])
        else:
            db.cambiar_estado_tecnico(id_tecnico, activo)
            if perfil and perfil.usuario:
                perfil.usuario.is_active = activo
                perfil.usuario.save(update_fields=["is_active"])

        estado_texto = "activado" if activo else "desactivado"
        messages.success(request, f"Técnico #{id_tecnico} {estado_texto} y sincronizado.")
        registrar_bitacora(
            request,
            "Cambiar estado de técnico",
            f"Técnico #{id_tecnico} {estado_texto}",
        )
    except (ValueError, TypeError):
        messages.error(request, "Datos del técnico o estado no válidos.")
    except ErrorNegocio as exc:
        messages.error(request, str(exc))

    return redirect("administrador_catalogos")

@require_POST
@requiere_rol("Administrador")
def registrar_repuesto(request):
    existencia_raw = (request.POST.get("existencia") or "").strip()

    try:
        nombre = limpiar_texto(request.POST.get("nombre"), "nombre del repuesto")
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
        return redirect("administrador_catalogos")

    try:
        existencia = int(existencia_raw)
        if existencia < 0:
            messages.error(request, "La existencia inicial debe ser de 0 o más.")
            return redirect("administrador_catalogos")
        if existencia > LIMITE_INVENTARIO:
            messages.error(request, MENSAJE_LIMITE)
            return redirect("administrador_catalogos")

        sku = db.registrar_repuesto(nombre, existencia)
        messages.success(
            request,
            f"Repuesto '{nombre}' registrado correctamente. SKU generado: {sku}",
        )
        registrar_bitacora(
            request,
            "Registrar repuesto",
            f"Repuesto '{nombre}' (SKU {sku}, existencia inicial {existencia})",
        )
    except (ValueError, TypeError):
        messages.error(request, "La existencia inicial debe ser un número entero de 0 o más.")
    except ErrorNegocio as exc:
        messages.error(request, str(exc))

    return redirect("administrador_catalogos")


@require_POST
@requiere_rol("Administrador")
def ajustar_existencia(request):
    try:
        id_repuesto = int(request.POST.get("id_repuesto", ""))
        cantidad = int((request.POST.get("cantidad") or "").strip())
        if cantidad == 0:
            messages.error(
                request,
                "La cantidad debe ser un número entero distinto de 0 (positiva = entrada, negativa = salida).",
            )
            return redirect("administrador_catalogos")
        repuesto = next(
            (r for r in db.listar_repuestos() if r["IdRepuesto"] == id_repuesto),
            None,
        )
        existencia_actual = repuesto["Existencia"] if repuesto else 0
        if abs(cantidad) > LIMITE_INVENTARIO or existencia_actual + cantidad > LIMITE_INVENTARIO:
            messages.error(request, MENSAJE_LIMITE)
            return redirect("administrador_catalogos")

        db.ajustar_existencia(id_repuesto, cantidad)
        movimiento = "Entrada" if cantidad > 0 else "Salida"
        messages.success(
            request,
            f"{movimiento} de {abs(cantidad)} unidad(es) aplicada al repuesto #{id_repuesto}.",
        )
        registrar_bitacora(
            request,
            "Ajustar existencia de repuesto",
            f"{movimiento} de {abs(cantidad)} en repuesto #{id_repuesto}",
        )
    except (ValueError, TypeError):
        messages.error(request, "Debes seleccionar un repuesto y una cantidad entera distinta de 0.")
    except ErrorNegocio as exc:
        messages.error(request, str(exc))

    return redirect("administrador_catalogos")

def _id_tecnico(request):
    perfil = getattr(request.user, "perfil_tecnico", None)
    if perfil is None:
        return None
    return perfil.id_tecnico


@requiere_rol("Tecnico")
def tecnico_ordenes(request):
    id_tecnico = _id_tecnico(request)
    if id_tecnico is None:
        messages.error(
            request,
            "Tu cuenta no tiene un perfil de técnico vinculado. Contacta al administrador.",
        )
        return render(request, "ordenes/inicio.html")

    try:
        ordenes = db.ordenes_del_tecnico(id_tecnico)
    except ErrorNegocio as exc:
        messages.error(request, str(exc))
        ordenes = []

    return render(
        request,
        "ordenes/tecnico_ordenes.html",
        {"ordenes": ordenes},
    )


@requiere_rol("Tecnico")
def tecnico_cerrar_orden(request, id_orden):
    id_tecnico = _id_tecnico(request)
    if id_tecnico is None:
        messages.error(
            request,
            "Tu cuenta no tiene un perfil de técnico vinculado. Contacta al administrador.",
        )
        return render(request, "ordenes/inicio.html")

    try:
        es_suya = db.orden_es_del_tecnico(id_orden, id_tecnico)
    except ErrorNegocio as exc:
        messages.error(request, str(exc))
        return redirect("tecnico_ordenes")

    if not es_suya:
        if not es_suya:
            raise PermissionDenied("No tienes permiso para cerrar esta orden.")

    try:
        repuestos = db.listar_repuestos()
    except ErrorNegocio as exc:
        messages.error(request, str(exc))
        repuestos = []

    repuestos_validos = {str(r["IdRepuesto"]): r for r in repuestos}
    valores = {
        "diagnostico": "",
        "nota": "",
        "id_repuesto": "",
        "cantidad": "",
    }

    if request.method == "POST":
        diagnostico = (request.POST.get("diagnostico") or "").strip()
        nota_raw = (request.POST.get("nota") or "").strip()
        repuesto_raw = (request.POST.get("repuesto") or "").strip()
        cantidad_raw = (request.POST.get("cantidad") or "").strip()

        valores = {
            "diagnostico": diagnostico,
            "nota": nota_raw,
            "id_repuesto": repuesto_raw,
            "cantidad": cantidad_raw,
        }

        errores = []
        if not diagnostico:
            errores.append("El diagnóstico es obligatorio.")
        elif len(diagnostico) > 2000:
            errores.append("El diagnóstico no puede superar los 2000 caracteres.")

        if len(nota_raw) > 2000:
            errores.append("La nota técnica no puede superar los 2000 caracteres.")
        nota_enviar = nota_raw if nota_raw else None

        id_repuesto_enviar = None
        cantidad_enviar = None

        if repuesto_raw:
            if repuesto_raw not in repuestos_validos:
                errores.append("El repuesto seleccionado no es válido.")
            else:
                id_repuesto_enviar = int(repuesto_raw)
                if not cantidad_raw:
                    errores.append("La cantidad es obligatoria cuando eliges un repuesto.")
                else:
                    try:
                        cantidad_enviar = int(cantidad_raw)
                        if cantidad_enviar <= 0:
                            errores.append("La cantidad debe ser un entero mayor a 0.")
                        elif cantidad_enviar > LIMITE_INVENTARIO:
                            errores.append("Stock insuficiente para el repuesto solicitado.")
                    except ValueError:
                        errores.append("La cantidad debe ser un número entero mayor a 0.")
        elif cantidad_raw:
            try:
                cantidad_val = int(cantidad_raw)
                if cantidad_val <= 0:
                    errores.append("La cantidad debe ser un entero mayor a 0.")
                else:
                    errores.append("Debes seleccionar un repuesto para aplicar una cantidad.")
            except ValueError:
                errores.append("La cantidad debe ser un número entero mayor a 0.")

        if errores:
            for err in errores:
                messages.error(request, err)
        else:
            try:
                db.cerrar_orden(
                    id_orden=id_orden,
                    diagnostico=diagnostico,
                    nota=nota_enviar,
                    id_repuesto=id_repuesto_enviar,
                    cantidad=cantidad_enviar,
                )
                messages.success(
                    request,
                    f"Orden cerrada correctamente ({_etiqueta_orden(id_orden)}).",
                )
                registrar_bitacora(
                    request,
                    "Cerrar orden",
                    f"{_etiqueta_orden(id_orden).capitalize()} cerrada"
                    + (f" con repuesto #{id_repuesto_enviar} (cantidad {cantidad_enviar})" if id_repuesto_enviar else ""),
                )
                return redirect("tecnico_ordenes")
            except ErrorNegocio as exc:
                messages.error(request, str(exc))

    return render(
        request,
        "ordenes/tecnico_cerrar.html",
        {
            "id_orden": id_orden,
            "etiqueta_orden": _etiqueta_orden(id_orden),
            "repuestos": repuestos,
            "valores": valores,
        },
    )

@requiere_rol("Administrador")
def administrador_bitacora(request):
    acciones = (
        BitacoraAccion.objects.select_related("usuario")
        .order_by("-fecha", "-id")[:100]
    )
    return render(
        request,
        "ordenes/administrador_bitacora.html",
        {"acciones": acciones},
    )


# ---------------------------------------------------------------
# Eliminación definitiva (solo registros que todavía no se han usado)
# ---------------------------------------------------------------

def _buscar(filas, campo, valor):
    return next((f for f in filas if f.get(campo) == valor), None)


@require_POST
@requiere_rol("Administrador")
def eliminar_area(request):
    try:
        id_area = int(request.POST.get("id_area", ""))
        area = _buscar(db.listar_areas(), "IdArea", id_area)
        db.eliminar_area(id_area)
        nombre = area["Nombre"] if area else f"#{id_area}"
        messages.success(request, f"Área '{nombre}' eliminada definitivamente.")
        registrar_bitacora(request, "Eliminar área", f"Área '{nombre}' (ID {id_area}) eliminada")
    except (ValueError, TypeError):
        messages.error(request, "Área no válida.")
    except ErrorNegocio as exc:
        messages.error(request, str(exc))
    return redirect("administrador_catalogos")


@require_POST
@requiere_rol("Administrador")
def eliminar_equipo(request):
    try:
        id_equipo = int(request.POST.get("id_equipo", ""))
        equipo = _buscar(db.listar_equipos(), "IdEquipo", id_equipo)
        db.eliminar_equipo(id_equipo)
        codigo = equipo["Codigo"] if equipo else f"#{id_equipo}"
        messages.success(request, f"Equipo '{codigo}' eliminado definitivamente.")
        registrar_bitacora(request, "Eliminar equipo", f"Equipo '{codigo}' (ID {id_equipo}) eliminado")
    except (ValueError, TypeError):
        messages.error(request, "Equipo no válido.")
    except ErrorNegocio as exc:
        messages.error(request, str(exc))
    return redirect("administrador_catalogos")


@require_POST
@requiere_rol("Administrador")
def eliminar_repuesto(request):
    try:
        id_repuesto = int(request.POST.get("id_repuesto", ""))
        repuesto = _buscar(db.listar_repuestos(), "IdRepuesto", id_repuesto)
        db.eliminar_repuesto(id_repuesto)
        texto = f"{repuesto['SKU']} - {repuesto['Nombre']}" if repuesto else f"#{id_repuesto}"
        messages.success(request, f"Repuesto '{texto}' eliminado definitivamente.")
        registrar_bitacora(request, "Eliminar repuesto", f"Repuesto '{texto}' (ID {id_repuesto}) eliminado")
    except (ValueError, TypeError):
        messages.error(request, "Repuesto no válido.")
    except ErrorNegocio as exc:
        messages.error(request, str(exc))
    return redirect("administrador_catalogos")


@require_POST
@requiere_rol("Administrador")
def eliminar_tecnico(request):
    try:
        id_tecnico = int(request.POST.get("id_tecnico", ""))
        tecnico = _buscar(db.listar_tecnicos(), "IdTecnico", id_tecnico)
        cuenta = _buscar(db.listar_usuarios_app(), "IdTecnico", id_tecnico)
        nombre_usuario = cuenta["NombreUsuario"] if cuenta else None

        if nombre_usuario and nombre_usuario.lower() == request.user.username.lower():
            messages.error(request, "No puedes eliminar tu propia cuenta.")
            return redirect("administrador_catalogos")

        db.eliminar_tecnico(id_tecnico)

        perfil = PerfilTecnico.objects.select_related("usuario").filter(id_tecnico=id_tecnico).first()
        if perfil:
            perfil.usuario.delete()
        elif nombre_usuario:
            User.objects.filter(username__iexact=nombre_usuario).delete()

        nombre = tecnico["Nombre"] if tecnico else f"#{id_tecnico}"
        detalle = f"Técnico '{nombre}' (ID {id_tecnico})"
        if nombre_usuario:
            detalle += f" y su cuenta '{nombre_usuario}'"
        messages.success(request, f"{detalle} eliminados definitivamente.")
        registrar_bitacora(request, "Eliminar técnico", detalle + " eliminados")
    except (ValueError, TypeError):
        messages.error(request, "Técnico no válido.")
    except ErrorNegocio as exc:
        messages.error(request, str(exc))
    return redirect("administrador_catalogos")
