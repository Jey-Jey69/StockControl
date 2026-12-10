from playwright.sync_api import Page, expect


def entrar(page: Page, url, usuario, clave):
    page.goto(f"{url}/login")
    page.fill("input[name=usuario]", usuario)
    page.fill("input[name=password]", clave)
    page.click("button[type=submit]")


def test_e2e_login_y_panel(page: Page, servidor):
    entrar(page, servidor, "admin", "admin123")
    expect(page.locator("h1")).to_contain_text("Hola")
    expect(page.locator(".kpi.rojo .valor")).to_have_text("1")
    page.screenshot(path="evidencias/01_panel.png", full_page=True)


def test_e2e_crear_producto(page: Page, servidor):
    entrar(page, servidor, "admin", "admin123")
    page.goto(f"{servidor}/productos")
    page.click("text=Nuevo producto")
    page.fill("input[name=codigo]", "OFI-100")
    page.fill("input[name=nombre]", "Engrapadora")
    page.fill("input[name=descripcion]", "Engrapadora metalica")
    page.select_option("select[name=categoria_id]", label="Electronica")
    page.fill("input[name=precio]", "250")
    page.fill("input[name=stock]", "12")
    page.fill("input[name=stock_minimo]", "3")
    page.click("button:has-text('Guardar')")
    expect(page.locator(".alert")).to_contain_text("Producto registrado")
    expect(page.locator("table")).to_contain_text("Engrapadora")
    page.screenshot(path="evidencias/02_producto_creado.png", full_page=True)


def test_e2e_registrar_salida(page: Page, servidor):
    entrar(page, servidor, "admin", "admin123")
    page.goto(f"{servidor}/movimientos")
    page.select_option("select[name=producto_id]", label="ELE-001 · Mouse USB (stock: 20)")
    page.select_option("select[name=tipo]", "SALIDA")
    page.fill("input[name=cantidad]", "5")
    page.fill("input[name=motivo]", "Venta")
    page.click("button:has-text('Registrar')")
    expect(page.locator(".alert")).to_contain_text("Salida de 5 unidad(es) de Mouse USB")
    page.screenshot(path="evidencias/03_salida.png", full_page=True)


def test_e2e_salida_sin_stock_suficiente(page: Page, servidor):
    entrar(page, servidor, "admin", "admin123")
    page.goto(f"{servidor}/movimientos")
    page.select_option("select[name=producto_id]", label="ELE-002 · Teclado (stock: 3)")
    page.select_option("select[name=tipo]", "SALIDA")
    page.fill("input[name=cantidad]", "50")
    page.click("button:has-text('Registrar')")
    expect(page.locator(".alert")).to_contain_text("Stock insuficiente")
    page.screenshot(path="evidencias/04_stock_insuficiente.png", full_page=True)


def test_e2e_vendedor_sin_permiso(page: Page, servidor):
    entrar(page, servidor, "vendedor", "venta123")
    expect(page.locator(".sidebar")).not_to_contain_text("Usuarios")
    page.goto(f"{servidor}/usuarios")
    expect(page.locator("h1")).to_contain_text("No tienes permiso")
    page.screenshot(path="evidencias/05_sin_permiso.png", full_page=True)