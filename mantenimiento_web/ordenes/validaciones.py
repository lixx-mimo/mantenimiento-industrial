"""Reglas de validación compartidas por formularios y vistas."""
import re

from django.core.exceptions import ValidationError

# Inventario
LIMITE_INVENTARIO = 100_000_000
MENSAJE_LIMITE = "Limite de inventario 100 millones"

# Textos (nombres de áreas, repuestos y personas)
MAX_TEXTO = 80
_LETRAS = "A-Za-zÁÉÍÓÚÜÑáéíóúüñ"
_PERMITIDOS = re.compile(rf"^[{_LETRAS}0-9 .,()/\-]+$")
_TIENE_LETRA = re.compile(rf"[{_LETRAS}]")
_LETRA_REPETIDA = re.compile(rf"([{_LETRAS}])\1{{3,}}", re.IGNORECASE)


def limpiar_texto(valor, campo):
    """Valida un nombre y lo devuelve sin espacios de más.

    Reglas: obligatorio, máximo 80 caracteres, debe llevar letras,
    solo letras, números, espacios y - . , ( ) /, y sin la misma
    letra repetida 4 veces o más seguidas.
    """
    texto = " ".join((valor or "").split())

    if not texto:
        raise ValidationError(f"El campo {campo} es obligatorio.")
    if len(texto) > MAX_TEXTO:
        raise ValidationError(
            f"El campo {campo} no puede tener más de {MAX_TEXTO} caracteres."
        )
    if not _PERMITIDOS.match(texto):
        raise ValidationError(
            f"El campo {campo} solo puede llevar letras, números, espacios y los signos - . , ( ) /"
        )
    if not _TIENE_LETRA.search(texto):
        raise ValidationError(
            f"El campo {campo} debe contener letras (no puede ser solo números)."
        )
    if _LETRA_REPETIDA.search(texto):
        raise ValidationError(
            f"El campo {campo} no puede repetir la misma letra 4 veces o más seguidas."
        )
    return texto
