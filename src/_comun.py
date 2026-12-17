"""Validaciones pequeñas compartidas por la lógica de negocio."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from typing import TypeAlias

from src.datos_iniciales import CATEGORIAS_INICIALES, LISTAS_PRECIOS, UNIDADES_MEDIDA

ValorDecimal: TypeAlias = Decimal | int | str
Producto: TypeAlias = Mapping[str, object]
Catalogo: TypeAlias = Mapping[str, Producto]


def a_decimal(valor: ValorDecimal, nombre: str, *, minimo: Decimal | None = None) -> Decimal:
    """Convierte una entrada exacta a Decimal y valida finitud y límite inferior."""
    if isinstance(valor, bool) or not isinstance(valor, (Decimal, int, str)):
        raise ValueError(f"{nombre} debe ser Decimal, entero o texto numérico")
    try:
        resultado = valor if isinstance(valor, Decimal) else Decimal(valor)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{nombre} debe ser un número válido") from exc
    if not resultado.is_finite():
        raise ValueError(f"{nombre} debe ser finito")
    if minimo is not None and resultado < minimo:
        raise ValueError(f"{nombre} no puede ser menor que {minimo}")
    return resultado


def texto_requerido(valor: object, nombre: str) -> str:
    """Exige un texto no vacío y devuelve su versión sin espacios externos."""
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f"{nombre} no puede estar vacío")
    return valor.strip()


def validar_producto_datos(producto: Producto) -> None:
    """Valida la forma mínima y los valores de un producto de catálogo."""
    if not isinstance(producto, Mapping):
        raise ValueError("Cada producto debe ser un mapeo de campos")

    for campo in (
        "codigo",
        "codigo_barras",
        "nombre",
        "seccion_percha",
        "marca",
    ):
        texto_requerido(producto.get(campo), campo)

    categoria = texto_requerido(producto.get("categoria"), "categoria")
    categoria_origen = producto.get("categoria_origen")
    if categoria not in CATEGORIAS_INICIALES and categoria_origen != categoria:
        raise ValueError(f"Categoría no permitida: {categoria}")
    unidad = texto_requerido(producto.get("unidad_medida"), "unidad_medida")
    if unidad not in UNIDADES_MEDIDA:
        raise ValueError(f"Unidad de medida no permitida: {unidad}")

    stock = a_decimal(producto.get("stock"), "stock", minimo=Decimal("0"))
    stock_minimo = a_decimal(producto.get("stock_minimo"), "stock_minimo", minimo=Decimal("0"))
    if stock_minimo < 0:
        raise ValueError("stock_minimo no puede ser negativo")

    sinonimos = producto.get("sinonimos")
    if not isinstance(sinonimos, (tuple, list)):
        raise ValueError("sinonimos debe ser una secuencia")
    for sinonimo in sinonimos:
        texto_requerido(sinonimo, "sinonimo")

    atributos = producto.get("atributos_tecnicos")
    if not isinstance(atributos, Mapping):
        raise ValueError("atributos_tecnicos debe ser un mapeo")
    for nombre, valor in atributos.items():
        texto_requerido(nombre, "nombre de atributo técnico")
        if isinstance(valor, (Decimal, int, str)) and not isinstance(valor, bool):
            if isinstance(valor, str):
                texto_requerido(valor, f"atributo {nombre}")
            else:
                a_decimal(valor, f"atributo {nombre}", minimo=Decimal("0"))
        else:
            raise ValueError(f"Valor técnico inválido para {nombre}")

    precios = producto.get("precios")
    if not isinstance(precios, Mapping) or set(precios) != set(LISTAS_PRECIOS):
        raise ValueError("Cada producto debe definir las tres listas de precios")
    for lista, precio in precios.items():
        a_decimal(precio, f"precio {lista}", minimo=Decimal("0"))

    for campo in ("complementos", "equivalencias"):
        referencias = producto.get(campo)
        if not isinstance(referencias, (tuple, list)):
            raise ValueError(f"{campo} debe ser una secuencia")
        for referencia in referencias:
            texto_requerido(referencia, campo)

    if stock < 0:
        raise ValueError("stock no puede ser negativo")


def validar_catalogo(catalogo: Catalogo) -> None:
    """Valida catálogo no vacío, claves consistentes y referencias existentes."""
    if not isinstance(catalogo, Mapping) or not catalogo:
        raise ValueError("El catálogo no puede estar vacío")
    for codigo, producto in catalogo.items():
        codigo_limpio = texto_requerido(codigo, "código de catálogo")
        validar_producto_datos(producto)
        if codigo_limpio.upper() != str(producto["codigo"]).upper():
            raise ValueError(f"La clave {codigo_limpio} no coincide con el código del producto")
    codigos = {codigo.upper() for codigo in catalogo}
    for producto in catalogo.values():
        for campo in ("complementos", "equivalencias"):
            for referencia in producto[campo]:  # type: ignore[index]
                if str(referencia).upper() not in codigos:
                    raise ValueError(f"Referencia inexistente en {campo}: {referencia}")
