"""Interfaz web demostrativa de PVIA."""

from __future__ import annotations

import secrets
from collections.abc import Callable
from datetime import timedelta
from decimal import Decimal
from functools import wraps
from pathlib import Path
from typing import Any

from config import get_settings
from flask import Flask, abort, jsonify, redirect, render_template, request, session, url_for

from db.repositorio_pg import RepositorioPVIA
from src.asistente_ia import AsistenteIAError, recomendar_productos
from src.autenticacion_web import (
    FormatoHashNoCompatible,
    RolAplicacionNoReconocido,
    autenticar_usuario,
    es_identidad_valida,
)
from src.catalogo import buscar_productos
from src.inventario import generar_alertas_stock
from src.recomendaciones import generar_recomendaciones
from src.ventas import crear_proforma


def create_app(
    repo: RepositorioPVIA | None = None,
    authenticator: Callable[[str, str], dict[str, object] | None] | None = None,
) -> Flask:
    settings = repo.settings if repo is not None else get_settings()
    app = Flask(
        __name__,
        template_folder=str(Path(__file__).with_name("templates")),
        static_folder=str(Path(__file__).with_name("static")),
    )
    app.config.update(
        SECRET_KEY=settings.web_secret or secrets.token_urlsafe(32),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=settings.web_cookie_secure,
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    )

    repositorio = repo or RepositorioPVIA(settings)
    verificar_credenciales = authenticator
    if verificar_credenciales is None and repositorio.settings.mode == "postgres":
        def autenticar_desde_base(
            correo: str,
            password: str,
        ) -> dict[str, object] | None:
            return autenticar_usuario(repositorio, correo, password)

        verificar_credenciales = autenticar_desde_base

    def usuario_activo() -> dict[str, Any] | None:
        usuario = session.get("usuario")
        return usuario if isinstance(usuario, dict) else None

    def requiere_roles(*roles_permitidos: str):
        def decorar(vista: Callable[..., Any]) -> Callable[..., Any]:
            @wraps(vista)
            def protegida(*args: Any, **kwargs: Any) -> Any:
                usuario = usuario_activo()
                if usuario is None:
                    if request.path.startswith("/api/"):
                        return jsonify({"error": "Inicia sesión para continuar"}), 401
                    return redirect(url_for("login"))
                if usuario.get("rol") not in roles_permitidos:
                    if request.path.startswith("/api/"):
                        return jsonify({"error": "No tienes permiso para esta acción"}), 403
                    abort(403)
                return vista(*args, **kwargs)

            return protegida

        return decorar

    @app.get("/")
    def index():
        usuario = usuario_activo()
        if usuario is None:
            return redirect(url_for("login"))
        destino = (
            "inventario"
            if usuario.get("rol") in {"admin", "inventory", "auditor"}
            else "pos"
        )
        return redirect(url_for(destino))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if usuario_activo() is not None:
            return redirect(url_for("index"))
        if request.method == "POST":
            correo = request.form.get("correo", "").strip()
            password = request.form.get("password", "")
            if not correo or not password:
                return render_template(
                    "login.html",
                    error="Ingresa tu correo y contraseña.",
                    correo=correo,
                )
            if verificar_credenciales is None:
                return render_template(
                    "login.html",
                    error="El acceso requiere APP_MODE=postgres y la base configurada.",
                    correo=correo,
                )
            try:
                identidad = verificar_credenciales(correo, password)
            except (FormatoHashNoCompatible, RolAplicacionNoReconocido) as exc:
                app.logger.warning("Login rechazado por configuración de cuenta: %s", exc)
                identidad = None
                mensaje = (
                    "No se pudo iniciar sesión. Contacta al administrador para "
                    "restablecer tu acceso."
                )
            else:
                mensaje = "Correo o contraseña incorrectos, o la cuenta está inactiva."
            if not es_identidad_valida(identidad):
                return render_template(
                    "login.html",
                    error=mensaje,
                    correo=correo,
                )
            session.clear()
            session.permanent = True
            session["usuario"] = identidad
            session["cart"] = []
            session["price_list"] = "cliente_final"
            session["id_cliente"] = None
            destino = (
                "inventario"
                if identidad["rol"] in {"admin", "inventory", "auditor"}
                else "pos"
            )
            return redirect(url_for(destino))

        return render_template(
            "login.html",
            correo="",
            error=None,
        )

    @app.get("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.get("/pos")
    @requiere_roles("seller", "admin")
    def pos():
        termino = request.args.get("q", "").strip()
        catalogo = repositorio.obtener_catalogo()
        resultados = buscar_productos(termino, catalogo) if termino else []
        lista = session.get("price_list", "cliente_final")
        clientes = (
            repositorio.obtener_clientes_activos()
            if repositorio.settings.mode == "postgres"
            else []
        )
        cart = session.get("cart", [])
        proforma = None
        if cart:
            try:
                proforma = crear_proforma(
                    [{"codigo": item["codigo"], "cantidad": item["cantidad"]} for item in cart],
                    lista,
                    catalogo,
                )
            except ValueError:
                proforma = None

        detalles = []
        if proforma:
            for detalle in proforma["detalles"]:
                producto = catalogo[str(detalle["codigo"])]
                detalles.append({
                    "codigo": detalle["codigo"],
                    "nombre": producto["nombre"],
                    "cantidad": detalle["cantidad"],
                    "precio": detalle["precio_unitario"],
                    "subtotal": detalle["subtotal"],
                    "unidad": producto["unidad_medida"],
                })

        return render_template(
            "pos.html",
            usuario=usuario_activo(),
            lista=lista,
            base_datos=repositorio.settings.mode == "postgres",
            clientes=clientes,
            cliente_seleccionado=session.get("id_cliente"),
            termino=termino,
            resultados=resultados,
            detalles=detalles,
            subtotal=proforma["total"] if proforma else Decimal("0"),
            iva=(
                (proforma["total"] * Decimal("0.15")).quantize(Decimal("0.01"))
                if proforma
                else Decimal("0")
            ),
            recomendaciones=_recomendaciones_para_resultados(resultados),
            asistente_configurado=bool(settings.groq_api_key),
        )

    def _recomendaciones_para_resultados(resultados):
        if not resultados:
            return {}
        catalogo = repositorio.obtener_catalogo()
        recomendadas = {}
        for producto in resultados[:3]:
            codigo = str(producto["codigo"])
            recomendadas[codigo] = generar_recomendaciones(codigo, catalogo)
        return recomendadas

    @app.post("/api/assistant")
    @requiere_roles("seller", "admin")
    def asistente_catalogo():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict) or not isinstance(payload.get("consulta"), str):
            return jsonify({"error": "Escribe qué necesita el cliente."}), 400

        catalogo = repositorio.obtener_catalogo()
        try:
            resultado = recomendar_productos(
                payload["consulta"],
                catalogo,
                settings.groq_api_key,
                settings.groq_model,
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except AsistenteIAError as exc:
            return jsonify({"error": str(exc)}), exc.status_code

        lista = session.get("price_list", "cliente_final")
        sugerencias = []
        for sugerencia in resultado["suggestions"]:
            producto = catalogo.get(sugerencia["codigo"])
            if producto is None:
                continue
            precios = producto.get("precios")
            if not isinstance(precios, dict) or lista not in precios:
                raise RuntimeError("No se pudo obtener el precio actual del catálogo.")
            stock = Decimal(str(producto["stock"]))
            sugerencias.append(
                {
                    "codigo": str(producto["codigo"]),
                    "nombre": str(producto["nombre"]),
                    "motivo": sugerencia["motivo"],
                    "stock": format(stock, "f"),
                    "disponible": stock > 0,
                    "precio": f"{Decimal(str(precios[lista])):.2f}",
                }
            )
        return jsonify(
            {
                "message": resultado["message"],
                "suggestions": sugerencias,
                "questions": resultado["questions"],
            }
        )

    @app.post("/api/cart/add")
    @requiere_roles("seller", "admin")
    def add_cart():
        codigo = request.form.get("codigo", "").upper()
        cantidad = request.form.get("cantidad", "1")
        catalogo = repositorio.obtener_catalogo()
        try:
            proforma = crear_proforma(
                [{"codigo": codigo, "cantidad": cantidad}],
                session.get("price_list", "cliente_final"),
                catalogo,
            )
            cart = session.get("cart", [])
            existente = next((item for item in cart if item["codigo"] == codigo), None)
            if existente:
                existente["cantidad"] = str(
                    Decimal(existente["cantidad"]) + proforma["detalles"][0]["cantidad"]
                )
            else:
                cart.append({
                    "codigo": codigo,
                    "cantidad": str(proforma["detalles"][0]["cantidad"]),
                })
            session["cart"] = cart
            return jsonify({"ok": True})
        except (ValueError, KeyError) as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400

    @app.post("/api/cart/remove")
    @requiere_roles("seller", "admin")
    def remove_cart():
        codigo = request.form.get("codigo", "").upper()
        session["cart"] = [
            item for item in session.get("cart", []) if item["codigo"] != codigo
        ]
        session.modified = True
        return jsonify({"ok": True})

    @app.post("/api/price-list")
    @requiere_roles("seller", "admin")
    def set_price_list():
        lista = request.form.get("lista", "cliente_final")
        if repositorio.settings.mode == "postgres" and lista != "cliente_final":
            return jsonify({
                "ok": False,
                "error": "La base de datos solo tiene un precio unitario por producto.",
            }), 400
        if lista not in {"cliente_final", "integrador", "especial"}:
            return jsonify({"ok": False, "error": "Lista no válida"}), 400
        session["price_list"] = lista
        return jsonify({"ok": True})

    @app.post("/api/client")
    @requiere_roles("seller", "admin")
    def set_client():
        if repositorio.settings.mode != "postgres":
            return jsonify({
                "ok": False,
                "error": "La selección de cliente requiere PostgreSQL",
            }), 400
        try:
            id_cliente = int(request.form.get("id_cliente", ""))
        except ValueError:
            return jsonify({"ok": False, "error": "Selecciona un cliente válido"}), 400
        clientes = repositorio.obtener_clientes_activos()
        if not any(cliente["id_cliente"] == id_cliente for cliente in clientes):
            return jsonify({"ok": False, "error": "El cliente no existe o está inactivo"}), 400
        session["id_cliente"] = id_cliente
        return jsonify({"ok": True})

    @app.post("/api/sale")
    @requiere_roles("seller", "admin")
    def confirm_sale():
        cart = session.get("cart", [])
        if not cart:
            return jsonify({"ok": False, "error": "El carrito está vacío"}), 400
        usuario = usuario_activo()
        id_cliente = session.get("id_cliente")
        if repositorio.settings.mode == "postgres" and id_cliente is None:
            return jsonify({"ok": False, "error": "Selecciona un cliente antes de vender"}), 400
        try:
            proforma = crear_proforma(
                [{"codigo": item["codigo"], "cantidad": item["cantidad"]} for item in cart],
                session.get("price_list", "cliente_final"),
                repositorio.obtener_catalogo(),
            )
            venta = repositorio.guardar_venta(
                proforma,
                id_usuario=usuario["id_usuario"],
                id_cliente=id_cliente,
            )
            session["cart"] = []
            session.modified = True
            return jsonify({"ok": True, "id": venta["id_venta"]})
        except (ValueError, RuntimeError) as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400

    @app.get("/inventario")
    @requiere_roles("admin", "inventory", "auditor")
    def inventario():
        termino = request.args.get("q", "").strip()
        catalogo = repositorio.obtener_catalogo()
        productos = (
            buscar_productos(termino, catalogo)
            if termino
            else sorted(catalogo.values(), key=lambda item: str(item["codigo"]))
        )
        alertas = generar_alertas_stock(catalogo)
        ventas = repositorio.obtener_ventas()
        return render_template(
            "inventario.html",
            usuario=usuario_activo(),
            productos=productos,
            alertas=alertas,
            termino=termino,
            movimientos=repositorio.obtener_movimientos(),
            total_ventas=sum(
                Decimal(str(venta.get("total_facturado", venta["total"])))
                for venta in ventas
            ),
        )

    @app.post("/inventario/movimiento")
    @requiere_roles("admin", "inventory")
    def registrar_movimiento():
        try:
            repositorio.registrar_movimiento(
                request.form.get("codigo", ""),
                request.form.get("tipo", ""),
                request.form.get("cantidad", ""),
                request.form.get("motivo", "").strip() or "ajuste_desde_web",
                id_usuario=usuario_activo()["id_usuario"],
            )
            return redirect(url_for("inventario", ok="1"))
        except (ValueError, RuntimeError) as exc:
            return redirect(url_for("inventario", error=str(exc)))

    @app.get("/health")
    def health():
        return jsonify({"status": "ok"})

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
