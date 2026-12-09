-- SISTEMA DE MANTENIMIENTO INDUSTRIAL 

--CREACIÓN DE LA BASE DE DATOS

CREATE DATABASE MantenimientoIndustrialDB2;
GO
USE MantenimientoIndustrialDB2;
GO



-- 1. CIFRADO (igual que la práctica de Seguridad y Cifrado)
CREATE MASTER KEY
ENCRYPTION BY PASSWORD = 'MantenimientoSeguro2026$Clave';

CREATE CERTIFICATE CertMantenimiento
WITH SUBJECT = 'Certificado para cifrar diagnosticos';

CREATE SYMMETRIC KEY ClaveSimetricaMantenimiento
WITH ALGORITHM = AES_256
ENCRYPTION BY CERTIFICATE CertMantenimiento;
GO


-- 2. SECUENCIAS (folios, códigos de equipo y SKU de repuestos)
DROP SEQUENCE IF EXISTS Seq_FolioOrden;
DROP SEQUENCE IF EXISTS Seq_CodigoEquipo;
DROP SEQUENCE IF EXISTS Seq_SkuRepuesto;

CREATE SEQUENCE Seq_FolioOrden
    AS INT
    START WITH 1000
    INCREMENT BY 1;

CREATE SEQUENCE Seq_CodigoEquipo
    AS INT
    START WITH 1
    INCREMENT BY 1;

CREATE SEQUENCE Seq_SkuRepuesto
    AS INT
    START WITH 1
    INCREMENT BY 1;
GO


-- 3. TABLAS
DROP TABLE IF EXISTS Consumos;
DROP TABLE IF EXISTS IntervencionesNotas;
DROP TABLE IF EXISTS Intervenciones;
DROP TABLE IF EXISTS Ordenes;
DROP TABLE IF EXISTS Repuestos;
DROP TABLE IF EXISTS Tecnicos;
DROP TABLE IF EXISTS Equipos;
DROP TABLE IF EXISTS Areas;
DROP TABLE IF EXISTS Auditoria_Ordenes;
DROP TABLE IF EXISTS Auditoria_Intervenciones;
DROP TABLE IF EXISTS Auditoria_Repuestos;
DROP TABLE IF EXISTS ErroresLog;

CREATE TABLE Areas (
    IdArea INT IDENTITY(1,1) PRIMARY KEY,
    Nombre NVARCHAR(80) NOT NULL UNIQUE
);

CREATE TABLE Equipos (
    IdEquipo INT IDENTITY(1,1) PRIMARY KEY,
    IdArea INT NOT NULL REFERENCES Areas(IdArea),
    Codigo VARCHAR(20) NOT NULL UNIQUE,
    Estado VARCHAR(20) NOT NULL DEFAULT 'Operativo'
        CHECK (Estado IN ('Operativo', 'En Mantenimiento', 'Inoperativo'))
);

CREATE TABLE Tecnicos (
    IdTecnico INT IDENTITY(1,1) PRIMARY KEY,
    Nombre NVARCHAR(100) NOT NULL,
    Correo VARCHAR(150) NOT NULL UNIQUE,
    Activo BIT NOT NULL DEFAULT 1
);

CREATE TABLE Ordenes (
    IdOrden INT IDENTITY(1,1) PRIMARY KEY,
    Folio INT NOT NULL UNIQUE,
    IdEquipo INT NOT NULL REFERENCES Equipos(IdEquipo),
    IdTecnico INT NULL REFERENCES Tecnicos(IdTecnico),
    Apertura DATETIME NOT NULL DEFAULT GETDATE(),
    Cierre DATETIME NULL,
    Estado VARCHAR(20) NOT NULL DEFAULT 'Abierta'
        CHECK (Estado IN ('Abierta', 'Asignada', 'Cerrada')),
    Prioridad INT NOT NULL DEFAULT 3
        CHECK (Prioridad BETWEEN 1 AND 5)
);

CREATE TABLE Intervenciones (
    IdIntervencion INT IDENTITY(1,1) PRIMARY KEY,
    IdOrden INT NOT NULL REFERENCES Ordenes(IdOrden),
    Fecha DATETIME NOT NULL DEFAULT GETDATE()
);

-- Fragmentación vertical: lo sensible (cifrado) se separa de Intervenciones
CREATE TABLE IntervencionesNotas (
    IdIntervencion INT PRIMARY KEY REFERENCES Intervenciones(IdIntervencion),
    Diagnostico VARBINARY(MAX) NOT NULL,
    NotaTecnica VARBINARY(MAX) NULL
);

CREATE TABLE Repuestos (
    IdRepuesto INT IDENTITY(1,1) PRIMARY KEY,
    SKU VARCHAR(30) NOT NULL UNIQUE,
    Nombre NVARCHAR(100) NOT NULL,
    Existencia INT NOT NULL CHECK (Existencia >= 0)
);

CREATE TABLE Consumos (
    IdConsumo INT IDENTITY(1,1) PRIMARY KEY,
    IdIntervencion INT NOT NULL REFERENCES Intervenciones(IdIntervencion),
    IdRepuesto INT NOT NULL REFERENCES Repuestos(IdRepuesto),
    Cantidad INT NOT NULL CHECK (Cantidad > 0)
);

-- Bitácora de errores
CREATE TABLE ErroresLog (
    IdError INT IDENTITY(1,1) PRIMARY KEY,
    Fecha DATETIME DEFAULT GETDATE(),
    NumeroError INT,
    MensajeError NVARCHAR(4000),
    Procedimiento VARCHAR(100)
);

-- Tablas de auditoría
CREATE TABLE Auditoria_Ordenes (
    IdAuditoria INT IDENTITY(1,1) PRIMARY KEY,
    IdOrden INT,
    Folio INT,
    Operacion VARCHAR(10),
    EstadoAnterior VARCHAR(20),
    EstadoNuevo VARCHAR(20),
    IdTecnicoAnterior INT,
    IdTecnicoNuevo INT,
    Fecha DATETIME DEFAULT GETDATE()
);

CREATE TABLE Auditoria_Intervenciones (
    IdAuditoria INT IDENTITY(1,1) PRIMARY KEY,
    IdIntervencion INT,
    IdOrden INT,
    Mensaje VARCHAR(100),
    Fecha DATETIME DEFAULT GETDATE()
);

CREATE TABLE Auditoria_Repuestos (
    IdAuditoria INT IDENTITY(1,1) PRIMARY KEY,
    IdRepuesto INT,
    SKU VARCHAR(30),
    ExistenciaAnterior INT,
    ExistenciaNueva INT,
    Fecha DATETIME DEFAULT GETDATE()
);
GO


-- 4. TRIGGERS

-- Auditoría de órdenes: inserción
CREATE TRIGGER trg_InsertOrden
ON Ordenes
AFTER INSERT
AS BEGIN
    INSERT INTO Auditoria_Ordenes (IdOrden, Folio, Operacion, EstadoAnterior, EstadoNuevo, IdTecnicoAnterior, IdTecnicoNuevo)
    SELECT IdOrden, Folio, 'INSERT', NULL, Estado, NULL, IdTecnico
    FROM inserted
END;
GO

-- Auditoría de órdenes: actualización
CREATE TRIGGER trg_UpdateOrden
ON Ordenes
AFTER UPDATE
AS BEGIN
    INSERT INTO Auditoria_Ordenes (IdOrden, Folio, Operacion, EstadoAnterior, EstadoNuevo, IdTecnicoAnterior, IdTecnicoNuevo)
    SELECT i.IdOrden, i.Folio, 'UPDATE', d.Estado, i.Estado, d.IdTecnico, i.IdTecnico
    FROM inserted i
    INNER JOIN deleted d ON i.IdOrden = d.IdOrden
END;
GO

-- Auditoría de órdenes: eliminación
CREATE TRIGGER trg_DeleteOrden
ON Ordenes
AFTER DELETE
AS BEGIN
    INSERT INTO Auditoria_Ordenes (IdOrden, Folio, Operacion, EstadoAnterior, EstadoNuevo, IdTecnicoAnterior, IdTecnicoNuevo)
    SELECT IdOrden, Folio, 'DELETE', Estado, NULL, IdTecnico, NULL
    FROM deleted
END;
GO

-- Auditoría de intervenciones: inserción
CREATE TRIGGER trg_InsertIntervencion
ON Intervenciones
AFTER INSERT
AS BEGIN
    INSERT INTO Auditoria_Intervenciones (IdIntervencion, IdOrden, Mensaje)
    SELECT IdIntervencion, IdOrden, 'Se registró una intervención'
    FROM inserted
END;
GO

-- Auditoría de repuestos: cambios de existencia
CREATE TRIGGER trg_UpdateRepuesto
ON Repuestos
AFTER UPDATE
AS BEGIN
    INSERT INTO Auditoria_Repuestos (IdRepuesto, SKU, ExistenciaAnterior, ExistenciaNueva)
    SELECT i.IdRepuesto, i.SKU, d.Existencia, i.Existencia
    FROM inserted i
    INNER JOIN deleted d ON i.IdRepuesto = d.IdRepuesto
END;
GO

-- Al cerrar una orden, el equipo vuelve a Operativo
-- (solo si ya no le quedan órdenes abiertas o asignadas)
CREATE TRIGGER trg_EquipoOperativo
ON Ordenes
AFTER UPDATE
AS BEGIN
    UPDATE Equipos
    SET Estado = 'Operativo'
    WHERE IdEquipo IN (SELECT IdEquipo FROM inserted WHERE Estado = 'Cerrada')
    AND NOT EXISTS (
        SELECT 1 FROM Ordenes
        WHERE Ordenes.IdEquipo = Equipos.IdEquipo
        AND Ordenes.Estado IN ('Abierta', 'Asignada')
    )
END;
GO


-- 5. PROCEDIMIENTOS 
-- Abrir orden: devuelve el folio generado
CREATE PROCEDURE sp_AbrirOrden
    @IdEquipo INT,
    @Prioridad INT = 3
AS BEGIN
    BEGIN TRY
        BEGIN TRANSACTION

        IF NOT EXISTS (SELECT 1 FROM Equipos WHERE IdEquipo = @IdEquipo)
        BEGIN
            THROW 50001, 'El equipo no existe.', 1;
        END

        DECLARE @Folio INT = NEXT VALUE FOR Seq_FolioOrden;

        INSERT INTO Ordenes (Folio, IdEquipo, Prioridad)
        VALUES (@Folio, @IdEquipo, @Prioridad);

        UPDATE Equipos
        SET Estado = 'En Mantenimiento'
        WHERE IdEquipo = @IdEquipo;

        COMMIT TRANSACTION
        SELECT @Folio AS Folio;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        INSERT INTO ErroresLog (NumeroError, MensajeError, Procedimiento)
        VALUES (ERROR_NUMBER(), ERROR_MESSAGE(), 'sp_AbrirOrden');
        THROW;
    END CATCH
END;
GO

-- Asignar técnico a una orden
CREATE PROCEDURE sp_AsignarTecnico
    @IdOrden INT,
    @IdTecnico INT
AS BEGIN
    BEGIN TRY
        BEGIN TRANSACTION

        IF NOT EXISTS (SELECT 1 FROM Ordenes WHERE IdOrden = @IdOrden AND Estado IN ('Abierta', 'Asignada'))
        BEGIN
            THROW 50002, 'La orden no existe o ya está cerrada.', 1;
        END

        IF NOT EXISTS (SELECT 1 FROM Tecnicos WHERE IdTecnico = @IdTecnico AND Activo = 1)
        BEGIN
            THROW 50003, 'El técnico no existe o no está activo.', 1;
        END

        UPDATE Ordenes
        SET IdTecnico = @IdTecnico,
            Estado = 'Asignada'
        WHERE IdOrden = @IdOrden;

        COMMIT TRANSACTION
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        INSERT INTO ErroresLog (NumeroError, MensajeError, Procedimiento)
        VALUES (ERROR_NUMBER(), ERROR_MESSAGE(), 'sp_AsignarTecnico');
        THROW;
    END CATCH
END;
GO

-- Cambiar la prioridad de una orden 
CREATE PROCEDURE sp_PriorizarOrden
    @IdOrden INT,
    @Prioridad INT
AS BEGIN
    BEGIN TRY
        BEGIN TRANSACTION

        IF NOT EXISTS (SELECT 1 FROM Ordenes WHERE IdOrden = @IdOrden AND Estado IN ('Abierta', 'Asignada'))
        BEGIN
            THROW 50004, 'La orden no existe o ya está cerrada.', 1;
        END

        UPDATE Ordenes
        SET Prioridad = @Prioridad
        WHERE IdOrden = @IdOrden;

        COMMIT TRANSACTION
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        INSERT INTO ErroresLog (NumeroError, MensajeError, Procedimiento)
        VALUES (ERROR_NUMBER(), ERROR_MESSAGE(), 'sp_PriorizarOrden');
        THROW;
    END CATCH
END;
GO

-- Cerrar orden: guarda la intervención con diagnóstico cifrado,
-- descuenta el repuesto (si se usó) y cierra la orden
CREATE PROCEDURE sp_CerrarOrden
    @IdOrden INT,
    @DiagnosticoTexto NVARCHAR(MAX),
    @NotaTecnicaTexto NVARCHAR(MAX),
    @IdRepuesto INT = NULL,
    @CantidadRepuesto INT = NULL
AS BEGIN
    DECLARE @IdIntervencion INT;
    DECLARE @Existencia INT;

    BEGIN TRY
        BEGIN TRANSACTION

        IF NOT EXISTS (SELECT 1 FROM Ordenes WHERE IdOrden = @IdOrden AND Estado = 'Asignada')
        BEGIN
            THROW 50005, 'La orden debe estar Asignada para poder cerrarla.', 1;
        END

        -- Primero validamos el repuesto, antes de guardar nada
        IF @IdRepuesto IS NOT NULL
        BEGIN
            IF @CantidadRepuesto IS NULL OR @CantidadRepuesto <= 0
            BEGIN
                THROW 50006, 'La cantidad de repuesto debe ser mayor a cero.', 1;
            END

            SELECT @Existencia = Existencia FROM Repuestos WHERE IdRepuesto = @IdRepuesto;

            IF @Existencia IS NULL
            BEGIN
                THROW 50007, 'El repuesto no existe.', 1;
            END

            IF @Existencia < @CantidadRepuesto
            BEGIN
                THROW 50008, 'Stock insuficiente para el repuesto solicitado.', 1;
            END
        END

        INSERT INTO Intervenciones (IdOrden) VALUES (@IdOrden);

        -- Una orden solo se cierra una vez, así que solo tiene una intervención
        SELECT @IdIntervencion = IdIntervencion FROM Intervenciones WHERE IdOrden = @IdOrden;

        OPEN SYMMETRIC KEY ClaveSimetricaMantenimiento
        DECRYPTION BY CERTIFICATE CertMantenimiento;

        INSERT INTO IntervencionesNotas (IdIntervencion, Diagnostico, NotaTecnica)
        VALUES (
            @IdIntervencion,
            ENCRYPTBYKEY(KEY_GUID('ClaveSimetricaMantenimiento'), @DiagnosticoTexto),
            ENCRYPTBYKEY(KEY_GUID('ClaveSimetricaMantenimiento'), @NotaTecnicaTexto)
        );

        CLOSE SYMMETRIC KEY ClaveSimetricaMantenimiento;

        IF @IdRepuesto IS NOT NULL
        BEGIN
            UPDATE Repuestos
            SET Existencia = Existencia - @CantidadRepuesto
            WHERE IdRepuesto = @IdRepuesto;

            INSERT INTO Consumos (IdIntervencion, IdRepuesto, Cantidad)
            VALUES (@IdIntervencion, @IdRepuesto, @CantidadRepuesto);
        END

        UPDATE Ordenes
        SET Estado = 'Cerrada',
            Cierre = GETDATE()
        WHERE IdOrden = @IdOrden;

        COMMIT TRANSACTION
    END TRY
    BEGIN CATCH
        -- Cerrar la llave si quedó abierta
        IF EXISTS (SELECT 1 FROM sys.openkeys WHERE key_name = 'ClaveSimetricaMantenimiento')
            CLOSE SYMMETRIC KEY ClaveSimetricaMantenimiento;

        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;

        INSERT INTO ErroresLog (NumeroError, MensajeError, Procedimiento)
        VALUES (ERROR_NUMBER(), ERROR_MESSAGE(), 'sp_CerrarOrden');
        THROW;
    END CATCH
END;
GO

-- Consultar diagnósticos descifrados de una orden
CREATE PROCEDURE sp_ConsultarIntervencionesDescifradas
    @IdOrden INT
AS BEGIN
    OPEN SYMMETRIC KEY ClaveSimetricaMantenimiento
    DECRYPTION BY CERTIFICATE CertMantenimiento;

    SELECT
        i.IdIntervencion,
        o.Folio,
        i.Fecha,
        CONVERT(NVARCHAR(MAX), DECRYPTBYKEY(n.Diagnostico)) AS DiagnosticoOriginal,
        CONVERT(NVARCHAR(MAX), DECRYPTBYKEY(n.NotaTecnica)) AS NotaTecnicaOriginal
    FROM Intervenciones i
    INNER JOIN IntervencionesNotas n ON i.IdIntervencion = n.IdIntervencion
    INNER JOIN Ordenes o ON i.IdOrden = o.IdOrden
    WHERE i.IdOrden = @IdOrden;

    CLOSE SYMMETRIC KEY ClaveSimetricaMantenimiento;
END;
GO

-- Registrar equipo con código automático 
CREATE PROCEDURE sp_RegistrarEquipo
    @IdArea INT
AS BEGIN
    BEGIN TRY
        BEGIN TRANSACTION

        IF NOT EXISTS (SELECT 1 FROM Areas WHERE IdArea = @IdArea)
        BEGIN
            THROW 50010, 'El área no existe.', 1;
        END

        DECLARE @Numero INT = NEXT VALUE FOR Seq_CodigoEquipo;
        DECLARE @Codigo VARCHAR(20) = CONCAT('EQ-', @Numero);

        INSERT INTO Equipos (IdArea, Codigo)
        VALUES (@IdArea, @Codigo);

        COMMIT TRANSACTION
        SELECT @Codigo AS Codigo;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        INSERT INTO ErroresLog (NumeroError, MensajeError, Procedimiento)
        VALUES (ERROR_NUMBER(), ERROR_MESSAGE(), 'sp_RegistrarEquipo');
        THROW;
    END CATCH
END;
GO

-- Registrar repuesto con SKU automático (REP-1, REP-2...)
CREATE PROCEDURE sp_RegistrarRepuesto
    @Nombre NVARCHAR(100),
    @Existencia INT
AS BEGIN
    BEGIN TRY
        BEGIN TRANSACTION

        DECLARE @Numero INT = NEXT VALUE FOR Seq_SkuRepuesto;
        DECLARE @SKU VARCHAR(30) = CONCAT('REP-', @Numero);

        -- Si la existencia es negativa, el CHECK de la tabla lo rechaza
        INSERT INTO Repuestos (SKU, Nombre, Existencia)
        VALUES (@SKU, @Nombre, @Existencia);

        COMMIT TRANSACTION
        SELECT @SKU AS SKU;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        INSERT INTO ErroresLog (NumeroError, MensajeError, Procedimiento)
        VALUES (ERROR_NUMBER(), ERROR_MESSAGE(), 'sp_RegistrarRepuesto');
        THROW;
    END CATCH
END;
GO

-- Ajustar existencias (positivo = entrada, negativo = salida)
-- Si la salida deja el stock negativo, el CHECK lo rechaza y se hace ROLLBACK
CREATE PROCEDURE sp_AjustarExistencia
    @IdRepuesto INT,
    @Cantidad INT
AS BEGIN
    BEGIN TRY
        BEGIN TRANSACTION

        IF NOT EXISTS (SELECT 1 FROM Repuestos WHERE IdRepuesto = @IdRepuesto)
        BEGIN
            THROW 50014, 'El repuesto no existe.', 1;
        END

        UPDATE Repuestos
        SET Existencia = Existencia + @Cantidad
        WHERE IdRepuesto = @IdRepuesto;

        COMMIT TRANSACTION
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        INSERT INTO ErroresLog (NumeroError, MensajeError, Procedimiento)
        VALUES (ERROR_NUMBER(), ERROR_MESSAGE(), 'sp_AjustarExistencia');
        THROW;
    END CATCH
END;
GO


-- 6. VISTA E ÍNDICES
CREATE VIEW vw_OrdenesDetalladas
AS
SELECT
    o.IdOrden,
    o.Folio,
    e.Codigo AS CodigoEquipo,
    a.Nombre AS Area,
    t.Nombre AS TecnicoAsignado,
    o.Apertura,
    o.Cierre,
    o.Estado AS EstadoOrden,
    o.Prioridad,
    CASE o.Prioridad
        WHEN 5 THEN 'Crítica'
        WHEN 4 THEN 'Alta'
        WHEN 3 THEN 'Media'
        WHEN 2 THEN 'Baja'
        ELSE 'Muy Baja'
    END AS NivelPrioridad
FROM Ordenes o
INNER JOIN Equipos e ON o.IdEquipo = e.IdEquipo
INNER JOIN Areas a ON e.IdArea = a.IdArea
LEFT JOIN Tecnicos t ON o.IdTecnico = t.IdTecnico;
GO

CREATE INDEX IDX_Ordenes_Estado ON Ordenes(Estado);
CREATE INDEX IDX_Ordenes_IdEquipo ON Ordenes(IdEquipo);
CREATE INDEX IDX_Ordenes_IdTecnico ON Ordenes(IdTecnico);
GO


-- 7. REPORTES

-- Ranking de fallas por equipo, con clasificación de criticidad
CREATE PROCEDURE sp_ReporteRankingEquipos
AS BEGIN
    SELECT
        e.Codigo AS Equipo,
        a.Nombre AS Area,
        COUNT(o.IdOrden) AS TotalOrdenes,
        CASE
            WHEN AVG(CAST(o.Prioridad AS FLOAT)) >= 4.0 THEN 'Criticidad ALTA'
            WHEN AVG(CAST(o.Prioridad AS FLOAT)) >= 2.5 THEN 'Criticidad MEDIA'
            ELSE 'Criticidad BAJA'
        END AS Criticidad
    FROM Equipos e
    INNER JOIN Areas a ON e.IdArea = a.IdArea
    LEFT JOIN Ordenes o ON e.IdEquipo = o.IdEquipo
    GROUP BY e.Codigo, a.Nombre
    ORDER BY TotalOrdenes DESC
END;
GO

-- Fallas por área según el estado de las órdenes
CREATE PROCEDURE sp_ReporteFallasPorArea
AS BEGIN
    SELECT
        a.Nombre AS Area,
        COUNT(o.IdOrden) AS TotalFallas,
        SUM(CASE WHEN o.Estado = 'Abierta' THEN 1 ELSE 0 END) AS Abiertas,
        SUM(CASE WHEN o.Estado = 'Asignada' THEN 1 ELSE 0 END) AS Asignadas,
        SUM(CASE WHEN o.Estado = 'Cerrada' THEN 1 ELSE 0 END) AS Cerradas
    FROM Areas a
    LEFT JOIN Equipos e ON a.IdArea = e.IdArea
    LEFT JOIN Ordenes o ON e.IdEquipo = o.IdEquipo
    GROUP BY a.Nombre
    ORDER BY TotalFallas DESC
END;
GO

-- PIVOT: órdenes cerradas por área y por mes del año que se indique
CREATE PROCEDURE sp_ReporteMatrizPivotMensual
    @Anio INT
AS BEGIN
    SELECT
        Area,
        ISNULL([1], 0) AS Enero,
        ISNULL([2], 0) AS Febrero,
        ISNULL([3], 0) AS Marzo,
        ISNULL([4], 0) AS Abril,
        ISNULL([5], 0) AS Mayo,
        ISNULL([6], 0) AS Junio,
        ISNULL([7], 0) AS Julio,
        ISNULL([8], 0) AS Agosto,
        ISNULL([9], 0) AS Septiembre,
        ISNULL([10], 0) AS Octubre,
        ISNULL([11], 0) AS Noviembre,
        ISNULL([12], 0) AS Diciembre
    FROM (
        SELECT a.Nombre AS Area, MONTH(o.Cierre) AS Mes, o.IdOrden
        FROM Areas a
        INNER JOIN Equipos e ON a.IdArea = e.IdArea
        INNER JOIN Ordenes o ON e.IdEquipo = o.IdEquipo
        WHERE o.Estado = 'Cerrada' AND YEAR(o.Cierre) = @Anio
    ) AS Fuente
    PIVOT (
        COUNT(IdOrden) FOR Mes IN ([1],[2],[3],[4],[5],[6],[7],[8],[9],[10],[11],[12])
    ) AS Matriz
END;
GO


-- 8. PRUEBAS
--EXEC sp_AbrirOrden @IdEquipo = 1, @Prioridad = 5;
--EXEC sp_AsignarTecnico @IdOrden = 1, @IdTecnico = 1;
--EXEC sp_CerrarOrden @IdOrden = 1,
--@DiagnosticoTexto = N'Falla en rodamiento', @NotaTecnicaTexto = N'Se cambió la pieza',
--@IdRepuesto = 1, @CantidadRepuesto = 1;
 --EXEC sp_ConsultarIntervencionesDescifradas @IdOrden = 1;
--SELECT * FROM Auditoria_Ordenes;
--EXEC sp_ReporteMatrizPivotMensual @Anio = 2026;

--INSERT INTO Areas (Nombre) VALUES ('Línea de Ensamble A');
--INSERT INTO Tecnicos (Nombre, Correo) VALUES ('Carlos Gómez', 'cgomez@mantenimiento.com');
--EXEC sp_RegistrarEquipo @IdArea = 1;
--EXEC sp_RegistrarRepuesto @Nombre = N'Rodamiento 6205', @Existencia = 3;


-- MEJORAS DE AUDITORÍA Y SEGURIDAD
USE MantenimientoIndustrialDB2;
GO

-- 1. AUDITORÍA: USUARIO Y OPERACIÓN
ALTER TABLE Auditoria_Ordenes
ADD Usuario VARCHAR(100) NULL DEFAULT SYSTEM_USER;

ALTER TABLE Auditoria_Intervenciones
ADD Usuario VARCHAR(100) NULL DEFAULT SYSTEM_USER;

ALTER TABLE Auditoria_Repuestos
ADD Operacion VARCHAR(10) NULL DEFAULT 'UPDATE',
    Usuario VARCHAR(100) NULL DEFAULT SYSTEM_USER;
GO


-- CUENTAS DE USUARIO DE LA APLICACIÓN
USE MantenimientoIndustrialDB2;
GO

-- Tabla de cuentas (las contraseñas se guardan en la aplicación web, no aquí)
CREATE TABLE UsuariosApp (
    IdUsuario INT IDENTITY(1,1) PRIMARY KEY,
    NombreUsuario VARCHAR(50) NOT NULL UNIQUE,
    NombreCompleto NVARCHAR(100) NOT NULL,
    Rol VARCHAR(20) NOT NULL
        CHECK (Rol IN ('Administrador', 'Supervisor', 'Tecnico')),
    IdTecnico INT NULL REFERENCES Tecnicos(IdTecnico),
    Activo BIT NOT NULL DEFAULT 1,
    FechaAlta DATETIME NOT NULL DEFAULT GETDATE()
);
GO


-- Registrar usuario: si el rol es Tecnico también crea el técnico
CREATE PROCEDURE sp_RegistrarUsuario
    @NombreUsuario VARCHAR(50),
    @NombreCompleto NVARCHAR(100),
    @Rol VARCHAR(20),
    @Correo VARCHAR(150) = NULL
AS BEGIN
    BEGIN TRY
        BEGIN TRANSACTION

        IF @Rol NOT IN ('Administrador', 'Supervisor', 'Tecnico')
        BEGIN
            THROW 50020, 'El rol indicado no es válido.', 1;
        END

        IF @Rol = 'Tecnico' AND (@Correo IS NULL OR LTRIM(RTRIM(@Correo)) = '')
        BEGIN
            THROW 50021, 'El técnico debe tener un correo.', 1;
        END

        IF EXISTS (SELECT 1 FROM UsuariosApp WHERE NombreUsuario = @NombreUsuario)
        BEGIN
            THROW 50022, 'El nombre de usuario ya está registrado.', 1;
        END

        IF @Rol = 'Tecnico' AND EXISTS (SELECT 1 FROM Tecnicos WHERE Correo = @Correo)
        BEGIN
            THROW 50023, 'Ya existe un técnico con ese correo.', 1;
        END

        DECLARE @IdTecnico INT = NULL;

        IF @Rol = 'Tecnico'
        BEGIN
            INSERT INTO Tecnicos (Nombre, Correo)
            VALUES (@NombreCompleto, @Correo);

            SET @IdTecnico = SCOPE_IDENTITY();
        END

        INSERT INTO UsuariosApp (NombreUsuario, NombreCompleto, Rol, IdTecnico)
        VALUES (@NombreUsuario, @NombreCompleto, @Rol, @IdTecnico);

        COMMIT TRANSACTION
        SELECT @IdTecnico AS IdTecnico;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        INSERT INTO ErroresLog (NumeroError, MensajeError, Procedimiento)
        VALUES (ERROR_NUMBER(), ERROR_MESSAGE(), 'sp_RegistrarUsuario');
        THROW;
    END CATCH
END;
GO


-- Activar o desactivar una cuenta (y su técnico, si lo tiene)
CREATE PROCEDURE sp_CambiarEstadoUsuario
    @NombreUsuario VARCHAR(50),
    @Activo BIT
AS BEGIN
    BEGIN TRY
        BEGIN TRANSACTION

        IF NOT EXISTS (SELECT 1 FROM UsuariosApp WHERE NombreUsuario = @NombreUsuario)
        BEGIN
            THROW 50024, 'El usuario no existe.', 1;
        END

        UPDATE Tecnicos
        SET Activo = @Activo
        WHERE IdTecnico = (SELECT IdTecnico FROM UsuariosApp WHERE NombreUsuario = @NombreUsuario);

        UPDATE UsuariosApp
        SET Activo = @Activo
        WHERE NombreUsuario = @NombreUsuario;

        COMMIT TRANSACTION
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        INSERT INTO ErroresLog (NumeroError, MensajeError, Procedimiento)
        VALUES (ERROR_NUMBER(), ERROR_MESSAGE(), 'sp_CambiarEstadoUsuario');
        THROW;
    END CATCH
END;
GO


-- Cuenta del administrador (ya existe como superusuario en Django).
-- Las demás cuentas se registran desde la página web.
INSERT INTO UsuariosApp (NombreUsuario, NombreCompleto, Rol, IdTecnico)
VALUES ('admin', N'Administrador', 'Administrador', NULL);
GO


-- Pruebas
--EXEC sp_RegistrarUsuario @NombreUsuario = 'laura', @NombreCompleto = N'Laura Martinez', @Rol = 'Tecnico', @Correo = 'lmartinez@mantenimiento.com';
--EXEC sp_CambiarEstadoUsuario @NombreUsuario = 'laura', @Activo = 0;
--SELECT * FROM UsuariosApp;
--SELECT * FROM Tecnicos;
