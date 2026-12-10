import os
import threading
from pathlib import Path

BD_PRUEBAS = Path(__file__).parent / "prueba.db"
os.environ["DATABASE_URL"] = f"sqlite:///{BD_PRUEBAS}"

import pytest
from werkzeug.serving import make_server

from app import app as flask_app
from models import Categoria, Producto, Usuario, db

CLAVES = {
    "admin": "admin123",
    "vendedor": "venta123",
    "almacenista": "almacen123",
    "consultar": "consulta123",
}


@pytest.fixture
def app():
    flask_app.config.update(TESTING=True)
    with flask_app.app_context():
        db.drop_all()
        db.create_all()

        for rol, clave in CLAVES.items():
            u = Usuario(nombre_usuario=rol, nombre_completo=f"Usuario {rol.capitalize()}",
                        correo_electronico=f"{rol}@prueba.com", rol=rol)
            u.set_password(clave)
            db.session.add(u)

        cat = Categoria(nombre="Electronica", descripcion="Productos electronicos")
        db.session.add(cat)
        db.session.flush()
        db.session.add(Producto(codigo="ELE-001", nombre="Mouse USB", categoria_id=cat.id,
                                precio=450, stock=20, stock_minimo=5))
        db.session.add(Producto(codigo="ELE-002", nombre="Teclado", categoria_id=cat.id,
                                precio=900, stock=3, stock_minimo=5))
        db.session.commit()

        yield flask_app
        db.session.remove()


@pytest.fixture
def cliente(app):
    return app.test_client()


@pytest.fixture
def entrar(cliente):
    def _entrar(usuario, clave=None):
        cliente.get("/logout")
        return cliente.post("/login", data={"usuario": usuario, "password": clave or CLAVES[usuario]},
                            follow_redirects=True)
    return _entrar


def buscar_producto(codigo):
    db.session.expire_all()
    return Producto.query.filter_by(codigo=codigo).first()


@pytest.fixture
def servidor(app):
    srv = make_server("127.0.0.1", 5001, app, threaded=True)
    hilo = threading.Thread(target=srv.serve_forever, daemon=True)
    hilo.start()
    yield "http://127.0.0.1:5001"
    srv.shutdown()
    srv.server_close()