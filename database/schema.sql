-- script de la base de datos

CREATE DATABASE Inventario;
GO

USE Inventario;
GO

CREATE TABLE Usuarios (
    id INT PRIMARY KEY IDENTITY(1,1),
    nombre_usuario VARCHAR(50) NOT NULL,
    nombre_completo VARCHAR(100) NOT NULL,
    correo_electronico VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    telefono VARCHAR(20) NULL,
    rol VARCHAR(20) NOT NULL
        CHECK (rol IN ('admin', 'supervisor', 'almacenista', 'vendedor', 'consultar')),
    activo BIT NOT NULL DEFAULT 1,
);
GO

CREATE TABLE Categorias (
    id INT PRIMARY KEY IDENTITY(1,1),
    nombre VARCHAR(60) NOT NULL UNIQUE,
    descripcion VARCHAR(200) NULL
);
GO

CREATE TABLE Productos (
    id INT PRIMARY KEY IDENTITY(1,1),
    codigo VARCHAR(30) NOT NULL UNIQUE,
    nombre VARCHAR(100) NOT NULL,
    descripcion VARCHAR(255) NULL,
    categoria_id INT NOT NULL
        FOREIGN KEY REFERENCES Categorias(id),
    precio DECIMAL(10,2) NOT NULL DEFAULT 0 CHECK (precio >= 0),
    stock INT NOT NULL DEFAULT 0 CHECK (stock >= 0),
    stock_minimo INT NOT NULL DEFAULT 5 CHECK (stock_minimo >= 0),
    activo BIT NOT NULL DEFAULT 1
);
GO

CREATE TABLE Movimientos (
    id INT PRIMARY KEY IDENTITY(1,1),
    producto_id INT NOT NULL
        FOREIGN KEY REFERENCES Productos(id),
    usuario_id INT NOT NULL
        FOREIGN KEY REFERENCES Usuarios(id),
    tipo VARCHAR(10) NOT NULL
        CHECK (tipo IN ('ENTRADA', 'SALIDA')),
    cantidad INT NOT NULL CHECK (cantidad > 0),
    motivo VARCHAR(200) NULL,
    fecha DATETIME NOT NULL DEFAULT GETDATE()
);
GO

INSERT INTO Categorias (nombre, descripcion) VALUES
('Electronica', 'Productos electronicos'),
('Oficina', 'Articulos de oficina'),
('Limpieza', 'Productos de limpieza');
GO