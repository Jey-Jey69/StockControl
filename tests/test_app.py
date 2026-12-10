from conftest import buscar_producto
from models import Categoria, Movimiento, Usuario, db

def test_login_correcto_muestra_panel(entrar):
    r = entrar("admin")
    assert "Hola, Usuario" in r.get_data(as_text=True)


def test_login_incorrecto_muestra_error(entrar):
    r = entrar("admin", "clave-mala")
    assert "Usuario o contraseña incorrectos" in r.get_data(as_text=True)


def test_sin_sesion_redirige_al_login(cliente):
    r = cliente.get("/")
    assert r.status_code == 302
    assert "/login" in r.headers["Location"]


def test_usuario_inactivo_no_puede_entrar(entrar):
    u = Usuario.query.filter_by(nombre_usuario="vendedor").first()
    u.activo = False
    db.session.commit()
    r = entrar("vendedor")
    assert "Usuario o contraseña incorrectos" in r.get_data(as_text=True)


def datos_producto(**cambios):
    datos = {"codigo": "OFI-100", "nombre": "Engrapadora", "descripcion": "Metalica",
             "categoria_id": Categoria.query.first().id, "precio": "250",
             "stock": "12", "stock_minimo": "3"}
    datos.update(cambios)
    return datos


def test_crear_producto_registra_stock_inicial(cliente, entrar):
    entrar("admin")
    r = cliente.post("/productos/nuevo", data=datos_producto(), follow_redirects=True)
    assert "Producto registrado" in r.get_data(as_text=True)
    p = buscar_producto("OFI-100")
    assert p.stock == 12
    assert Movimiento.query.filter_by(producto_id=p.id, motivo="Stock inicial").count() == 1


def test_no_permite_codigo_repetido(cliente, entrar):
    entrar("admin")
    r = cliente.post("/productos/nuevo", data=datos_producto(codigo="ELE-001"), follow_redirects=True)
    assert "Ya existe un producto con ese código" in r.get_data(as_text=True)


def test_no_permite_precio_negativo(cliente, entrar):
    entrar("admin")
    r = cliente.post("/productos/nuevo", data=datos_producto(precio="-10"), follow_redirects=True)
    assert "No se permiten valores negativos" in r.get_data(as_text=True)
    assert buscar_producto("OFI-100") is None


def test_buscar_producto_por_nombre(cliente, entrar):
    entrar("admin")
    html = cliente.get("/productos?q=mouse").get_data(as_text=True)
    assert "Mouse USB" in html
    assert "Teclado" not in html


def mover(cliente, codigo, tipo, cantidad):
    return cliente.post("/movimientos", data={"producto_id": buscar_producto(codigo).id, "tipo": tipo,
                                              "cantidad": str(cantidad), "motivo": "Prueba"},
                        follow_redirects=True)


def test_entrada_aumenta_stock(cliente, entrar):
    entrar("admin")
    mover(cliente, "ELE-002", "ENTRADA", 10)
    assert buscar_producto("ELE-002").stock == 13


def test_salida_disminuye_stock(cliente, entrar):
    entrar("admin")
    mover(cliente, "ELE-001", "SALIDA", 5)
    assert buscar_producto("ELE-001").stock == 15


def test_salida_mayor_al_stock_es_rechazada(cliente, entrar):
    entrar("admin")
    r = mover(cliente, "ELE-001", "SALIDA", 100)
    assert "Stock insuficiente" in r.get_data(as_text=True)
    assert buscar_producto("ELE-001").stock == 20


def test_panel_muestra_alerta_de_stock_bajo(cliente, entrar):
    entrar("admin")
    html = cliente.get("/").get_data(as_text=True)
    assert "3 / mín. 5" in html


def test_vendedor_no_puede_registrar_entradas(cliente, entrar):
    entrar("vendedor")
    r = mover(cliente, "ELE-001", "ENTRADA", 5)
    assert r.status_code == 403
    assert buscar_producto("ELE-001").stock == 20


def test_vendedor_no_puede_crear_productos(cliente, entrar):
    entrar("vendedor")
    assert cliente.get("/productos/nuevo").status_code == 403


def test_vendedor_no_puede_ver_usuarios(cliente, entrar):
    entrar("vendedor")
    assert cliente.get("/usuarios").status_code == 403


def test_almacenista_puede_registrar_entradas(cliente, entrar):
    entrar("almacenista")
    mover(cliente, "ELE-002", "ENTRADA", 7)
    assert buscar_producto("ELE-002").stock == 10


def test_admin_crea_usuario(cliente, entrar):
    entrar("admin")
    r = cliente.post("/usuarios", data={"nombre_usuario": "nuevo", "nombre_completo": "Nuevo Usuario",
                                        "correo": "nuevo@prueba.com", "telefono": "", "rol": "vendedor",
                                        "password": "secreta1", "confirmar": "secreta1"},
                     follow_redirects=True)
    assert "Usuario nuevo creado" in r.get_data(as_text=True)
    assert entrar("nuevo", "secreta1").status_code == 200
    assert "Hola, Nuevo" in entrar("nuevo", "secreta1").get_data(as_text=True)


def test_contrasena_corta_es_rechazada(cliente, entrar):
    entrar("admin")
    r = cliente.post("/usuarios", data={"nombre_usuario": "corto", "nombre_completo": "Corto",
                                        "correo": "corto@prueba.com", "rol": "vendedor",
                                        "password": "123", "confirmar": "123"},
                     follow_redirects=True)
    assert "al menos 6 caracteres" in r.get_data(as_text=True)


def test_admin_restablece_contrasena(cliente, entrar):
    entrar("admin")
    vendedor = Usuario.query.filter_by(nombre_usuario="vendedor").first()
    cliente.post(f"/usuarios/{vendedor.id}/password", data={"nueva": "nueva123", "confirmar": "nueva123"})
    assert "Hola, Usuario" in entrar("vendedor", "nueva123").get_data(as_text=True)


def test_cambiar_contrasena_con_actual_incorrecta(cliente, entrar):
    entrar("vendedor")
    r = cliente.post("/perfil", data={"actual": "mala", "nueva": "otra123", "confirmar": "otra123"},
                     follow_redirects=True)
    assert "La contraseña actual no es correcta" in r.get_data(as_text=True)


def test_no_elimina_categoria_con_productos(cliente, entrar):
    entrar("admin")
    cat = Categoria.query.first()
    r = cliente.post(f"/categorias/{cat.id}/eliminar", follow_redirects=True)
    assert "No se puede eliminar" in r.get_data(as_text=True)


def test_exportar_csv(cliente, entrar):
    entrar("admin")
    r = cliente.get("/reportes/inventario.csv")
    assert r.mimetype == "text/csv"
    contenido = r.data.decode("utf-8-sig")
    assert "Mouse USB" in contenido and "Teclado" in contenido