# StockControl

Sistema web de gestión de inventario desarrollado como Proyecto Final de Programación III.

## Tecnologías
- Python 3.13 + Flask
- SQL Server Express (SQLAlchemy + pyodbc)
- Bootstrap 5
- Pruebas: pytest + Playwright

## Funcionalidades (Release 1)
- Inicio de sesión con 5 roles: admin, supervisor, almacenista, vendedor y consultar
- Gestión de categorías y productos
- Entradas y salidas de inventario con validación de stock
- Alertas de stock bajo
- Gestión de usuarios y contraseñas
- Reportes y exportación a CSV

## Instalación
1. Crear la base de datos ejecutando `database/schema.sql` en SQL Server Management Studio.
2. Ajustar el servidor en `config.py`.
3. Instalar dependencias:
   ```
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
4. Crear el usuario administrador: `python crear_admin.py`
5. Ejecutar: `python app.py` y abrir http://127.0.0.1:5000

## Pruebas automatizadas
```
playwright install chromium
pytest
```
Las pruebas usan una base de datos SQLite temporal, no afectan los datos reales.

## Autor
Jeiry Jesus Garcia Herrera