-- EXTRAS DEL PROYECTO (no forman parte del script principal)
USE MantenimientoIndustrialDB2;
GO


-- A. SEGURIDAD: ROLES Y USUARIOS DE PRUEBA
CREATE ROLE Rol_Administrador;
CREATE ROLE Rol_Supervisor;
CREATE ROLE Rol_Tecnico;
GO

CREATE USER usr_admin WITHOUT LOGIN;
CREATE USER usr_supervisor WITHOUT LOGIN;
CREATE USER usr_tecnico WITHOUT LOGIN;
CREATE USER usr_sin_permisos WITHOUT LOGIN;
GO

ALTER ROLE Rol_Administrador ADD MEMBER usr_admin;
ALTER ROLE Rol_Supervisor ADD MEMBER usr_supervisor;
ALTER ROLE Rol_Tecnico ADD MEMBER usr_tecnico;
GO


-- B. PERMISOS POR ROL
-- Administrador: catalogos e inventario
GRANT SELECT, INSERT, UPDATE ON Areas TO Rol_Administrador;
GRANT SELECT, INSERT, UPDATE ON Tecnicos TO Rol_Administrador;
GRANT SELECT ON Equipos TO Rol_Administrador;
GRANT SELECT ON Repuestos TO Rol_Administrador;
GRANT EXECUTE ON sp_RegistrarEquipo TO Rol_Administrador;
GRANT EXECUTE ON sp_RegistrarRepuesto TO Rol_Administrador;
GRANT EXECUTE ON sp_AjustarExistencia TO Rol_Administrador;

-- Supervisor: ordenes, notas y reportes
GRANT SELECT ON vw_OrdenesDetalladas TO Rol_Supervisor;
GRANT SELECT ON Equipos TO Rol_Supervisor;
GRANT SELECT ON Tecnicos TO Rol_Supervisor;
GRANT EXECUTE ON sp_AbrirOrden TO Rol_Supervisor;
GRANT EXECUTE ON sp_AsignarTecnico TO Rol_Supervisor;
GRANT EXECUTE ON sp_PriorizarOrden TO Rol_Supervisor;
GRANT EXECUTE ON sp_ConsultarIntervencionesDescifradas TO Rol_Supervisor;
GRANT EXECUTE ON sp_ReporteRankingEquipos TO Rol_Supervisor;
GRANT EXECUTE ON sp_ReporteFallasPorArea TO Rol_Supervisor;
GRANT EXECUTE ON sp_ReporteMatrizPivotMensual TO Rol_Supervisor;

-- Tecnico: cierre de ordenes
GRANT SELECT ON Repuestos TO Rol_Tecnico;
GRANT EXECUTE ON sp_CerrarOrden TO Rol_Tecnico;

-- Llave simetrica y certificado para cifrar y descifrar
GRANT VIEW DEFINITION ON SYMMETRIC KEY::ClaveSimetricaMantenimiento TO Rol_Supervisor;
GRANT CONTROL ON CERTIFICATE::CertMantenimiento TO Rol_Supervisor;
GRANT VIEW DEFINITION ON SYMMETRIC KEY::ClaveSimetricaMantenimiento TO Rol_Tecnico;
GRANT CONTROL ON CERTIFICATE::CertMantenimiento TO Rol_Tecnico;
GO


-- C. PRUEBAS DE PERMISOS
-- El tecnico no puede abrir ordenes
EXECUTE AS USER = 'usr_tecnico';
EXEC sp_AbrirOrden @IdEquipo = 1, @Prioridad = 3;
REVERT;
GO

-- Un usuario sin permisos no puede consultar reportes
EXECUTE AS USER = 'usr_sin_permisos';
EXEC sp_ReporteFallasPorArea;
REVERT;
GO

-- El supervisor si puede consultar reportes
EXECUTE AS USER = 'usr_supervisor';
EXEC sp_ReporteFallasPorArea;
REVERT;
GO


-- D. VERIFICACION DE AUDITORIA, ERRORES Y CIFRADO
USE MantenimientoIndustrialDB2;
GO

-- 1. Tablas de auditoria y si tienen la columna Usuario
SELECT
    t.name AS TablaAuditoria,
    CASE
        WHEN EXISTS (
            SELECT 1
            FROM sys.columns c
            WHERE c.object_id = t.object_id
              AND c.name = 'Usuario'
        ) THEN 'SI'
        ELSE 'NO'
    END AS TieneColumnaUsuario
FROM sys.tables t
WHERE t.name LIKE 'Auditoria[_]%' ESCAPE '\'
ORDER BY t.name;

-- 2. Ultimos registros de cada tabla de auditoria
DECLARE @sql NVARCHAR(MAX) = N'';

SELECT @sql = @sql + N'
SELECT TOP (20) ''' + REPLACE(t.name, '''', '''''') + N''' AS OrigenTabla, *
FROM dbo.' + QUOTENAME(t.name) + N'
ORDER BY 2 DESC;'
FROM sys.tables t
WHERE t.name LIKE 'Auditoria[_]%' ESCAPE '\';

IF LEN(@sql) > 0
    EXEC sp_executesql @sql;
ELSE
    PRINT 'No se encontraron tablas con el prefijo Auditoria_.';

-- 3. Ultimos registros de ErroresLog
SELECT TOP (20) *
FROM dbo.ErroresLog
ORDER BY 1 DESC;

-- 4. IntervencionesNotas guarda bytes cifrados y no texto plano
SELECT TOP (20) *
FROM dbo.IntervencionesNotas
ORDER BY 1 DESC;