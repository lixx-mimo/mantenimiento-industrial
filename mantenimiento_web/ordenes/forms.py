import secrets

from django import forms
from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email

from .validaciones import MAX_TEXTO, limpiar_texto


class RegistroCuentaForm(forms.Form):
    TIPO_TECNICO = "Tecnico"
    TIPO_SUPERVISOR = "Supervisor"

    OPCIONES_TIPO = [
        (TIPO_TECNICO, "Técnico"),
        (TIPO_SUPERVISOR, "Supervisor"),
    ]

    tipo = forms.ChoiceField(
        choices=OPCIONES_TIPO,
        label="Tipo de cuenta",
    )
    nombre_completo = forms.CharField(
        max_length=MAX_TEXTO,
        label="Nombre completo",
    )
    username = forms.CharField(
        min_length=3,
        max_length=30,
        label="Usuario",
    )
    correo = forms.EmailField(
        required=False,
        label="Correo electrónico",
    )
    clave_supervisor = forms.CharField(
        required=False,
        widget=forms.PasswordInput,
        label="Clave de registro de supervisor",
    )
    password1 = forms.CharField(
        widget=forms.PasswordInput,
        label="Contraseña",
    )
    password2 = forms.CharField(
        widget=forms.PasswordInput,
        label="Confirmar contraseña",
    )

    def clean_nombre_completo(self):
        return limpiar_texto(self.cleaned_data.get("nombre_completo"), "nombre completo")

    def clean_username(self):
        usuario = (self.cleaned_data.get("username") or "").strip()
        if not usuario:
            raise ValidationError("El nombre de usuario es obligatorio.")
        if any(caracter.isspace() for caracter in usuario):
            raise ValidationError("El nombre de usuario no puede contener espacios.")
        if User.objects.filter(username__iexact=usuario).exists():
            raise ValidationError("Ese nombre de usuario ya está registrado.")
        return usuario

    def clean(self):
        datos = super().clean()
        tipo = datos.get("tipo")
        correo = (datos.get("correo") or "").strip()
        clave_sup = datos.get("clave_supervisor") or ""
        clave1 = datos.get("password1")
        clave2 = datos.get("password2")

        if tipo not in (self.TIPO_TECNICO, self.TIPO_SUPERVISOR):
            raise ValidationError("Solo puedes registrar cuentas de Técnico o Supervisor.")

        if tipo == self.TIPO_TECNICO:
            if not correo:
                self.add_error("correo", "El correo es obligatorio para cuentas de Técnico.")
            else:
                try:
                    validate_email(correo)
                except ValidationError:
                    self.add_error("correo", "Escribe un correo electrónico válido.")
                else:
                    if User.objects.filter(email__iexact=correo).exists():
                        self.add_error("correo", "Ese correo ya está registrado.")

        if tipo == self.TIPO_SUPERVISOR:
            clave_esperada = getattr(settings, "CLAVE_REGISTRO_SUPERVISOR", "")
            if not clave_sup or not secrets.compare_digest(
                clave_sup.encode("utf-8"), clave_esperada.encode("utf-8")
            ):
                self.add_error(
                    "clave_supervisor",
                    "La clave de registro para Supervisor no es válida.",
                )

        if clave1 and clave2 and clave1 != clave2:
            self.add_error("password2", "Las contraseñas no coinciden.")

        if clave1:
            try:
                validate_password(clave1)
            except ValidationError as exc:
                self.add_error("password1", list(exc.messages))

        return datos


class AdminCrearCuentaForm(forms.Form):
    ROL_ADMIN = "Administrador"
    ROL_SUPERVISOR = "Supervisor"
    ROL_TECNICO = "Tecnico"

    OPCIONES_ROL = [
        (ROL_TECNICO, "Técnico"),
        (ROL_SUPERVISOR, "Supervisor"),
        (ROL_ADMIN, "Administrador"),
    ]

    rol = forms.ChoiceField(choices=OPCIONES_ROL, label="Rol")
    nombre_completo = forms.CharField(max_length=MAX_TEXTO, label="Nombre completo")
    username = forms.CharField(min_length=3, max_length=30, label="Usuario")
    correo = forms.EmailField(required=False, label="Correo electrónico")
    password1 = forms.CharField(widget=forms.PasswordInput, label="Contraseña")
    password2 = forms.CharField(widget=forms.PasswordInput, label="Confirmar contraseña")

    def clean_nombre_completo(self):
        return limpiar_texto(self.cleaned_data.get("nombre_completo"), "nombre completo")

    def clean_username(self):
        usuario = (self.cleaned_data.get("username") or "").strip()
        if not usuario:
            raise ValidationError("El nombre de usuario es obligatorio.")
        if any(ch.isspace() for ch in usuario):
            raise ValidationError("El nombre de usuario no puede contener espacios.")
        if User.objects.filter(username__iexact=usuario).exists():
            raise ValidationError("Ese nombre de usuario ya está registrado.")
        return usuario

    def clean(self):
        datos = super().clean()
        rol = datos.get("rol")
        correo = (datos.get("correo") or "").strip()
        clave1 = datos.get("password1")
        clave2 = datos.get("password2")

        if rol not in (self.ROL_TECNICO, self.ROL_SUPERVISOR, self.ROL_ADMIN):
            raise ValidationError("Rol no válido.")

        if rol == self.ROL_TECNICO:
            if not correo:
                self.add_error("correo", "El correo es obligatorio para cuentas de Técnico.")
            else:
                try:
                    validate_email(correo)
                except ValidationError:
                    self.add_error("correo", "Escribe un correo electrónico válido.")
                else:
                    if User.objects.filter(email__iexact=correo).exists():
                        self.add_error("correo", "Ese correo ya está registrado.")

        if clave1 and clave2 and clave1 != clave2:
            self.add_error("password2", "Las contraseñas no coinciden.")

        if clave1:
            try:
                validate_password(clave1)
            except ValidationError as exc:
                self.add_error("password1", list(exc.messages))

        return datos


class AdminResetPasswordForm(forms.Form):
    username = forms.CharField(widget=forms.HiddenInput)
    nueva_password1 = forms.CharField(widget=forms.PasswordInput, label="Nueva contraseña")
    nueva_password2 = forms.CharField(widget=forms.PasswordInput, label="Confirmar nueva contraseña")

    def clean(self):
        datos = super().clean()
        p1 = datos.get("nueva_password1")
        p2 = datos.get("nueva_password2")
        if p1 and p2 and p1 != p2:
            self.add_error("nueva_password2", "Las contraseñas no coinciden.")
        if p1:
            try:
                validate_password(p1)
            except ValidationError as exc:
                self.add_error("nueva_password1", list(exc.messages))
        return datos

from django.contrib.auth.forms import AuthenticationForm


class LoginCuentaForm(AuthenticationForm):
    mensaje_inactivo = "Usuario inactivo, contacta a tu administrador."

    def clean(self):
        username = (self.cleaned_data.get("username") or "").strip()
        password = self.cleaned_data.get("password") or ""

        if username and password:
            usuario = User.objects.filter(username__iexact=username).first()
            if usuario is not None and not usuario.is_active and usuario.check_password(password):
                raise ValidationError(self.mensaje_inactivo, code="inactive")

        return super().clean()
