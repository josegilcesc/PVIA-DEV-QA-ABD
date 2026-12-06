"""Sugerencias informativas de productos, complementos y equivalencias técnicas."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal

from src._comun import (
    Catalogo,
    Producto,
    texto_requerido,
    validar_catalogo,
    validar_producto_datos,
)
from src.catalogo import obtener_producto

_ATRIBUTOS_COMPATIBLES = ("potencia_hp", "potencia_w", "tension_v", "corriente_a")


def obtener_complementos(codigo: str, catalogo: Catalogo) -> list[dict[str, object]]:
    """Devuelve complementos declarados que tienen existencias disponibles."""
    producto = obtener_producto(codigo, catalogo)
    resultados = []
    for codigo_complemento in producto["complementos"]:  # type: ignore[union-attr]
        complemento = obtener_producto(str(codigo_complemento), catalogo)
        if Decimal(str(complemento["stock"])) > 0:
            resultados.append(complemento)
    return resultados


def obtener_equivalencias_tecnicas(
    codigo: str,
    catalogo: Catalogo,
) -> list[dict[str, object]]:
    """Devuelve alternativas declaradas con una marca de confirmación requerida."""
    producto = obtener_producto(codigo, catalogo)
    equivalencias = []
    for codigo_equivalente in producto["equivalencias"]:  # type: ignore[union-attr]
        equivalente = obtener_producto(str(codigo_equivalente), catalogo)
        if evaluar_compatibilidad(producto, equivalente):
            equivalente["requiere_confirmacion_vendedor"] = True
            equivalencias.append(equivalente)
    return equivalencias


def evaluar_compatibilidad(producto_base: Producto, equivalente: Producto) -> bool:
    """Compara atributos técnicos críticos sin tomar una decisión de sustitución."""
    validar_producto_datos(producto_base)
    validar_producto_datos(equivalente)
    atributos_base = producto_base.get("atributos_tecnicos")
    atributos_equivalente = equivalente.get("atributos_tecnicos")
    if not isinstance(atributos_base, Mapping) or not isinstance(atributos_equivalente, Mapping):
        raise ValueError("Ambos productos deben incluir atributos técnicos")
    comparables = [
        atributo
        for atributo in _ATRIBUTOS_COMPATIBLES
        if atributo in atributos_base and atributo in atributos_equivalente
    ]
    if not comparables:
        raise ValueError("No hay atributos técnicos comunes para comparar")
    for atributo in comparables:
        if atributos_base[atributo] != atributos_equivalente[atributo]:
            return False
    return True


def generar_recomendaciones(codigo: str, catalogo: Catalogo) -> dict[str, list[dict[str, object]]]:
    """Agrupa complementos y equivalencias como información para el vendedor."""
    texto_requerido(codigo, "codigo")
    validar_catalogo(catalogo)
    return {
        "complementos": obtener_complementos(codigo, catalogo),
        "equivalencias": obtener_equivalencias_tecnicas(codigo, catalogo),
    }


def aplicar_sustitucion_confirmada(
    codigo_original: str,
    codigo_equivalente: str,
    confirmacion_vendedor: bool,
    catalogo: Catalogo,
) -> str:
    """Devuelve el código alternativo solo tras confirmación explícita del vendedor."""
    if not isinstance(confirmacion_vendedor, bool):
        raise ValueError("La confirmación del vendedor debe ser explícita (boolean)")
    original = obtener_producto(codigo_original, catalogo)
    alternativo = obtener_producto(codigo_equivalente, catalogo)
    if str(alternativo["codigo"]).upper() not in {
        str(codigo).upper() for codigo in original["equivalencias"]  # type: ignore[union-attr]
    }:
        raise ValueError("El producto alternativo no está declarado como equivalencia")
    if not evaluar_compatibilidad(original, alternativo):
        raise ValueError("Los productos no son técnicamente compatibles")
    if not confirmacion_vendedor:
        return str(original["codigo"])
    return str(alternativo["codigo"])
