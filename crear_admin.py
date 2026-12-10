from getpass import getpass

from app import app
from models import Usuario, db

with app.app_context():
    print("=== Crear usuario administrador ===")
    nombre_usuario = input("Nombre de usuario: ").strip()
    nombre_completo = input("Nombre completo: ").strip()
    correo = input("Correo electronico: ").strip()
    password = getpass("Contrasena (no se ve al escribir): ")

    if Usuario.query.filter_by(nombre_usuario=nombre_usuario).first():
        print("Ese usuario ya existe.")
    else:
        admin = Usuario(
            nombre_usuario=nombre_usuario,
            nombre_completo=nombre_completo,
            correo_electronico=correo,
            rol="admin",
        )
        admin.set_password(password)
        db.session.add(admin)
        db.session.commit()
        print(f"Administrador '{nombre_usuario}' creado correctamente.")