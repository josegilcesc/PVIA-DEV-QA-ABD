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
                SELECT p.codigo, p.codigo_barras, p.nombre, c.nombre, p.seccion_percha,
                       p.marca, u.nombre, p.atributos_tecnicos, p.stock, p.stock_minimo
                FROM producto AS p
                JOIN categoria AS c ON c.id_categoria = p.id_categoria
                JOIN unidad_medida AS u ON u.id_unidad = p.id_unidad
                WHERE p.activo
                ORDER BY p.codigo
                """
            )
            for row in cursor.fetchall():
                codigo = row[0]
                catalogo[codigo] = {
                    "codigo": codigo,
                    "codigo_barras": row[1],
                    "nombre": row[2],
                    "categoria": row[3],
                    "seccion_percha": row[4],
                    "marca": row[5],
                    "unidad_medida": row[6],
                    "atributos_tecnicos": row[7],
                    "stock": row[8],
                    "stock_minimo": row[9],
                    "sinonimos": [],
                    "precios": {},
                    "complementos": [],
                    "equivalencias": [],
                }

            if not catalogo:
                raise ValueError("El catálogo PostgreSQL está vacío; inicializa el catálogo.")

            cursor.execute("SELECT codigo_producto, termino FROM sinonimo_local")
            for codigo, termino in cursor.fetchall():
                catalogo[codigo]["sinonimos"].append(termino)  # type: ignore[union-attr]

            cursor.execute("SELECT codigo_producto, lista, precio FROM precio_producto")
            for codigo, lista, precio in cursor.fetchall():
                catalogo[codigo]["precios"][lista] = precio  # type: ignore[index]

            cursor.execute(
                "SELECT codigo_producto, codigo_complemento FROM complemento_producto"
            )
            for codigo, complemento in cursor.fetchall():
                catalogo[codigo]["complementos"].append(complemento)  # type: ignore[union-attr]

            cursor.execute(
                "SELECT codigo_producto, codigo_equivalente FROM equivalencia_producto"
            )
            for codigo, equivalente in cursor.fetchall():
                catalogo[codigo]["equivalencias"].append(equivalente)  # type: ignore[union-attr]
        return catalogo

    def registrar_movimiento(
        self,
        codigo: str,
        tipo: str,
        cantidad: Decimal | int | str,
        motivo: str,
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

        connection = self._conexion()
        with connection.transaction(), connection.cursor() as cursor:
            cursor.execute(
                """
                    INSERT INTO movimiento_inventario
                        (codigo_producto, tipo, cantidad, motivo)
                    VALUES (%s, %s, %s, %s)
                    """,
                (codigo_limpio, movimiento, unidades, detalle),
            )
            cursor.execute("SELECT stock FROM producto WHERE codigo = %s", (codigo_limpio,))
            row = cursor.fetchone()
            if row is None:
                raise ValueError(f"No existe el producto {codigo_limpio}")
            return row[0]

    def guardar_venta(
        self,
        proforma: dict[str, object],
        fecha: date | None = None,
    ) -> dict[str, object]:
        """Confirma y persiste una proforma; el trigger PostgreSQL protege el stock."""
        lista = texto_requerido(proforma.get("lista_precios"), "lista_precios").casefold()
        if lista not in LISTAS_PRECIOS:
            raise ValueError(f"Lista de precios no permitida: {lista}")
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
        proforma_validada = crear_proforma(lineas, lista, self.obtener_catalogo())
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

        connection = self._conexion()
        with connection.transaction(), connection.cursor() as cursor:
            cursor.execute(
                """
                    INSERT INTO venta (fecha, lista_precios, total, estado)
                    VALUES (%s, %s, %s, 'confirmada')
                    RETURNING id_venta
                    """,
                (fecha_venta, lista, total),
            )
            id_venta = cursor.fetchone()[0]
            for detalle in sorted(detalles, key=lambda linea: str(linea["codigo"])):
                cursor.execute(
                    """
                        INSERT INTO detalle_venta
                            (id_venta, codigo_producto, cantidad, precio_unitario, subtotal)
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                    (
                        id_venta,
                        detalle["codigo"],
                        detalle["cantidad"],
                        detalle["precio_unitario"],
                        detalle["subtotal"],
                    ),
                )
        return {
            "id_venta": id_venta,
            "fecha": fecha_venta,
            "lista_precios": lista,
            "total": total,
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
                SELECT id_venta, fecha, lista_precios, total
                FROM venta
                WHERE estado = 'confirmada'
                ORDER BY fecha, id_venta
                """
            )
            cabeceras = cursor.fetchall()
            for id_venta, fecha, lista, total in cabeceras:
                cursor.execute(
                    """
                    SELECT codigo_producto, cantidad, precio_unitario, subtotal
                    FROM detalle_venta
                    WHERE id_venta = %s
                    ORDER BY id_detalle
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
                    "lista_precios": lista,
                    "total": total,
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
                SELECT codigo_producto, tipo, cantidad, motivo, fecha
                FROM movimiento_inventario
                ORDER BY id_movimiento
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
