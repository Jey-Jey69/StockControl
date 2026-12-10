import csv
import io
from functools import wraps

from flask import (Flask, Response, abort, flash, g, redirect, render_template,
                   request, session, url_for)
from sqlalchemy import func, or_

from config import DATABASE_URL
from models import Categoria, Movimiento, Producto, Usuario, db

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = DATABASE_URL
app.config["SECRET_KEY"] = "clave-secreta-stockcontrol"
db.init_app(app)

ROLES = ["admin", "supervisor", "almacenista", "vendedor", "consultar"]

# Que puede hacer cada rol
PERMISOS = {
    "admin":       {"productos", "categorias", "entradas", "salidas", "reportes", "usuarios"},
    "supervisor":  {"productos", "categorias", "entradas", "salidas", "reportes"},
    "almacenista": {"entradas"},
    "vendedor":    {"salidas"},
    "consultar":   {"reportes"},
}


# ---------------- Sesion y permisos ----------------
@app.before_request
def cargar_usuario():
    g.usuario = None
    if "usuario_id" in session:
        usuario = db.session.get(Usuario, session["usuario_id"])
        if usuario and usuario.activo:
            g.usuario = usuario
        else:
            session.clear()


def tiene_permiso(permiso):
    return g.usuario is not None and permiso in PERMISOS.get(g.usuario.rol, set())


@app.context_processor
def variables_plantillas():
    return {"usuario_actual": g.get("usuario"), "puede": tiene_permiso}


def login_requerido(funcion):
    @wraps(funcion)
    def verificar(*args, **kwargs):
        if g.usuario is None:
            flash("Debe iniciar sesión.", "warning")
            return redirect(url_for("login"))
        return funcion(*args, **kwargs)
    return verificar


def permiso_requerido(permiso):
    def decorador(funcion):
        @wraps(funcion)
        @login_requerido
        def verificar(*args, **kwargs):
            if not tiene_permiso(permiso):
                abort(403)
            return funcion(*args, **kwargs)
        return verificar
    return decorador


def obtener_o_404(modelo, id):
    objeto = db.session.get(modelo, id)
    if objeto is None:
        abort(404)
    return objeto


# ---------------- Login ----------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if g.usuario:
        return redirect(url_for("inicio"))
    if request.method == "POST":
        usuario = Usuario.query.filter_by(nombre_usuario=request.form["usuario"].strip()).first()
        if usuario and usuario.activo and usuario.check_password(request.form["password"]):
            session.clear()
            session["usuario_id"] = usuario.id
            return redirect(url_for("inicio"))
        flash("Usuario o contraseña incorrectos.", "danger")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Sesión cerrada.", "info")
    return redirect(url_for("login"))


# ---------------- Panel ----------------
@app.route("/")
@login_requerido
def inicio():
    productos = Producto.query.filter_by(activo=True).all()
    return render_template(
        "inicio.html",
        total_productos=len(productos),
        unidades=sum(p.stock for p in productos),
        valor_total=sum(float(p.precio) * p.stock for p in productos),
        stock_bajo=[p for p in productos if p.stock <= p.stock_minimo],
        ultimos=Movimiento.query.order_by(Movimiento.fecha.desc()).limit(6).all(),
    )


# ---------------- Categorias ----------------
def guardar_categoria(categoria):
    nombre = request.form.get("nombre", "").strip()
    descripcion = request.form.get("descripcion", "").strip() or None
    if not nombre:
        flash("El nombre es obligatorio.", "danger")
        return
    repetida = Categoria.query.filter(Categoria.nombre == nombre, Categoria.id != (categoria.id or 0)).first()
    if repetida:
        flash("Ya existe una categoría con ese nombre.", "danger")
        return
    categoria.nombre = nombre
    categoria.descripcion = descripcion
    db.session.add(categoria)
    db.session.commit()
    flash("Categoría guardada.", "success")


@app.route("/categorias", methods=["GET", "POST"])
@login_requerido
def categorias():
    if request.method == "POST":
        if not tiene_permiso("categorias"):
            abort(403)
        guardar_categoria(Categoria())
        return redirect(url_for("categorias"))

    editar = None
    if request.args.get("editar") and tiene_permiso("categorias"):
        editar = db.session.get(Categoria, request.args.get("editar", type=int))
    lista = Categoria.query.order_by(Categoria.nombre).all()
    return render_template("categorias.html", categorias=lista, editar=editar)


@app.route("/categorias/<int:id>/editar", methods=["POST"])
@permiso_requerido("categorias")
def editar_categoria(id):
    guardar_categoria(obtener_o_404(Categoria, id))
    return redirect(url_for("categorias"))


@app.route("/categorias/<int:id>/eliminar", methods=["POST"])
@permiso_requerido("categorias")
def eliminar_categoria(id):
    categoria = obtener_o_404(Categoria, id)
    if any(p.activo for p in categoria.productos):
        flash("No se puede eliminar: la categoría tiene productos.", "danger")
    elif categoria.productos:
        flash("No se puede eliminar: la categoría tiene productos eliminados "
              "que conservan su historial de movimientos.", "danger")
    else:
        db.session.delete(categoria)
        db.session.commit()
        flash("Categoría eliminada.", "success")
    return redirect(url_for("categorias"))


# ---------------- Productos ----------------
@app.route("/productos")
@login_requerido
def productos():
    texto = request.args.get("q", "").strip()
    categoria_id = request.args.get("categoria", type=int)
    solo_bajo = request.args.get("bajo") == "1"

    consulta = Producto.query.filter_by(activo=True)
    if texto:
        patron = f"%{texto}%"
        consulta = consulta.filter(or_(Producto.nombre.ilike(patron), Producto.codigo.ilike(patron)))
    if categoria_id:
        consulta = consulta.filter_by(categoria_id=categoria_id)
    if solo_bajo:
        consulta = consulta.filter(Producto.stock <= Producto.stock_minimo)

    return render_template(
        "productos.html",
        productos=consulta.order_by(Producto.nombre).all(),
        categorias=Categoria.query.order_by(Categoria.nombre).all(),
        texto=texto, categoria_id=categoria_id, solo_bajo=solo_bajo,
    )


def llenar_producto(producto):
    """Valida el formulario y pasa los datos al producto. Lanza ValueError si algo esta mal."""
    f = request.form
    codigo = f.get("codigo", "").strip().upper()
    nombre = f.get("nombre", "").strip()
    if not codigo or not nombre:
        raise ValueError("Código y nombre son obligatorios.")
    try:
        precio = float(f.get("precio") or 0)
        stock_minimo = int(f.get("stock_minimo") or 0)
        stock = int(f.get("stock") or 0)
        categoria_id = int(f.get("categoria_id") or 0)
    except ValueError:
        raise ValueError("Precio y cantidades deben ser números.")
    if precio < 0 or stock_minimo < 0 or stock < 0:
        raise ValueError("No se permiten valores negativos.")
    if not db.session.get(Categoria, categoria_id):
        raise ValueError("Seleccione una categoría válida.")
    repetido = Producto.query.filter(Producto.codigo == codigo, Producto.id != (producto.id or 0)).first()
    if repetido:
        raise ValueError("Ya existe un producto con ese código.")

    producto.codigo = codigo
    producto.nombre = nombre
    producto.descripcion = f.get("descripcion", "").strip() or None
    producto.precio = precio
    producto.stock_minimo = stock_minimo
    producto.categoria_id = categoria_id
    if producto.id is None:
        producto.stock = stock
    return stock


@app.route("/productos/nuevo", methods=["GET", "POST"])
@permiso_requerido("productos")
def nuevo_producto():
    producto = Producto()
    if request.method == "POST":
        try:
            stock_inicial = llenar_producto(producto)
            db.session.add(producto)
            if stock_inicial > 0:
                db.session.add(Movimiento(producto=producto, usuario=g.usuario, tipo="ENTRADA",
                                          cantidad=stock_inicial, motivo="Stock inicial"))
            db.session.commit()
            flash("Producto registrado.", "success")
            return redirect(url_for("productos"))
        except ValueError as e:
            flash(str(e), "danger")
    return render_template("producto_form.html", producto=producto, datos=request.form,
                           categorias=Categoria.query.order_by(Categoria.nombre).all())


@app.route("/productos/<int:id>/editar", methods=["GET", "POST"])
@permiso_requerido("productos")
def editar_producto(id):
    producto = obtener_o_404(Producto, id)
    if request.method == "POST":
        try:
            llenar_producto(producto)
            db.session.commit()
            flash("Producto actualizado.", "success")
            return redirect(url_for("productos"))
        except ValueError as e:
            db.session.rollback()
            flash(str(e), "danger")
    return render_template("producto_form.html", producto=producto, datos=request.form,
                           categorias=Categoria.query.order_by(Categoria.nombre).all())


@app.route("/productos/<int:id>/eliminar", methods=["POST"])
@permiso_requerido("productos")
def eliminar_producto(id):
    producto = obtener_o_404(Producto, id)
    producto.activo = False
    db.session.commit()
    flash(f"Producto {producto.nombre} eliminado.", "success")
    return redirect(url_for("productos"))


# ---------------- Movimientos ----------------
def tipos_permitidos():
    """Tipos de movimiento que el usuario actual puede registrar segun su rol."""
    tipos = []
    if tiene_permiso("entradas"):
        tipos.append("ENTRADA")
    if tiene_permiso("salidas"):
        tipos.append("SALIDA")
    return tipos


def registrar_movimiento(tipo):
    producto = db.session.get(Producto, request.form.get("producto_id", type=int) or 0)
    if producto is None or not producto.activo:
        raise ValueError("Seleccione un producto válido.")
    try:
        cantidad = int(request.form.get("cantidad", ""))
    except ValueError:
        raise ValueError("La cantidad debe ser un número entero.")
    if cantidad <= 0:
        raise ValueError("La cantidad debe ser mayor que cero.")
    if tipo == "SALIDA" and cantidad > producto.stock:
        raise ValueError(f"Stock insuficiente. Disponible: {producto.stock}.")

    producto.stock += cantidad if tipo == "ENTRADA" else -cantidad
    db.session.add(Movimiento(producto=producto, usuario=g.usuario, tipo=tipo, cantidad=cantidad,
                              motivo=request.form.get("motivo", "").strip() or None))
    db.session.commit()
    flash(f"{tipo.capitalize()} de {cantidad} unidad(es) de {producto.nombre} registrada.", "success")


@app.route("/movimientos", methods=["GET", "POST"])
@login_requerido
def movimientos():
    permitidos = tipos_permitidos()
    if request.method == "POST":
        tipo = request.form.get("tipo", "")
        if tipo not in permitidos:
            abort(403)
        try:
            registrar_movimiento(tipo)
        except ValueError as e:
            db.session.rollback()
            flash(str(e), "danger")
        return redirect(url_for("movimientos"))

    producto_id = request.args.get("producto", type=int)
    tipo = request.args.get("tipo", "")
    consulta = Movimiento.query
    if producto_id:
        consulta = consulta.filter_by(producto_id=producto_id)
    if tipo in ("ENTRADA", "SALIDA"):
        consulta = consulta.filter_by(tipo=tipo)

    return render_template(
        "movimientos.html",
        movimientos=consulta.order_by(Movimiento.fecha.desc()).all(),
        productos=Producto.query.filter_by(activo=True).order_by(Producto.nombre).all(),
        tipos_permitidos=permitidos, producto_id=producto_id, tipo=tipo,
    )


# ---------------- Usuarios ----------------
def llenar_usuario(usuario):
    """Valida los datos generales del usuario. Lanza ValueError si algo esta mal."""
    f = request.form
    nombre_completo = f.get("nombre_completo", "").strip()
    correo = f.get("correo", "").strip().lower()
    telefono = f.get("telefono", "").strip() or None
    rol = f.get("rol", "")
    if not nombre_completo or not correo:
        raise ValueError("Nombre completo y correo son obligatorios.")
    if "@" not in correo:
        raise ValueError("Correo electrónico inválido.")
    if rol not in ROLES:
        raise ValueError("Seleccione un rol válido.")
    repetido = Usuario.query.filter(Usuario.correo_electronico == correo,
                                    Usuario.id != (usuario.id or 0)).first()
    if repetido:
        raise ValueError("Ese correo ya está registrado.")

    usuario.nombre_completo = nombre_completo
    usuario.correo_electronico = correo
    usuario.telefono = telefono
    usuario.rol = rol


def validar_password(nueva, confirmar):
    if len(nueva) < 6:
        raise ValueError("La contraseña debe tener al menos 6 caracteres.")
    if nueva != confirmar:
        raise ValueError("Las contraseñas no coinciden.")


@app.route("/usuarios", methods=["GET", "POST"])
@permiso_requerido("usuarios")
def usuarios():
    if request.method == "POST":
        try:
            nombre_usuario = request.form.get("nombre_usuario", "").strip()
            if not nombre_usuario:
                raise ValueError("El nombre de usuario es obligatorio.")
            if Usuario.query.filter_by(nombre_usuario=nombre_usuario).first():
                raise ValueError("Ese nombre de usuario ya existe.")
            validar_password(request.form.get("password", ""), request.form.get("confirmar", ""))

            usuario = Usuario(nombre_usuario=nombre_usuario)
            llenar_usuario(usuario)
            usuario.set_password(request.form["password"])
            db.session.add(usuario)
            db.session.commit()
            flash(f"Usuario {nombre_usuario} creado.", "success")
            return redirect(url_for("usuarios"))
        except ValueError as e:
            flash(str(e), "danger")

    return render_template("usuarios.html", usuarios=Usuario.query.order_by(Usuario.nombre_usuario).all(),
                           roles=ROLES, datos=request.form)


@app.route("/usuarios/<int:id>/editar", methods=["GET", "POST"])
@permiso_requerido("usuarios")
def editar_usuario(id):
    usuario = obtener_o_404(Usuario, id)
    if request.method == "POST":
        activo = request.form.get("activo") == "1"
        try:
            if usuario.id == g.usuario.id and (request.form.get("rol") != "admin" or not activo):
                raise ValueError("No puedes quitarte el rol de admin ni desactivarte a ti mismo.")
            llenar_usuario(usuario)
            usuario.activo = activo
            db.session.commit()
            flash("Usuario actualizado.", "success")
            return redirect(url_for("usuarios"))
        except ValueError as e:
            db.session.rollback()
            flash(str(e), "danger")
    return render_template("usuario_editar.html", u=usuario, roles=ROLES)


@app.route("/usuarios/<int:id>/password", methods=["POST"])
@permiso_requerido("usuarios")
def restablecer_password(id):
    usuario = obtener_o_404(Usuario, id)
    try:
        validar_password(request.form.get("nueva", ""), request.form.get("confirmar", ""))
        usuario.set_password(request.form["nueva"])
        db.session.commit()
        flash(f"Contraseña de {usuario.nombre_usuario} restablecida.", "success")
    except ValueError as e:
        flash(str(e), "danger")
    return redirect(url_for("editar_usuario", id=id))


# ---------------- Mi perfil ----------------
@app.route("/perfil", methods=["GET", "POST"])
@login_requerido
def perfil():
    if request.method == "POST":
        try:
            if not g.usuario.check_password(request.form.get("actual", "")):
                raise ValueError("La contraseña actual no es correcta.")
            validar_password(request.form.get("nueva", ""), request.form.get("confirmar", ""))
            g.usuario.set_password(request.form["nueva"])
            db.session.commit()
            flash("Contraseña actualizada.", "success")
        except ValueError as e:
            flash(str(e), "danger")
        return redirect(url_for("perfil"))
    return render_template("perfil.html")


# ---------------- Reportes ----------------
@app.route("/reportes")
@permiso_requerido("reportes")
def reportes():
    productos = Producto.query.filter_by(activo=True).all()

    por_categoria = []
    for c in Categoria.query.order_by(Categoria.nombre).all():
        lista = [p for p in productos if p.categoria_id == c.id]
        por_categoria.append({
            "nombre": c.nombre,
            "productos": len(lista),
            "unidades": sum(p.stock for p in lista),
            "valor": sum(float(p.precio) * p.stock for p in lista),
        })

    def total(tipo):
        return db.session.query(func.coalesce(func.sum(Movimiento.cantidad), 0)) \
                         .filter(Movimiento.tipo == tipo).scalar()

    return render_template(
        "reportes.html",
        por_categoria=por_categoria,
        valor_total=sum(c["valor"] for c in por_categoria),
        entradas=total("ENTRADA"),
        salidas=total("SALIDA"),
        stock_bajo=sorted([p for p in productos if p.stock <= p.stock_minimo], key=lambda p: p.nombre),
    )


@app.route("/reportes/inventario.csv")
@permiso_requerido("reportes")
def exportar_csv():
    salida = io.StringIO()
    escritor = csv.writer(salida)
    escritor.writerow(["Codigo", "Nombre", "Categoria", "Precio", "Stock", "Stock minimo", "Valor total", "Estado"])
    for p in Producto.query.filter_by(activo=True).order_by(Producto.nombre).all():
        escritor.writerow([
            p.codigo, p.nombre, p.categoria.nombre, f"{float(p.precio):.2f}", p.stock, p.stock_minimo,
            f"{float(p.precio) * p.stock:.2f}", "Stock bajo" if p.stock <= p.stock_minimo else "Disponible",
        ])
    # \ufeff hace que Excel reconozca los acentos
    return Response("\ufeff" + salida.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=inventario.csv"})


# ---------------- Errores ----------------
@app.errorhandler(403)
def sin_permiso(e):
    return render_template("error.html", codigo=403, mensaje="No tienes permiso para esto"), 403


@app.errorhandler(404)
def no_encontrado(e):
    return render_template("error.html", codigo=404, mensaje="Página no encontrada"), 404


if __name__ == "__main__":
    app.run(debug=True)