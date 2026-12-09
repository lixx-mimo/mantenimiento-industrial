# Borra las cuentas de Django que apuntaban a la base anterior.
# Conserva a los superusuarios (admin) y la bitacora.
# Uso (una sola vez, desde la carpeta de manage.py):
#     python manage.py shell < limpiar_cuentas.py
from django.contrib.auth.models import User
from ordenes.models import PerfilTecnico

perfiles = PerfilTecnico.objects.all().delete()[0]
borrados = User.objects.filter(is_superuser=False).delete()[0]
print("Perfiles de tecnico borrados:", perfiles)
print("Registros de cuentas borrados:", borrados)
print("Cuentas que quedan:", list(User.objects.values_list("username", flat=True)))
