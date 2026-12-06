"""Funciones puras para validación, búsqueda y consulta del catálogo PVIA."""

from __future__ import annotations

import unicodedata
from collections.abc import Mapping
from copy import deepcopy
from decimal import Decimal

from src._comun import Catalogo, Producto, texto_requerido, validar_catalogo, validar_producto_datos
from src.datos_iniciales import CATEGORIAS_INICIALES, LISTAS_PRECIOS


def _normalizar(texto: str) -> str:
    """Normaliza mayúsculas y acentos para comparar términos locales."""
    normalizado = unicodedata.normalize("NFKD", texto.casefold())
    return "".join(caracter for caracter in normalizado if not unicodedata.combining(caracter))


def buscar_productos(termino: str, catalogo: Catalogo) -> list[dict[str, object]]:
    """Busca por código, nombre técnico o sinónimo y conserva las coincidencias ambiguas."""
    consulta = _normalizar(texto_requerido(termino, "termino"))
    validar_catalogo(catalogo)
    encontrados = []
    for producto in catalogo.values():
        textos = [
            str(producto["codigo"]),
            str(producto["codigo_barras"]),
            str(producto["nombre"]),
        ]
        textos.extend(str(sinonimo) for sinonimo in producto["sinonimos"])  # type: ignore[index]
        if any(consulta in _normalizar(texto) for texto in textos):
            encontrados.append(deepcopy(dict(producto)))
    return sorted(encontrados, key=lambda producto: str(producto["codigo"]))


def obtener_producto(codigo: str, catalogo: Catalogo) -> dict[str, object]:
    """Devuelve una copia de un producto identificado por su código."""
    codigo_limpio = texto_requerido(codigo, "codigo").upper()
    validar_catalogo(catalogo)
    producto = catalogo.get(codigo_limpio)
    if producto is None:
        raise ValueError(f"No existe el producto {codigo_limpio}")
    return deepcopy(dict(producto))


def validar_producto(producto: Producto) -> None:
    """Valida los campos, listas de precios, unidad, stock y atributos técnicos."""
    validar_producto_datos(producto)


def filtrar_por_categoria(categoria: str, catalogo: Catalogo) -> list[dict[str, object]]:
    """Devuelve copias de los productos de una categoría conocida."""
    categoria_limpia = texto_requerido(categoria, "categoria").casefold()
    if categoria_limpia not in CATEGORIAS_INICIALES:
        raise ValueError(f"Categoría no permitida: {categoria_limpia}")
    validar_catalogo(catalogo)
    resultados = [
        deepcopy(dict(producto))
        for producto in catalogo.values()
        if str(producto["categoria"]).casefold() == categoria_limpia
    ]
    return sorted(resultados, key=lambda producto: str(producto["codigo"]))


def obtener_precio_producto(
    codigo: str,
    lista_precios: str,
    catalogo: Catalogo,
) -> Decimal:
    """Obtiene el precio exacto del producto en una de las tres listas permitidas."""
    lista = texto_requerido(lista_precios, "lista_precios").casefold()
    if lista not in LISTAS_PRECIOS:
        raise ValueError(f"Lista de precios no permitida: {lista}")
    producto = obtener_producto(codigo, catalogo)
    precios = producto["precios"]
    if not isinstance(precios, Mapping):
        raise ValueError("La lista de precios del producto no es válida")
    precio = precios[lista]
    return precio if isinstance(precio, Decimal) else Decimal(str(precio))
