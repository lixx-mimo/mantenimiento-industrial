"""Capa de datos del sistema de mantenimiento industrial.

Reúne en un solo lugar todas las llamadas a SQL Server: procedimientos
almacenados, consultas de lectura y traducción de errores.
"""
import logging
import re

from django.db import DatabaseError, connections

logger = logging.getLogger(__name__)

# Alias de la base de datos de SQL Server definido en settings.py
ALIAS = 'mantenimiento'

ESTADOS_ORDEN = ('Abierta', 'Asignada', 'Cerrada')


# ---------------------------------------------------------------
# Errores
# ---------------------------------------------------------------

# Mensajes de los errores propios de los procedimientos almacenados
MENSAJES_ERROR = {
    50001: 'El equipo no existe.',
    50002: 'La orden no existe o ya está cerrada.',
    50003: 'El técnico no existe o no está activo.',
    50004: 'La orden no existe o ya está cerrada.',
    50005: 'La orden debe estar Asignada para poder cerrarla.',
    50006: 'La cantidad de repuesto debe ser mayor a cero.',
    50007: 'El repuesto no existe.',
    50008: 'Stock insuficiente para el repuesto solicitado.',
    50010: 'El área no existe.',
    50014: 'El repuesto no existe.',
    50020: 'El rol indicado no es válido.',
    50021: 'El técnico debe tener un correo.',
    50022: 'El nombre de usuario ya está registrado.',
    50023: 'Ya existe un técnico con ese correo.',
    50024: 'El usuario no existe.',
}

# Mensajes de errores comunes de SQL Server
MENSAJES_SQL = {
    547: ('La operación no cumple una regla de la base de datos '
          '(por ejemplo, existencia negativa o prioridad fuera de rango).'),
    2601: 'Ya existe un registro con ese valor.',
    2627: 'Ya existe un registro con ese valor.',
    220: 'El número es demasiado grande.',
    232: 'El número es demasiado grande.',
    8114: 'El número es demasiado grande.',
    8115: 'El número es demasiado grande.',
    2628: 'El texto es demasiado largo.',
    8152: 'El texto es demasiado largo.',
}

MENSAJE_GENERICO = 'Ocurrió un error en la base de datos. Intenta de nuevo.'


class ErrorNegocio(Exception):
    """Error con un mensaje listo para mostrarse al usuario."""


def traducir_error(error):
    """Convierte un error de SQL Server en un mensaje claro."""
    texto = str(error)
    numeros = [int(n) for n in re.findall(r'\((\d{3,6})\)', texto)]
    for numero in reversed(numeros):
        if numero in MENSAJES_ERROR:
            return MENSAJES_ERROR[numero]
    for numero in reversed(numeros):
        if numero in MENSAJES_SQL:
            return MENSAJES_SQL[numero]
    logger.error('Error de base de datos sin traducir: %s', texto)
    return MENSAJE_GENERICO


# ---------------------------------------------------------------
# Ejecución
# ---------------------------------------------------------------

def _ejecutar(sql, params=None):
    """Ejecuta una instrucción y devuelve las filas del primer resultado.

    Se recorren todos los resultados para que los errores lanzados
    al final de un procedimiento también se detecten.
    """
    filas = []
    leido = False
    with connections[ALIAS].cursor() as cursor:
        cursor.execute(sql, params)
        while True:
            if cursor.description and not leido:
                columnas = [col[0] for col in cursor.description]
                filas = [dict(zip(columnas, fila)) for fila in cursor.fetchall()]
                leido = True
            if not cursor.nextset():
                break
    return filas


def _correr(sql, params=None):
    """Ejecuta y convierte cualquier error de base de datos en ErrorNegocio."""
    try:
        return _ejecutar(sql, params)
    except DatabaseError as error:
        raise ErrorNegocio(traducir_error(error)) from error


# ---------------------------------------------------------------
# Escritura: procedimientos almacenados
# ---------------------------------------------------------------

def abrir_orden(id_equipo, prioridad=3):
    """Abre una orden y devuelve el folio generado."""
    filas = _correr(
        'EXEC sp_AbrirOrden @IdEquipo = %s, @Prioridad = %s',
        [id_equipo, prioridad],
    )
    return filas[0]['Folio']


def asignar_tecnico(id_orden, id_tecnico):
    _correr(
        'EXEC sp_AsignarTecnico @IdOrden = %s, @IdTecnico = %s',
        [id_orden, id_tecnico],
    )


def priorizar_orden(id_orden, prioridad):
    _correr(
        'EXEC sp_PriorizarOrden @IdOrden = %s, @Prioridad = %s',
        [id_orden, prioridad],
    )


def cerrar_orden(id_orden, diagnostico, nota, id_repuesto=None, cantidad=None):
    """Cierra una orden con diagnóstico cifrado y, si aplica, un repuesto."""
    _correr(
        'EXEC sp_CerrarOrden @IdOrden = %s, @DiagnosticoTexto = %s, '
        '@NotaTecnicaTexto = %s, @IdRepuesto = %s, @CantidadRepuesto = %s',
        [id_orden, diagnostico, nota, id_repuesto, cantidad],
    )


def registrar_equipo(id_area):
    """Registra un equipo y devuelve su código automático."""
    filas = _correr('EXEC sp_RegistrarEquipo @IdArea = %s', [id_area])
    return filas[0]['Codigo']


def registrar_repuesto(nombre, existencia):
    """Registra un repuesto y devuelve su SKU automático."""
    filas = _correr(
        'EXEC sp_RegistrarRepuesto @Nombre = %s, @Existencia = %s',
        [nombre, existencia],
    )
    return filas[0]['SKU']


def ajustar_existencia(id_repuesto, cantidad):
    """Cantidad positiva es entrada y negativa es salida."""
    _correr(
        'EXEC sp_AjustarExistencia @IdRepuesto = %s, @Cantidad = %s',
        [id_repuesto, cantidad],
    )


# ---------------------------------------------------------------
# Lectura: órdenes
# ---------------------------------------------------------------

def listar_ordenes(estado=None):
    """Lista las órdenes de la vista, con filtro opcional por estado."""
    sql = (
        'SELECT IdOrden, Folio, CodigoEquipo, Area, TecnicoAsignado, '
        'Apertura, Cierre, EstadoOrden, Prioridad, NivelPrioridad '
        'FROM vw_OrdenesDetalladas'
    )
    params = []
    if estado in ESTADOS_ORDEN:
        sql += ' WHERE EstadoOrden = %s'
        params.append(estado)
    sql += ' ORDER BY Apertura DESC'
    return _correr(sql, params)


def obtener_orden(id_orden):
    filas = _correr(
        'SELECT IdOrden, Folio, CodigoEquipo, Area, TecnicoAsignado, '
        'Apertura, Cierre, EstadoOrden, Prioridad, NivelPrioridad '
        'FROM vw_OrdenesDetalladas WHERE IdOrden = %s',
        [id_orden],
    )
    return filas[0] if filas else None


def historial_equipo(codigo_equipo):
    """Órdenes de un equipo, de la más reciente a la más antigua."""
    return _correr(
        'SELECT IdOrden, Folio, CodigoEquipo, Area, TecnicoAsignado, '
        'Apertura, Cierre, EstadoOrden, Prioridad, NivelPrioridad '
        'FROM vw_OrdenesDetalladas WHERE CodigoEquipo = %s '
        'ORDER BY Apertura DESC',
        [codigo_equipo],
    )


def notas_descifradas(id_orden):
    """Diagnóstico y nota técnica en texto legible."""
    return _correr(
        'EXEC sp_ConsultarIntervencionesDescifradas @IdOrden = %s',
        [id_orden],
    )


# ---------------------------------------------------------------
# Lectura: técnico
# ---------------------------------------------------------------

def ordenes_del_tecnico(id_tecnico):
    return _correr(
        'SELECT o.IdOrden, o.Folio, e.Codigo AS CodigoEquipo, '
        'a.Nombre AS Area, o.Apertura, o.Cierre, '
        'o.Estado AS EstadoOrden, o.Prioridad '
        'FROM Ordenes o '
        'INNER JOIN Equipos e ON o.IdEquipo = e.IdEquipo '
        'INNER JOIN Areas a ON e.IdArea = a.IdArea '
        'WHERE o.IdTecnico = %s '
        'ORDER BY o.Apertura DESC',
        [id_tecnico],
    )


def orden_es_del_tecnico(id_orden, id_tecnico):
    """Indica si la orden está asignada a ese técnico y puede cerrarse."""
    filas = _correr(
        "SELECT 1 AS Existe FROM Ordenes "
        "WHERE IdOrden = %s AND IdTecnico = %s AND Estado = 'Asignada'",
        [id_orden, id_tecnico],
    )
    return len(filas) > 0


# ---------------------------------------------------------------
# Catálogos
# ---------------------------------------------------------------

def listar_areas():
    return _correr('SELECT IdArea, Nombre FROM Areas ORDER BY IdArea')


def listar_tecnicos(solo_activos=False):
    sql = 'SELECT IdTecnico, Nombre, Correo, Activo FROM Tecnicos'
    if solo_activos:
        sql += ' WHERE Activo = 1'
    sql += ' ORDER BY IdTecnico'
    return _correr(sql)


def listar_equipos():
    return _correr(
        'SELECT e.IdEquipo, e.Codigo, e.Estado, a.Nombre AS Area '
        'FROM Equipos e INNER JOIN Areas a ON e.IdArea = a.IdArea '
        'ORDER BY e.IdEquipo'
    )


def listar_repuestos():
    return _correr(
        'SELECT IdRepuesto, SKU, Nombre, Existencia '
        'FROM Repuestos ORDER BY IdRepuesto'
    )


def crear_area(nombre):
    _correr('INSERT INTO Areas (Nombre) VALUES (%s)', [nombre])


def crear_tecnico(nombre, correo):
    _correr(
        'INSERT INTO Tecnicos (Nombre, Correo) VALUES (%s, %s)',
        [nombre, correo],
    )


def cambiar_estado_tecnico(id_tecnico, activo):
    _correr(
        'UPDATE Tecnicos SET Activo = %s WHERE IdTecnico = %s',
        [1 if activo else 0, id_tecnico],
    )


# ---------------------------------------------------------------
# Reportes
# ---------------------------------------------------------------

def reporte_ranking_equipos():
    """Ranking de equipos por número de órdenes, con criticidad."""
    return _correr(
        'SELECT DENSE_RANK() OVER (ORDER BY COUNT(o.IdOrden) DESC) AS Posicion, '
        'e.Codigo AS Equipo, a.Nombre AS Area, '
        'COUNT(o.IdOrden) AS TotalOrdenes, '
        'CASE '
        'WHEN AVG(CAST(o.Prioridad AS FLOAT)) >= 4.0 THEN \'Criticidad ALTA\' '
        'WHEN AVG(CAST(o.Prioridad AS FLOAT)) >= 2.5 THEN \'Criticidad MEDIA\' '
        'ELSE \'Criticidad BAJA\' '
        'END AS Criticidad '
        'FROM Equipos e '
        'INNER JOIN Areas a ON e.IdArea = a.IdArea '
        'LEFT JOIN Ordenes o ON e.IdEquipo = o.IdEquipo '
        'GROUP BY e.Codigo, a.Nombre '
        'ORDER BY Posicion, e.Codigo'
    )


def reporte_fallas_por_area():
    return _correr('EXEC sp_ReporteFallasPorArea')


def reporte_matriz_pivot(anio):
    """Órdenes cerradas por área y por mes del año indicado."""
    return _correr('EXEC sp_ReporteMatrizPivotMensual @Anio = %s', [anio])
# ---------------------------------------------------------------
# Cuentas de usuario
# ---------------------------------------------------------------

def registrar_usuario(nombre_usuario, nombre_completo, rol, correo=None):
    """Registra la cuenta en SQL Server y devuelve el IdTecnico (o None)."""
    filas = _correr(
        'EXEC sp_RegistrarUsuario @NombreUsuario = %s, @NombreCompleto = %s, '
        '@Rol = %s, @Correo = %s',
        [nombre_usuario, nombre_completo, rol, correo],
    )
    return filas[0]['IdTecnico']


def cambiar_estado_usuario(nombre_usuario, activo):
    """Activa o desactiva la cuenta (y su técnico, si lo tiene)."""
    _correr(
        'EXEC sp_CambiarEstadoUsuario @NombreUsuario = %s, @Activo = %s',
        [nombre_usuario, 1 if activo else 0],
    )


def listar_usuarios_app():
    return _correr(
        'SELECT IdUsuario, NombreUsuario, NombreCompleto, Rol, IdTecnico, '
        'Activo, FechaAlta FROM UsuariosApp ORDER BY IdUsuario'
    )


# ---------------------------------------------------------------
# Eliminación (solo registros que todavía no se han usado)
# ---------------------------------------------------------------

def _contar(sql, params):
    return _correr(sql, params)[0]['Total']


def eliminar_area(id_area):
    if not _contar('SELECT COUNT(*) AS Total FROM Areas WHERE IdArea = %s', [id_area]):
        raise ErrorNegocio('El área no existe.')
    if _contar('SELECT COUNT(*) AS Total FROM Equipos WHERE IdArea = %s', [id_area]):
        raise ErrorNegocio('No se puede eliminar el área porque tiene equipos registrados.')
    _correr('DELETE FROM Areas WHERE IdArea = %s', [id_area])


def eliminar_equipo(id_equipo):
    if not _contar('SELECT COUNT(*) AS Total FROM Equipos WHERE IdEquipo = %s', [id_equipo]):
        raise ErrorNegocio('El equipo no existe.')
    if _contar('SELECT COUNT(*) AS Total FROM Ordenes WHERE IdEquipo = %s', [id_equipo]):
        raise ErrorNegocio('No se puede eliminar el equipo porque tiene órdenes registradas.')
    _correr('DELETE FROM Equipos WHERE IdEquipo = %s', [id_equipo])


def eliminar_repuesto(id_repuesto):
    """Elimina el repuesto y deja el registro en Auditoria_Repuestos."""
    if not _contar('SELECT COUNT(*) AS Total FROM Repuestos WHERE IdRepuesto = %s', [id_repuesto]):
        raise ErrorNegocio('El repuesto no existe.')
    if _contar('SELECT COUNT(*) AS Total FROM Consumos WHERE IdRepuesto = %s', [id_repuesto]):
        raise ErrorNegocio('No se puede eliminar el repuesto porque ya se usó en una intervención.')
    _correr(
        'SET XACT_ABORT ON; '
        'BEGIN TRANSACTION; '
        'INSERT INTO Auditoria_Repuestos (IdRepuesto, SKU, ExistenciaAnterior, ExistenciaNueva, Operacion) '
        "SELECT IdRepuesto, SKU, Existencia, NULL, 'DELETE' FROM Repuestos WHERE IdRepuesto = %s; "
        'DELETE FROM Repuestos WHERE IdRepuesto = %s; '
        'COMMIT TRANSACTION;',
        [id_repuesto, id_repuesto],
    )


def _borrar_tecnico_y_cuenta(id_tecnico):
    if _contar('SELECT COUNT(*) AS Total FROM Ordenes WHERE IdTecnico = %s', [id_tecnico]):
        raise ErrorNegocio(
            'No se puede eliminar porque el técnico ya tiene órdenes registradas. '
            'Puedes desactivarlo.'
        )
    _correr(
        'SET XACT_ABORT ON; '
        'BEGIN TRANSACTION; '
        'DELETE FROM UsuariosApp WHERE IdTecnico = %s; '
        'DELETE FROM Tecnicos WHERE IdTecnico = %s; '
        'COMMIT TRANSACTION;',
        [id_tecnico, id_tecnico],
    )


def eliminar_tecnico(id_tecnico):
    """Elimina el técnico y su cuenta en UsuariosApp, si no tiene órdenes."""
    if not _contar('SELECT COUNT(*) AS Total FROM Tecnicos WHERE IdTecnico = %s', [id_tecnico]):
        raise ErrorNegocio('El técnico no existe.')
    _borrar_tecnico_y_cuenta(id_tecnico)


def eliminar_usuario(nombre_usuario):
    """Elimina la cuenta (y su técnico, si lo tiene y no tiene órdenes)."""
    filas = _correr(
        'SELECT IdTecnico FROM UsuariosApp WHERE NombreUsuario = %s',
        [nombre_usuario],
    )
    if not filas:
        raise ErrorNegocio('El usuario no existe.')
    id_tecnico = filas[0]['IdTecnico']
    if id_tecnico is not None:
        _borrar_tecnico_y_cuenta(id_tecnico)
    else:
        _correr('DELETE FROM UsuariosApp WHERE NombreUsuario = %s', [nombre_usuario])
