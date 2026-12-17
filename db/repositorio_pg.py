"""Adaptador de persistencia PVIA para memoria o PostgreSQL."""

from __future__ import annotations

import json
from copy import deepcopy
from datetime import date
from decimal import Decimal
from typing import Any

from config import Settings, get_settings

from src._comun import a_decimal, texto_requerido
from src.datos_iniciales import (
    CATALOGO_INICIAL,
    CATEGORIAS_INICIALES,
    LISTAS_PRECIOS,
    UNIDADES_MEDIDA,
)
from src.inventario import registrar_ingreso, registrar_salida
from src.ventas import calcular_total_venta, crear_proforma


class RepositorioPVIA:
    """Guarda el catálogo, movimientos y ventas en memoria o en una conexión PostgreSQL."""

    def __init__(
        self,
        settings: Settings | None = None,
        catalogo_inicial: dict[str, dict[str, object]] | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._catalogo: dict[str, dict[str, object]] = deepcopy(
            catalogo_inicial if catalogo_inicial is not None else CATALOGO_INICIAL
        )
        self._movimientos: list[dict[str, object]] = []
        self._ventas: list[dict[str, object]] = []
        self._connection: Any = None

        if self.settings.mode == "postgres":
            try:
                import psycopg
            except ImportError as exc:
                raise RuntimeError(
                    "Falta el adaptador PostgreSQL. Instálalo con: "
                    "pip install -e \".[postgres]\""
                ) from exc
            self._connection = psycopg.connect(
                host=self.settings.db_host,
                port=self.settings.db_port,
                dbname=self.settings.db_name,
                user=self.settings.db_user,
                password=self.settings.db_password,
                sslmode=self.settings.db_sslmode,
                connect_timeout=5,
                autocommit=True,
            )

    def _conexion(self) -> Any:
        """Devuelve la conexión o informa que el repositorio está en modo memoria."""
        if self._connection is None:
            raise RuntimeError("Esta operación requiere APP_MODE=postgres")
        return self._connection

    def inicializar_catalogo_si_vacio(self) -> None:
        """Carga los datos sintéticos una sola vez cuando PostgreSQL no tiene productos."""
        if self.settings.mode == "memory":
            return

        connection = self._conexion()
        with connection.transaction(), connection.cursor() as cursor:
            cursor.execute("SELECT EXISTS (SELECT 1 FROM producto)")
            if cursor.fetchone()[0]:
                return

            cursor.execute(
                """
                    SELECT EXISTS (
                        SELECT 1
                        FROM information_schema.columns
                        WHERE table_schema = 'public'
                          AND table_name = 'producto'
                          AND column_name = 'codigo'
                    )
                    """
            )
            if not cursor.fetchone()[0]:
                raise RuntimeError(
                    "El catálogo está vacío y su esquema no es el del prototipo; "
                    "no se cargarán productos sintéticos."
                )

            for categoria in CATEGORIAS_INICIALES:
                cursor.execute(
                    "INSERT INTO categoria (nombre) VALUES (%s) ON CONFLICT (nombre) DO NOTHING",
                    (categoria,),
                )
            for unidad in UNIDADES_MEDIDA:
                cursor.execute(
                    "INSERT INTO unidad_medida (nombre) VALUES (%s) "
                    "ON CONFLICT (nombre) DO NOTHING",
                    (unidad,),
                )
            for lista in LISTAS_PRECIOS:
                cursor.execute(
                    "INSERT INTO lista_precios (nombre) VALUES (%s) "
                    "ON CONFLICT (nombre) DO NOTHING",
                    (lista,),
                )

            for producto in CATALOGO_INICIAL.values():
                cursor.execute(
                    """
                        INSERT INTO producto (
                            codigo, codigo_barras, nombre, id_categoria, seccion_percha,
                            marca, id_unidad, atributos_tecnicos, stock, stock_minimo
                        )
                        VALUES (
                            %s, %s, %s,
                            (SELECT id_categoria FROM categoria WHERE nombre = %s),
                            %s, %s,
                            (SELECT id_unidad FROM unidad_medida WHERE nombre = %s),
                            %s::jsonb, %s, %s
                        )
                        """,
                    (
                        producto["codigo"],
                        producto["codigo_barras"],
                        producto["nombre"],
                        producto["categoria"],
                        producto["seccion_percha"],
                        producto["marca"],
                        producto["unidad_medida"],
                        json.dumps(producto["atributos_tecnicos"], default=str),
                        producto["stock"],
                        producto["stock_minimo"],
                    ),
                )
                for lista, precio in producto["precios"].items():  # type: ignore[union-attr]
                    cursor.execute(
                        "INSERT INTO precio_producto (codigo_producto, lista, precio) "
                        "VALUES (%s, %s, %s)",
                        (producto["codigo"], lista, precio),
                    )
                for sinonimo in producto["sinonimos"]:  # type: ignore[union-attr]
                    cursor.execute(
                        "INSERT INTO sinonimo_local (codigo_producto, termino) VALUES (%s, %s)",
                        (producto["codigo"], sinonimo),
                    )
                for complemento in producto["complementos"]:  # type: ignore[union-attr]
                    cursor.execute(
                        "INSERT INTO complemento_producto "
                        "(codigo_producto, codigo_complemento) VALUES (%s, %s)",
                        (producto["codigo"], complemento),
                    )
                for equivalente in producto["equivalencias"]:  # type: ignore[union-attr]
                    cursor.execute(
                        "INSERT INTO equivalencia_producto "
                        "(codigo_producto, codigo_equivalente) VALUES (%s, %s)",
                        (producto["codigo"], equivalente),
                    )

    def obtener_catalogo(self) -> dict[str, dict[str, object]]:
        """Devuelve una copia del catálogo actual para las funciones puras."""
        if self.settings.mode == "memory":
            return deepcopy(self._catalogo)

        connection = self._conexion()
        catalogo: dict[str, dict[str, object]] = {}
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT p.id_producto, p.codigo_barra, p.nombre_producto,
                       c.nombre_categoria, u.nombre_unidad, u.abreviatura,
                       p.especificaciones_tecnicas, p.stock_actual, p.stock_minimo,
                       p.precio_unitario
                FROM producto AS p
                JOIN categoria AS c ON c.id_categoria = p.id_categoria
                JOIN unidad_medida AS u ON u.id_unidad = p.id_unidad
                WHERE COALESCE(p.activo, TRUE)
                ORDER BY p.id_producto
                """
            )
            for (
                id_producto,
                codigo_barra,
                nombre,
                categoria,
                nombre_unidad,
                abreviatura,
                especificaciones,
                stock,
                stock_minimo,
                precio,
            ) in cursor.fetchall():
                codigo = str(codigo_barra or f"PVIA-{id_producto}").strip().upper()
                unidad_cruda = str(nombre_unidad).casefold().strip()
                abreviatura_limpia = str(abreviatura).casefold().strip()
                unidades = {
                    "metro": "metro",
                    "m": "metro",
                    "rollo": "rollo",
                    "unidad": "unidad",
                    "und": "unidad",
                    "caja": "caja",
                }
                unidad = unidades.get(unidad_cruda) or unidades.get(abreviatura_limpia)
                if unidad is None:
                    raise ValueError(
                        f"Unidad de medida no soportada en el producto {codigo}"
                    )
                codigo_barras_normalizado = str(codigo_barra or codigo).strip()
                catalogo[codigo] = {
                    "codigo": codigo,
                    "id_producto": id_producto,
                    "codigo_barras": codigo_barras_normalizado,
                    "nombre": nombre,
                    "categoria": categoria,
                    "categoria_origen": categoria,
                    "seccion_percha": "No especificada",
                    "marca": "No especificada",
                    "unidad_medida": unidad,
                    "atributos_tecnicos": (
                        {"especificaciones": especificaciones}
                        if especificaciones and str(especificaciones).strip()
                        else {}
                    ),
                    "stock": stock,
                    "stock_minimo": stock_minimo,
                    "sinonimos": [],
                    "precios": {
                        "cliente_final": precio,
                        "integrador": precio,
                        "especial": precio,
                    },
                    "complementos": [],
                    "equivalencias": [],
                }

            if not catalogo:
                raise ValueError("El catálogo PostgreSQL está vacío; inicializa el catálogo.")

        return catalogo

    def obtener_clientes_activos(self) -> list[dict[str, object]]:
        """Devuelve los datos mínimos de clientes activos para seleccionar una venta."""
        if self.settings.mode == "memory":
            return []

        connection = self._conexion()
        with connection.cursor() as cursor:
            cursor.execute(
                """
                    SELECT id_cliente, identificacion, nombres, apellidos
                    FROM public.cliente
                    WHERE COALESCE(activo, TRUE)
                    ORDER BY nombres, apellidos, id_cliente
                    """
            )
            return [
                {
                    "id_cliente": id_cliente,
                    "identificacion": identificacion,
                    "nombre": " ".join(
                        parte for parte in (nombres, apellidos) if parte
                    ),
                }
                for id_cliente, identificacion, nombres, apellidos in cursor.fetchall()
            ]

    def obtener_usuario_login(self, correo: str) -> dict[str, object] | None:
        """Obtiene los campos mínimos para validar una cuenta de la aplicación."""
        if self.settings.mode != "postgres":
            raise RuntimeError("La autenticación requiere APP_MODE=postgres")

        correo_limpio = texto_requerido(correo, "correo").casefold()
        connection = self._conexion()
        with connection.cursor() as cursor:
            cursor.execute(
                """
                    SELECT u.id_usuario, u.nombre, u.apellido, u.password_hash,
                           u.estado, r.nombre_rol, r.activo
                    FROM public.usuario AS u
                    JOIN public.rol AS r ON r.id_rol = u.id_rol
                    WHERE lower(btrim(u.correo)) = %s
                    LIMIT 2
                    """,
                (correo_limpio,),
            )
            filas = cursor.fetchall()

        if len(filas) > 1:
            raise RuntimeError("El correo está duplicado en la tabla de usuarios")
        if not filas:
            return None

        id_usuario, nombre, apellido, password_hash, estado, nombre_rol, rol_activo = filas[0]
        return {
            "id_usuario": id_usuario,
            "nombre": nombre,
            "apellido": apellido,
            "password_hash": password_hash,
            "estado": estado,
            "nombre_rol": nombre_rol,
            "rol_activo": rol_activo,
        }

    def establecer_password_hash(self, correo: str, password_hash: str) -> None:
        """Actualiza el hash de una única cuenta identificada por su correo."""
        if self.settings.mode != "postgres":
            raise RuntimeError("El cambio de contraseña requiere APP_MODE=postgres")

        correo_limpio = texto_requerido(correo, "correo").casefold()
        hash_limpio = texto_requerido(password_hash, "password_hash")
        connection = self._conexion()
        with connection.transaction(), connection.cursor() as cursor:
            cursor.execute(
                """
                    SELECT id_usuario
                    FROM public.usuario
                    WHERE lower(btrim(correo)) = %s
                    FOR UPDATE
                    """,
                (correo_limpio,),
            )
            usuarios = cursor.fetchall()
            if not usuarios:
                raise ValueError("No existe una cuenta con ese correo; no se modificó nada.")
            if len(usuarios) > 1:
                raise RuntimeError("El correo coincide con más de una cuenta.")
            cursor.execute(
                """
                    UPDATE public.usuario
                    SET password_hash = %s, fecha_modificacion = CURRENT_TIMESTAMP
                    WHERE id_usuario = %s
                    """,
                (hash_limpio, usuarios[0][0]),
            )
            if cursor.rowcount != 1:
                raise RuntimeError("No se pudo actualizar la contraseña de la cuenta")

    def obtener_estado_usuario_para_reset(self, correo: str) -> bool | None:
        """Comprueba localmente si una cuenta existe y está activa, sin leer su hash."""
        if self.settings.mode != "postgres":
            raise RuntimeError("La autenticación requiere APP_MODE=postgres")

        correo_limpio = texto_requerido(correo, "correo").casefold()
        connection = self._conexion()
        with connection.cursor() as cursor:
            cursor.execute(
                """
                    SELECT estado
                    FROM public.usuario
                    WHERE lower(btrim(correo)) = %s
                    LIMIT 2
                    """,
                (correo_limpio,),
            )
            filas = cursor.fetchall()

        if len(filas) > 1:
            raise RuntimeError("El correo coincide con más de una cuenta.")
        if not filas:
            return None
        return filas[0][0] is True

    def registrar_movimiento(
        self,
        codigo: str,
        tipo: str,
        cantidad: Decimal | int | str,
        motivo: str,
        id_usuario: int | None = None,
    ) -> Decimal:
        """Registra un ingreso o salida y devuelve el stock resultante."""
        codigo_limpio = texto_requerido(codigo, "codigo").upper()
        movimiento = texto_requerido(tipo, "tipo").casefold()
        detalle = texto_requerido(motivo, "motivo")
        unidades = a_decimal(cantidad, "cantidad", minimo=Decimal("0"))
        if unidades == 0:
            raise ValueError("La cantidad del movimiento debe ser mayor que cero")
        if movimiento not in {"ingreso", "salida"}:
            raise ValueError("tipo debe ser 'ingreso' o 'salida'")

        if self.settings.mode == "memory":
            producto = self._catalogo.get(codigo_limpio)
            if producto is None:
                raise ValueError(f"No existe el producto {codigo_limpio}")
            stock = a_decimal(producto["stock"], "stock", minimo=Decimal("0"))  # type: ignore[arg-type]
            nuevo_stock = (
                registrar_ingreso(stock, unidades)
                if movimiento == "ingreso"
                else registrar_salida(stock, unidades)
            )
            producto["stock"] = nuevo_stock
            self._movimientos.append({
                "codigo": codigo_limpio,
                "tipo": movimiento,
                "cantidad": unidades,
                "motivo": detalle,
                "fecha": date.today(),
            })
            return nuevo_stock

        if isinstance(id_usuario, bool) or not isinstance(id_usuario, int) or id_usuario <= 0:
            raise ValueError("Se requiere un id_usuario válido para registrar el movimiento")

        connection = self._conexion()
        with connection.transaction(), connection.cursor() as cursor:
            cursor.execute(
                """
                    SELECT id_producto, stock_actual
                    FROM public.producto
                    WHERE COALESCE(NULLIF(upper(btrim(codigo_barra)), ''),
                                   'PVIA-' || id_producto::text) = %s
                      AND COALESCE(activo, TRUE)
                    FOR UPDATE
                    """,
                (codigo_limpio,),
            )
            producto = cursor.fetchone()
            if producto is None:
                raise ValueError(f"No existe el producto {codigo_limpio}")

            id_producto, stock = producto
            nuevo_stock = (
                registrar_ingreso(stock, unidades)
                if movimiento == "ingreso"
                else registrar_salida(stock, unidades)
            )
            cursor.execute(
                """
                    UPDATE public.producto
                    SET stock_actual = %s, fecha_modificacion = CURRENT_TIMESTAMP
                    WHERE id_producto = %s
                    """,
                (nuevo_stock, id_producto),
            )
            cursor.execute(
                """
                    INSERT INTO public.movimiento_inventario
                        (id_producto, id_usuario, tipo_movimiento, cantidad,
                         stock_anterior, stock_nuevo, motivo)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                (
                    id_producto,
                    id_usuario,
                    "INGRESO_MANUAL" if movimiento == "ingreso" else "SALIDA_MANUAL",
                    unidades,
                    stock,
                    nuevo_stock,
                    detalle,
                ),
            )
            return nuevo_stock

    def guardar_venta(
        self,
        proforma: dict[str, object],
        fecha: date | None = None,
        *,
        id_usuario: int | None = None,
        id_cliente: int | None = None,
    ) -> dict[str, object]:
        """Confirma y persiste una proforma; el trigger PostgreSQL protege el stock."""
        lista = texto_requerido(proforma.get("lista_precios"), "lista_precios").casefold()
        if lista not in LISTAS_PRECIOS:
            raise ValueError(f"Lista de precios no permitida: {lista}")
        if self.settings.mode == "postgres" and lista != "cliente_final":
            raise ValueError("La base de datos configurada solo tiene un precio unitario")
        detalles = proforma.get("detalles")
        if not isinstance(detalles, list) or not detalles:
            raise ValueError("La venta debe incluir detalles")
        total = a_decimal(proforma.get("total"), "total", minimo=Decimal("0"))  # type: ignore[arg-type]
        if total != calcular_total_venta(detalles):
            raise ValueError("El total no coincide con los subtotales")
        lineas = []
        for detalle in detalles:
            if not isinstance(detalle, dict):
                raise ValueError("Cada detalle de venta debe ser un mapeo")
            lineas.append({
                "codigo": detalle.get("codigo"),
                "cantidad": detalle.get("cantidad"),
            })
        catalogo_actual = self.obtener_catalogo()
        proforma_validada = crear_proforma(lineas, lista, catalogo_actual)
        if proforma_validada["total"] != total or proforma_validada["detalles"] != detalles:
            raise ValueError("Los detalles o precios no coinciden con el catálogo vigente")
        detalles = proforma_validada["detalles"]
        fecha_venta = fecha or date.today()
        if not isinstance(fecha_venta, date):
            raise ValueError("fecha debe ser una fecha válida")

        if self.settings.mode == "memory":
            nuevos_stocks: dict[str, Decimal] = {}
            for detalle in detalles:
                codigo = texto_requerido(detalle.get("codigo"), "codigo")
                producto = self._catalogo.get(codigo)
                if producto is None:
                    raise ValueError(f"No existe el producto {codigo}")
                stock_actual = nuevos_stocks.get(
                    codigo,
                    a_decimal(producto["stock"], "stock", minimo=Decimal("0")),
                )
                cantidad = a_decimal(
                    detalle.get("cantidad"), "cantidad", minimo=Decimal("0")
                )  # type: ignore[arg-type]
                nuevos_stocks[codigo] = registrar_salida(stock_actual, cantidad)

            for codigo, nuevo_stock in nuevos_stocks.items():
                self._catalogo[codigo]["stock"] = nuevo_stock
            venta = {
                "id_venta": len(self._ventas) + 1,
                "fecha": fecha_venta,
                "lista_precios": lista,
                "total": total,
                "detalles": deepcopy(detalles),
            }
            self._ventas.append(venta)
            for detalle in detalles:
                self._movimientos.append({
                    "codigo": str(detalle["codigo"]),
                    "tipo": "salida",
                    "cantidad": detalle["cantidad"],
                    "motivo": "venta_confirmada",
                    "fecha": fecha_venta,
                })
            return deepcopy(venta)

        if (
            isinstance(id_usuario, bool)
            or not isinstance(id_usuario, int)
            or id_usuario <= 0
        ):
            raise ValueError("Se requiere un id_usuario válido para guardar la venta")
        if (
            isinstance(id_cliente, bool)
            or not isinstance(id_cliente, int)
            or id_cliente <= 0
        ):
            raise ValueError("Se requiere seleccionar un cliente activo")

        subtotal = total
        iva = (subtotal * Decimal("0.15")).quantize(Decimal("0.01"))
        total_facturado = subtotal + iva
        connection = self._conexion()
        with connection.transaction(), connection.cursor() as cursor:
            cursor.execute(
                """
                    SELECT EXISTS (
                        SELECT 1
                        FROM public.usuario AS u
                        JOIN public.rol AS r ON r.id_rol = u.id_rol
                        WHERE u.id_usuario = %s
                          AND u.estado IS TRUE
                          AND r.activo IS TRUE
                    )
                    """,
                (id_usuario,),
            )
            if not cursor.fetchone()[0]:
                raise ValueError("El usuario de la sesión ya no está activo")
            cursor.execute(
                """
                    SELECT EXISTS (
                        SELECT 1 FROM public.cliente
                        WHERE id_cliente = %s AND activo IS TRUE
                    )
                    """,
                (id_cliente,),
            )
            if not cursor.fetchone()[0]:
                raise ValueError("El cliente seleccionado no está activo")
            cursor.execute(
                """
                    INSERT INTO public.venta (
                        id_cliente, id_usuario, fecha_emision, estado_factura,
                        subtotal, iva_tarifa_cero, iva_tarifa_vigente, total
                    )
                    VALUES (%s, %s, %s, 'Emitida', %s, 0, %s, %s)
                    RETURNING id_venta
                    """,
                (
                    id_cliente,
                    id_usuario,
                    fecha_venta,
                    subtotal,
                    iva,
                    total_facturado,
                ),
            )
            id_venta = cursor.fetchone()[0]
            for detalle in sorted(detalles, key=lambda linea: str(linea["codigo"])):
                codigo_producto = str(detalle["codigo"]).upper()
                producto = catalogo_actual.get(codigo_producto)
                if producto is None:
                    raise ValueError(f"No existe el producto {codigo_producto}")
                cursor.execute(
                    """
                        INSERT INTO public.detalle_venta
                            (id_venta, id_producto, cantidad,
                             precio_unitario_venta, subtotal_linea)
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                    (
                        id_venta,
                        producto["id_producto"],
                        detalle["cantidad"],
                        detalle["precio_unitario"],
                        detalle["subtotal"],
                    ),
                )
        return {
            "id_venta": id_venta,
            "fecha": fecha_venta,
            "lista_precios": lista,
            "subtotal": subtotal,
            "iva": iva,
            "total": total_facturado,
            "detalles": deepcopy(detalles),
        }

    def obtener_ventas(self) -> list[dict[str, object]]:
        """Devuelve ventas confirmadas y sus líneas, sin datos personales."""
        if self.settings.mode == "memory":
            return deepcopy(self._ventas)

        connection = self._conexion()
        ventas = []
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id_venta, fecha_emision::date, subtotal, total
                FROM public.venta
                WHERE lower(COALESCE(estado_factura, '')) NOT IN
                    ('anulada', 'anulado', 'cancelada', 'cancelado')
                ORDER BY fecha_emision, id_venta
                """
            )
            cabeceras = cursor.fetchall()
            for id_venta, fecha, subtotal, total_facturado in cabeceras:
                cursor.execute(
                    """
                    SELECT COALESCE(
                               NULLIF(upper(btrim(p.codigo_barra)), ''),
                               'PVIA-' || p.id_producto::text
                           ),
                           d.cantidad, d.precio_unitario_venta, d.subtotal_linea
                    FROM public.detalle_venta AS d
                    JOIN public.producto AS p ON p.id_producto = d.id_producto
                    WHERE d.id_venta = %s
                    ORDER BY d.id_detalle
                    """,
                    (id_venta,),
                )
                detalles = [
                    {
                        "codigo": codigo,
                        "cantidad": cantidad,
                        "precio_unitario": precio,
                        "subtotal": subtotal,
                    }
                    for codigo, cantidad, precio, subtotal in cursor.fetchall()
                ]
                ventas.append({
                    "id_venta": id_venta,
                    "fecha": fecha,
                    "lista_precios": "cliente_final",
                    "total": subtotal,
                    "total_facturado": total_facturado,
                    "detalles": detalles,
                })
        return ventas

    def obtener_movimientos(self) -> list[dict[str, object]]:
        """Devuelve movimientos de inventario registrados en esta instancia."""
        if self.settings.mode == "memory":
            return deepcopy(self._movimientos)

        connection = self._conexion()
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT COALESCE(
                           NULLIF(upper(btrim(p.codigo_barra)), ''),
                           'PVIA-' || p.id_producto::text
                       ),
                       CASE
                           WHEN m.tipo_movimiento ILIKE 'INGRESO%' THEN 'ingreso'
                           WHEN m.tipo_movimiento ILIKE 'SALIDA%' THEN 'salida'
                           ELSE lower(m.tipo_movimiento)
                       END,
                       m.cantidad, m.motivo, m.fecha_movimiento
                FROM public.movimiento_inventario AS m
                JOIN public.producto AS p ON p.id_producto = m.id_producto
                ORDER BY m.id_movimiento
                """
            )
            return [
                {
                    "codigo": codigo,
                    "tipo": tipo,
                    "cantidad": cantidad,
                    "motivo": motivo,
                    "fecha": fecha,
                }
                for codigo, tipo, cantidad, motivo, fecha in cursor.fetchall()
            ]

    def cerrar(self) -> None:
        """Cierra la conexión si el adaptador está conectado a PostgreSQL."""
        if self._connection is not None:
            self._connection.close()
            self._connection = None
