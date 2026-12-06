"""Cálculos puros para proformas, importes de venta y rotación mensual."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from src._comun import Catalogo, ValorDecimal, a_decimal, texto_requerido, validar_catalogo
from src.catalogo import obtener_precio_producto, obtener_producto
from src.datos_iniciales import LISTAS_PRECIOS

_CENTAVO = Decimal("0.01")


def calcular_subtotal_linea(precio_unitario: ValorDecimal, cantidad: ValorDecimal) -> Decimal:
    """Calcula el subtotal monetario redondeado a centavos."""
    precio = a_decimal(precio_unitario, "precio_unitario", minimo=Decimal("0"))
    unidades = a_decimal(cantidad, "cantidad", minimo=Decimal("0"))
    if unidades == 0:
        raise ValueError("La cantidad debe ser mayor que cero")
    return (precio * unidades).quantize(_CENTAVO, rounding=ROUND_HALF_UP)


def crear_detalle_venta(
    codigo: str,
    cantidad: ValorDecimal,
    lista_precios: str,
    catalogo: Catalogo,
) -> dict[str, Decimal | str]:
    """Crea una línea de venta con precio de catálogo y stock disponible."""
    producto = obtener_producto(codigo, catalogo)
    unidades = a_decimal(cantidad, "cantidad", minimo=Decimal("0"))
    if unidades == 0:
        raise ValueError("La cantidad debe ser mayor que cero")
    stock = a_decimal(producto["stock"], "stock", minimo=Decimal("0"))  # type: ignore[arg-type]
    if unidades > stock:
        raise ValueError(f"Stock insuficiente para {codigo}")
    precio = obtener_precio_producto(codigo, lista_precios, catalogo)
    return {
        "codigo": str(producto["codigo"]),
        "cantidad": unidades,
        "precio_unitario": precio,
        "subtotal": calcular_subtotal_linea(precio, unidades),
    }


def calcular_total_venta(detalles: Sequence[Mapping[str, object]]) -> Decimal:
    """Suma líneas de venta no vacías y devuelve un total exacto a centavos."""
    if not isinstance(detalles, Sequence) or isinstance(detalles, (str, bytes)) or not detalles:
        raise ValueError("La venta debe incluir al menos un detalle")
    total = Decimal("0")
    for detalle in detalles:
        if not isinstance(detalle, Mapping):
            raise ValueError("Cada detalle debe ser un mapeo")
        subtotal = a_decimal(detalle.get("subtotal"), "subtotal", minimo=Decimal("0"))  # type: ignore[arg-type]
        total += subtotal
    return total.quantize(_CENTAVO, rounding=ROUND_HALF_UP)


def crear_proforma(
    lineas: Sequence[Mapping[str, object]],
    lista_precios: str,
    catalogo: Catalogo,
) -> dict[str, object]:
    """Calcula una proforma sin persistirla ni descontar stock."""
    lista = texto_requerido(lista_precios, "lista_precios").casefold()
    if lista not in LISTAS_PRECIOS:
        raise ValueError(f"Lista de precios no permitida: {lista}")
    if not isinstance(lineas, Sequence) or isinstance(lineas, (str, bytes)) or not lineas:
        raise ValueError("La proforma debe incluir al menos una línea")
    validar_catalogo(catalogo)

    cantidades_por_codigo: dict[str, Decimal] = defaultdict(Decimal)
    detalles: list[dict[str, Decimal | str]] = []
    for linea in lineas:
        if not isinstance(linea, Mapping):
            raise ValueError("Cada línea de proforma debe ser un mapeo")
        codigo = texto_requerido(linea.get("codigo"), "codigo")
        cantidad = a_decimal(linea.get("cantidad"), "cantidad", minimo=Decimal("0"))  # type: ignore[arg-type]
        detalle = crear_detalle_venta(codigo, cantidad, lista, catalogo)
        codigo_limpio = str(detalle["codigo"])
        cantidades_por_codigo[codigo_limpio] += cantidad
        detalles.append(detalle)

    for codigo, cantidad_total in cantidades_por_codigo.items():
        stock = a_decimal(catalogo[codigo]["stock"], "stock", minimo=Decimal("0"))
        if cantidad_total > stock:
            raise ValueError(f"Stock insuficiente para la cantidad total de {codigo}")

    return {
        "lista_precios": lista,
        "detalles": detalles,
        "total": calcular_total_venta(detalles),
        "estado": "proforma",
    }


def generar_reporte_ventas_rotacion_mensual(
    ventas: Sequence[Mapping[str, object]],
    stock_promedio_por_codigo: Mapping[str, ValorDecimal],
    anio: int,
    mes: int,
) -> dict[str, object]:
    """Resume ingresos, unidades vendidas y rotación (unidades/stock promedio)."""
    if isinstance(anio, bool) or not isinstance(anio, int) or anio < 1:
        raise ValueError("anio debe ser un entero positivo")
    if isinstance(mes, bool) or not isinstance(mes, int) or not 1 <= mes <= 12:
        raise ValueError("mes debe estar entre 1 y 12")
    if not isinstance(ventas, Sequence) or isinstance(ventas, (str, bytes)):
        raise ValueError("ventas debe ser una secuencia")
    if not isinstance(stock_promedio_por_codigo, Mapping):
        raise ValueError("stock_promedio_por_codigo debe ser un mapeo")

    ventas_total = Decimal("0")
    unidades_por_codigo: dict[str, Decimal] = defaultdict(Decimal)
    ingresos_por_codigo: dict[str, Decimal] = defaultdict(Decimal)
    for venta in ventas:
        if not isinstance(venta, Mapping):
            raise ValueError("Cada venta debe ser un mapeo")
        fecha_venta = venta.get("fecha")
        if not isinstance(fecha_venta, date):
            raise ValueError("Cada venta debe tener una fecha válida")
        if fecha_venta.year != anio or fecha_venta.month != mes:
            continue
        detalles = venta.get("detalles")
        if not isinstance(detalles, Sequence) or isinstance(detalles, (str, bytes)) or not detalles:
            raise ValueError("Cada venta del período debe incluir detalles")
        ingreso_venta = Decimal("0")
        for detalle in detalles:
            if not isinstance(detalle, Mapping):
                raise ValueError("Cada detalle debe ser un mapeo")
            codigo = texto_requerido(detalle.get("codigo"), "codigo")
            cantidad = a_decimal(
                detalle.get("cantidad"), "cantidad", minimo=Decimal("0")
            )  # type: ignore[arg-type]
            if cantidad == 0:
                raise ValueError("La cantidad vendida debe ser mayor que cero")
            precio = a_decimal(
                detalle.get("precio_unitario"),
                "precio_unitario",
                minimo=Decimal("0"),
            )  # type: ignore[arg-type]
            subtotal = a_decimal(
                detalle.get("subtotal"), "subtotal", minimo=Decimal("0")
            )  # type: ignore[arg-type]
            if subtotal != calcular_subtotal_linea(precio, cantidad):
                raise ValueError("El subtotal no coincide con precio y cantidad")
            unidades_por_codigo[codigo] += cantidad
            ingresos_por_codigo[codigo] += subtotal
            ingreso_venta += subtotal
        total_venta = a_decimal(venta.get("total"), "total", minimo=Decimal("0"))  # type: ignore[arg-type]
        if total_venta != ingreso_venta:
            raise ValueError("El total de la venta no coincide con sus detalles")
        ventas_total += ingreso_venta

    productos = []
    for codigo in sorted(unidades_por_codigo):
        if codigo not in stock_promedio_por_codigo:
            raise ValueError(f"Falta stock promedio para {codigo}")
        stock_promedio = a_decimal(
            stock_promedio_por_codigo[codigo],
            f"stock_promedio {codigo}",
            minimo=Decimal("0"),
        )
        if stock_promedio == 0:
            raise ValueError(f"El stock promedio de {codigo} debe ser mayor que cero")
        productos.append({
            "codigo": codigo,
            "unidades_vendidas": unidades_por_codigo[codigo],
            "ingresos": ingresos_por_codigo[codigo].quantize(_CENTAVO),
            "rotacion": (unidades_por_codigo[codigo] / stock_promedio).quantize(
                Decimal("0.0001"), rounding=ROUND_HALF_UP
            ),
        })

    return {
        "anio": anio,
        "mes": mes,
        "cantidad_ventas": sum(
            1
            for venta in ventas
            if isinstance(venta.get("fecha"), date)
            and venta["fecha"].year == anio  # type: ignore[union-attr]
            and venta["fecha"].month == mes  # type: ignore[union-attr]
        ),
        "ingresos_totales": ventas_total.quantize(_CENTAVO, rounding=ROUND_HALF_UP),
        "productos": productos,
    }
