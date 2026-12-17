"""Pruebas de integración básicas para el login y permisos web PVIA."""

from decimal import Decimal

import web_app
from config import Settings
from web_app import create_app

from db.repositorio_pg import RepositorioPVIA


def _settings(*, groq_api_key: str = "") -> Settings:
    return Settings(
        mode="memory",
        db_host="localhost",
        db_port=5432,
        db_name="pvia_db",
        db_user="pvia_app",
        db_password="",
        db_sslmode="prefer",
        groq_api_key=groq_api_key,
    )


def _authenticator(correo: str, password: str) -> dict[str, object] | None:
    cuentas = {
        "cajero@pvia.test": ("cajero-demo", "seller", "Cajero"),
        "admin@pvia.test": ("admin-demo", "admin", "Administrador"),
    }
    cuenta = cuentas.get(correo)
    if cuenta is None or password != cuenta[0]:
        return None
    return {
        "id_usuario": 1 if cuenta[1] == "seller" else 2,
        "nombre": "Usuario de prueba",
        "rol": cuenta[1],
        "rol_nombre": cuenta[2],
    }


def test_login_cajero_busca_y_confirma_venta_sin_poder_operar_inventario():
    repo = RepositorioPVIA(_settings())
    app = create_app(repo, _authenticator)
    app.config.update(TESTING=True)
    client = app.test_client()

    login = client.post(
        "/login",
        data={
            "correo": "cajero@pvia.test",
            "password": "cajero-demo",
            "rol": "admin",
        },
    )
    assert login.status_code == 302
    assert login.headers["Location"].endswith("/pos")

    pos = client.get("/pos?q=bomba")
    assert pos.status_code == 200
    assert b"Bomba perif" in pos.data

    inventario = client.get("/inventario")
    assert inventario.status_code == 403

    agregado = client.post(
        "/api/cart/add",
        data={"codigo": "PRO-101", "cantidad": "1"},
    )
    assert agregado.status_code == 200
    assert agregado.get_json()["ok"] is True

    venta = client.post("/api/sale")
    assert venta.status_code == 200
    assert venta.get_json()["ok"] is True
    assert repo.obtener_catalogo()["PRO-101"]["stock"] == 11

    movimiento = client.post(
        "/inventario/movimiento",
        data={
            "codigo": "REL-401",
            "tipo": "ingreso",
            "cantidad": "5",
            "motivo": "reposicion_prueba",
        },
    )
    assert movimiento.status_code == 403
    assert repo.obtener_catalogo()["REL-401"]["stock"] == 0


def test_administrador_puede_consultar_inventario_y_registrar_movimientos():
    repo = RepositorioPVIA(_settings())
    app = create_app(repo, _authenticator)
    app.config.update(TESTING=True)
    client = app.test_client()

    client.post(
        "/login",
        data={"correo": "admin@pvia.test", "password": "admin-demo"},
    )

    inventario = client.get("/inventario")
    assert inventario.status_code == 200

    movimiento = client.post(
        "/inventario/movimiento",
        data={
            "codigo": "REL-401",
            "tipo": "ingreso",
            "cantidad": "5",
            "motivo": "reposicion_prueba",
        },
    )
    assert movimiento.status_code == 302
    assert repo.obtener_catalogo()["REL-401"]["stock"] == 5


def test_login_invalido_no_crea_sesion_y_memoria_no_acepta_credenciales_demo():
    repo = RepositorioPVIA(_settings())
    app = create_app(repo, _authenticator)
    app.config.update(TESTING=True)
    client = app.test_client()

    login = client.post(
        "/login",
        data={"correo": "cajero@pvia.test", "password": "incorrecta"},
    )
    assert login.status_code == 200
    assert b"incorrectos" in login.data
    assert client.get("/pos").status_code == 302

    app_sin_autenticador = create_app(RepositorioPVIA(_settings()))
    app_sin_autenticador.config.update(TESTING=True)
    respuesta = app_sin_autenticador.test_client().post(
        "/login",
        data={"correo": "cajero@pvia.test", "password": "cajero-demo"},
    )
    assert b"APP_MODE=postgres" in respuesta.data


def test_asistente_rehidrata_precio_y_stock_y_no_modifica_carrito(
    monkeypatch,
):
    repo = RepositorioPVIA(_settings(groq_api_key="test-key"))
    app = create_app(repo, _authenticator)
    app.config.update(TESTING=True)
    client = app.test_client()
    client.post(
        "/login",
        data={"correo": "cajero@pvia.test", "password": "cajero-demo"},
    )

    monkeypatch.setattr(
        web_app,
        "recomendar_productos",
        lambda *_args: {
            "message": "Una opción para revisar.",
            "suggestions": [
                {"codigo": "PRO-101", "motivo": "Coincide con el uso indicado."},
                {"codigo": "NO-999", "motivo": "No existe en el catálogo."},
            ],
            "questions": [],
        },
    )
    producto = repo.obtener_catalogo()["PRO-101"]
    precio = producto["precios"]["cliente_final"]
    stock = Decimal(str(producto["stock"]))

    response = client.post("/api/assistant", json={"consulta": "control de presión"})

    assert response.status_code == 200
    data = response.get_json()
    assert data["suggestions"] == [
        {
            "codigo": "PRO-101",
            "nombre": producto["nombre"],
            "motivo": "Coincide con el uso indicado.",
            "stock": format(stock, "f"),
            "disponible": stock > 0,
            "precio": f"{Decimal(str(precio)):.2f}",
        }
    ]
    assert client.get("/pos").status_code == 200
    assert repo.obtener_catalogo()["PRO-101"]["stock"] == stock


def test_asistente_requiere_sesion_y_clave_configurada():
    repo = RepositorioPVIA(_settings())
    app = create_app(repo, _authenticator)
    app.config.update(TESTING=True)
    client = app.test_client()

    assert client.post("/api/assistant", json={"consulta": "bomba"}).status_code == 401

    client.post(
        "/login",
        data={"correo": "cajero@pvia.test", "password": "cajero-demo"},
    )
    response = client.post("/api/assistant", json={"consulta": "bomba"})

    assert response.status_code == 503
    assert "GROQ_API_KEY" in response.get_json()["error"]
