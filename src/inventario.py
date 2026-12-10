"""Cálculos puros de existencias, movimientos y alertas de reposición."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal

from src._comun import (
    Catalogo,
    Producto,
    ValorDecimal,
    a_decimal,
    texto_requerido,
    validar_catalogo,
)


def registrar_ingreso(stock_actual: ValorDecimal, cantidad: ValorDecimal) -> Decimal:
    """Calcula el stock después de un ingreso positivo."""
    stock = a_decimal(stock_actual, "stock_actual", minimo=Decimal("0"))
    ingreso = a_decimal(cantidad, "cantidad", minimo=Decimal("0"))
    if ingreso == 0:
        raise ValueError("La cantidad ingresada debe ser mayor que cero")
    return stock + ingreso


def registrar_salida(stock_actual: ValorDecimal, cantidad: ValorDecimal) -> Decimal:
    """Calcula el stock después de una salida y evita existencias negativas."""
    stock = a_decimal(stock_actual, "stock_actual", minimo=Decimal("0"))
    salida = a_decimal(cantidad, "cantidad", minimo=Decimal("0"))
    if salida == 0:
        raise ValueError("La cantidad de salida debe ser mayor que cero")
    if salida > stock:
        raise ValueError("No hay stock suficiente para registrar la salida")
    return stock - salida


def calcular_stock_proyectado(
    stock_actual: ValorDecimal,
    movimientos: Sequence[Mapping[str, object]],
) -> Decimal:
    """Calcula el saldo final aplicando movimientos Kardex en orden."""
    if not isinstance(movimientos, Sequence) or isinstance(movimientos, (str, bytes)):
        raise ValueError("movimientos debe ser una secuencia")

    stock = a_decimal(stock_actual, "stock_actual", minimo=Decimal("0"))
    for movimiento in movimientos:
        if not isinstance(movimiento, Mapping):
            raise ValueError("Cada movimiento debe ser un mapeo")
        if set(movimiento) != {"tipo", "cantidad"}:
            raise ValueError("Cada movimiento debe incluir solo tipo y cantidad")

        tipo = texto_requerido(movimiento.get("tipo"), "tipo").casefold()
        cantidad = a_decimal(
            movimiento.get("cantidad"), "cantidad", minimo=Decimal("0")
        )
        if cantidad == 0:
            raise ValueError("La cantidad del movimiento debe ser mayor que cero")
        if tipo == "ingreso":
            stock = registrar_ingreso(stock, cantidad)
        elif tipo == "salida":
            stock = registrar_salida(stock, cantidad)
        else:
            raise ValueError("El tipo de movimiento debe ser ingreso o salida")
    return stock


def calcular_stock_critico(stock: ValorDecimal, stock_minimo: ValorDecimal) -> bool:
    """Indica si el stock actual está en o por debajo de su mínimo."""
    actual = a_decimal(stock, "stock", minimo=Decimal("0"))
    minimo = a_decimal(stock_minimo, "stock_minimo", minimo=Decimal("0"))
    return actual <= minimo


def generar_alertas_stock(catalogo: Catalogo) -> list[dict[str, Decimal | str]]:
    """Lista productos con stock crítico y cantidades exactas para el reporte."""
    validar_catalogo(catalogo)
    alertas = []
    for producto in catalogo.values():
        stock = a_decimal(producto["stock"], "stock", minimo=Decimal("0"))  # type: ignore[arg-type]
        minimo = a_decimal(
            producto["stock_minimo"], "stock_minimo", minimo=Decimal("0")
        )  # type: ignore[arg-type]
        if calcular_stock_critico(stock, minimo):
            alertas.append({
                "codigo": str(producto["codigo"]),
                "stock": stock,
                "stock_minimo": minimo,
            })
    return sorted(alertas, key=lambda alerta: str(alerta["codigo"]))


def proponer_pedido_reposicion(
    producto: Producto,
    cantidad: ValorDecimal,
    plazo_horas: int = 24,
) -> dict[str, Decimal | int | str]:
    """Crea una propuesta informativa de pedido, sin alterar stock ni confirmar compra."""
    texto_requerido(producto.get("codigo"), "codigo")
    stock = a_decimal(producto.get("stock"), "stock", minimo=Decimal("0"))  # type: ignore[arg-type]
    minimo = a_decimal(
        producto.get("stock_minimo"), "stock_minimo", minimo=Decimal("0")
    )  # type: ignore[arg-type]
    unidades = a_decimal(cantidad, "cantidad", minimo=Decimal("0"))
    if unidades == 0:
        raise ValueError("La cantidad del pedido debe ser mayor que cero")
    if isinstance(plazo_horas, bool) or not isinstance(plazo_horas, int):
        raise ValueError("plazo_horas debe ser un entero")
    if not 24 <= plazo_horas <= 48:
        raise ValueError("El plazo debe estar entre 24 y 48 horas")
    if not calcular_stock_critico(stock, minimo):
        raise ValueError("Solo se propone reposición cuando el stock es crítico")
    return {
        "codigo": str(producto["codigo"]),
        "cantidad": unidades,
        "plazo_horas": plazo_horas,
        "estado": "pendiente_de_confirmacion",
    }
