# Sistema de Mantenimiento Industrial

Proyecto final de **Gestión de Bases de Datos**. Es una aplicación web para registrar fallas de maquinaria, asignar técnicos, controlar los repuestos usados en cada mantenimiento y consultar el historial de cada equipo para detectar fallas recurrentes.

La lógica principal vive en **SQL Server** (procedimientos almacenados, triggers, transacciones, cifrado y auditoría), y la página web en **Django** llama a esos procedimientos.

---

## Tecnologías

| Parte | Herramienta |
|---|---|
| Base de datos | SQL Server (SQLEXPRESS), administrada con SSMS |
| Aplicación web | Python 3.12 + Django 6.1 |
| Conexión | `mssql-django` + `pyodbc` con **ODBC Driver 18 for SQL Server** |
| Base interna de Django | SQLite (`django_interno.sqlite3`): cuentas, contraseñas con hash, grupos y bitácora |
| Editor | Visual Studio Code |

---

## Funcionalidades de la base de datos

- **Tablas:** Areas, Equipos, Tecnicos, Ordenes, Intervenciones, IntervencionesNotas, Repuestos, Consumos, UsuariosApp, ErroresLog y Auditoria_Ordenes / Auditoria_Intervenciones / Auditoria_Repuestos.
- **Triggers:** auditoría de órdenes, intervenciones y repuestos; al cerrar una orden, el equipo vuelve a *Operativo* si ya no tiene órdenes abiertas.
- **Transacciones:** `sp_CerrarOrden` registra la intervención, el consumo y el descuento de existencias, y cierra la orden en un solo paso. Si falta un repuesto, revierte todo.
- **Procedimientos:** abrir, asignar, priorizar y cerrar órdenes; registrar equipos y repuestos; ajustar existencias; registrar y activar cuentas; y reportes.
- **Secuencias y fragmentación:** folios, códigos de equipo y SKU con `SEQUENCE`; las notas técnicas cifradas se guardan aparte, en `IntervencionesNotas`.
- **Técnicas avanzadas:** `CASE` para prioridades, vista `vw_OrdenesDetalladas`, `DENSE_RANK` para el ranking de equipos y `PIVOT` para los cierres por área y mes.
- **Índices** sobre estado, equipo y técnico de las órdenes, y un índice único en el correo de los técnicos.
- **Manejo de errores:** `TRY/CATCH`, `ROLLBACK` y registro en `ErroresLog`.
- **Seguridad y cifrado:** `MASTER KEY`, `CERTIFICATE` y `SYMMETRIC KEY` AES_256 para el diagnóstico y la nota técnica (`ENCRYPTBYKEY` / `DECRYPTBYKEY`).

---

## Roles de la aplicación

| Rol | Qué puede hacer |
|---|---|
| **Administrador** | Gestiona cuentas (crear, activar o desactivar, restablecer contraseña y eliminar), catálogos (áreas, equipos, técnicos y repuestos), ajustes de inventario y la bitácora. |
| **Supervisor** | Abre órdenes, asigna técnicos, cambia prioridades, ve las notas técnicas descifradas, el historial por equipo y los reportes. |
| **Técnico** | Ve solo sus órdenes y las cierra con diagnóstico, nota técnica y repuesto utilizado. |

Validaciones de la página: textos de hasta 80 caracteres y con letras (sin símbolos como `@` ni letras repetidas sin sentido), inventario de hasta 100,000,000 piezas, mensajes claros cuando un usuario o correo ya existe, y eliminación solo de registros que todavía no se han usado.

---

## Diagramas

### Modelo entidad-relación
![Modelo entidad-relación](ER.drawio.png)

### Diagrama de clases
![Diagrama de clases](Diagrama_de_Clases.drawio.png)

### Casos de uso
![Casos de uso](Casos_de_Uso.drawio.png)

### Diagrama de estados de una orden
![Diagrama de estados](Diagrama_de_Estados.drawio.png)

---

## Estructura del repositorio

```
mantenimiento-industrial/
├── MANTENIMIENTO_FINAL_DB2.sql      # Script principal: crea la base MantenimientoIndustrialDB2
├── EXTRAS_DEL_PROYECTO_DB2.sql      # Roles, permisos y pruebas de seguridad
├── ER.drawio.png
├── Diagrama_de_Clases.drawio.png
├── Casos_de_Uso.drawio.png
├── Diagrama_de_Estados.drawio.png
└── mantenimiento_web/               # Proyecto Django
    ├── manage.py
    ├── mantenimiento_web/           # Configuración (settings.py, urls.py)
    └── ordenes/                     # App principal
        ├── db.py                    # Llamadas a SQL Server (procedimientos y consultas)
        ├── views.py                 # Pantallas por rol
        ├── forms.py                 # Formularios de registro y cuentas
        ├── validaciones.py          # Reglas de textos e inventario
        ├── models.py                # PerfilTecnico y BitacoraAccion (SQLite)
        ├── routers.py               # Los modelos de Django se quedan en SQLite
        ├── templates/ordenes/       # Páginas HTML
        └── static/ordenes/          # Estilos (estilos.css)
```

---

## Cómo ejecutarlo

### 1. Base de datos (SSMS)
1. Abre `MANTENIMIENTO_FINAL_DB2.sql` en SQL Server Management Studio.
2. Ejecútalo **por bloques, en orden** (cada bloque termina en `GO`). Se crea la base **MantenimientoIndustrialDB2**.
3. (Opcional) Ejecuta `EXTRAS_DEL_PROYECTO_DB2.sql` para crear los roles y probar los permisos.

### 2. Entorno de Python
```bash
conda create -n mant_django python=3.12 -y
conda activate mant_django
pip install django mssql-django pyodbc
```
También necesitas tener instalado **ODBC Driver 18 for SQL Server**.

### 3. Configuración de Django
En `mantenimiento_web/mantenimiento_web/settings.py`, dentro de `DATABASES['mantenimiento']`:
- `NAME`: `MantenimientoIndustrialDB2`
- `HOST`: el nombre de **tu** servidor, por ejemplo `TU_EQUIPO\SQLEXPRESS`.

La conexión usa autenticación de Windows (`Trusted_Connection=yes`).

### 4. Correr la página
```bash
cd mantenimiento_web
python manage.py migrate
python manage.py createsuperuser     # usa el nombre de usuario "admin" (el script SQL ya lo registra en UsuariosApp)
python manage.py shell -c "from django.contrib.auth.models import Group; [Group.objects.get_or_create(name=n) for n in ('Administrador', 'Supervisor', 'Tecnico')]"
python manage.py runserver
```
Si tu copia ya trae `django_interno.sqlite3` con el usuario `admin` y los grupos, puedes saltarte `createsuperuser` y la línea de los grupos.

Para registrar una cuenta de **Supervisor** desde la página se pide una clave de registro, que se define en `CLAVE_REGISTRO_SUPERVISOR` dentro de `settings.py`.
Abre http://127.0.0.1:8000/. Entra con el administrador, captura áreas, equipos y repuestos en **Catálogos**, y registra técnicos y supervisores.

### 5. Prueba del flujo completo
El supervisor abre una orden y asigna un técnico → el técnico la cierra con diagnóstico y repuesto → el supervisor ve las notas descifradas y los reportes.

---

## Autores
Proyecto realizado por Nohemi Gutierrez Velazquez  y Alexis Cuauhtemoc Aymerich Fernando para la materia de Gestión de Bases de Datos.
