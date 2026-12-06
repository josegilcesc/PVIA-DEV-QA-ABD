"""Pruebas unitarias trazables para PU-01 a PU-05 del catálogo."""

from copy import deepcopy
from decimal import Decimal

import pytest

from src.catalogo import (
    buscar_productos,
    filtrar_por_categoria,
    obtener_precio_producto,
    obtener_producto,
    validar_producto,
)


def test_pu01_cp01_buscar_por_codigo_valido(catalogo_prueba: dict[str, dict[str, object]]) -> None:
    """PU-01-CP-01: encuentra un producto por su código exacto."""
    resultados = buscar_productos("PRO-101", catalogo_prueba)

    assert [producto["codigo"] for producto in resultados] == ["PRO-101"]


def test_pu01_cp02_busqueda_ambigua_por_sinonimo(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-01-CP-02: devuelve todas las coincidencias del sinónimo automático."""
    resultados = buscar_productos("automático", catalogo_prueba)

    assert [producto["codigo"] for producto in resultados] == [
        "CON-201",
        "PRO-101",
        "REL-401",
    ]


def test_pu01_cp03_buscar_por_codigo_de_barras(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-01-CP-03: encuentra un producto usando su código de barras."""
    resultados = buscar_productos("9000000000501", catalogo_prueba)

    assert [producto["codigo"] for producto in resultados] == ["BOM-501"]


def test_pu01_cp04_buscar_por_sinonimo_vela(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-01-CP-04: encuentra luminarias usando el sinónimo local vela."""
    resultados = buscar_productos("vela", catalogo_prueba)

    assert [producto["codigo"] for producto in resultados] == ["LUM-601"]


def test_pu01_cp05_termino_vacio_lanza_value_error(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-01-CP-05: rechaza un término vacío o formado por espacios."""
    with pytest.raises(ValueError):
        buscar_productos("   ", catalogo_prueba)


def test_pu02_cp01_obtener_producto_valido_es_una_copia(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-02-CP-01: devuelve el producto sin compartir datos mutables."""
    producto = obtener_producto("PRO-101", catalogo_prueba)
    producto["stock"] = Decimal("0")

    assert catalogo_prueba["PRO-101"]["stock"] == Decimal("4")


def test_pu02_cp02_codigo_se_acepta_sin_distinguir_mayusculas(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-02-CP-02: normaliza mayúsculas y minúsculas del código."""
    producto = obtener_producto("con-201", catalogo_prueba)

    assert producto["codigo"] == "CON-201"


def test_pu02_cp03_codigo_inexistente_lanza_value_error(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-02-CP-03: rechaza un código que no pertenece al catálogo."""
    with pytest.raises(ValueError):
        obtener_producto("NO-999", catalogo_prueba)


def test_pu02_cp04_codigo_vacio_lanza_value_error(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-02-CP-04: rechaza un código vacío."""
    with pytest.raises(ValueError):
        obtener_producto("", catalogo_prueba)


def test_pu03_cp01_validar_producto_con_stock_cero(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-03-CP-01: acepta un producto agotado con datos válidos."""
    validar_producto(catalogo_prueba["REL-401"])


def test_pu03_cp02_stock_negativo_lanza_value_error(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-03-CP-02: rechaza un producto con existencias negativas."""
    producto = deepcopy(catalogo_prueba["PRO-101"])
    producto["stock"] = Decimal("-0.01")

    with pytest.raises(ValueError):
        validar_producto(producto)


def test_pu03_cp03_lista_de_precios_incompleta_lanza_value_error(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-03-CP-03: exige las tres listas de precios del dominio."""
    producto = deepcopy(catalogo_prueba["PRO-101"])
    precios = producto["precios"]
    assert isinstance(precios, dict)
    del precios["especial"]

    with pytest.raises(ValueError):
        validar_producto(producto)


def test_pu03_cp04_unidad_no_permitida_lanza_value_error(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-03-CP-04: rechaza una unidad de medida fuera del catálogo permitido."""
    producto = deepcopy(catalogo_prueba["PRO-101"])
    producto["unidad_medida"] = "litro"

    with pytest.raises(ValueError):
        validar_producto(producto)


def test_pu04_cp01_filtrar_categoria_con_resultados(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-04-CP-01: devuelve los productos de la categoría solicitada."""
    resultados = filtrar_por_categoria("automatizacion", catalogo_prueba)

    assert [producto["codigo"] for producto in resultados] == [
        "CON-201",
        "PRO-101",
        "REL-401",
    ]


def test_pu04_cp02_categoria_valida_sin_productos_devuelve_lista_vacia(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-04-CP-02: devuelve una lista vacía para una categoría válida sin artículos."""
    assert filtrar_por_categoria("conductores", catalogo_prueba) == []


def test_pu04_cp03_categoria_desconocida_lanza_value_error(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-04-CP-03: rechaza una categoría que no está permitida."""
    with pytest.raises(ValueError):
        filtrar_por_categoria("herramientas", catalogo_prueba)


def test_pu04_cp04_categoria_vacia_lanza_value_error(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-04-CP-04: rechaza una categoría vacía."""
    with pytest.raises(ValueError):
        filtrar_por_categoria(" ", catalogo_prueba)


def test_pu05_cp01_precio_cliente_final_es_decimal(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-05-CP-01: devuelve el precio cliente_final como Decimal exacto."""
    precio = obtener_precio_producto("PRO-101", "cliente_final", catalogo_prueba)

    assert precio == Decimal("18.50")
    assert isinstance(precio, Decimal)


def test_pu05_cp02_precio_integrador(catalogo_prueba: dict[str, dict[str, object]]) -> None:
    """PU-05-CP-02: obtiene el precio correspondiente a integrador."""
    assert obtener_precio_producto("PRO-101", "integrador", catalogo_prueba) == Decimal(
        "17.50"
    )


def test_pu05_cp03_precio_especial(catalogo_prueba: dict[str, dict[str, object]]) -> None:
    """PU-05-CP-03: obtiene el precio correspondiente a especial."""
    assert obtener_precio_producto("PRO-101", "especial", catalogo_prueba) == Decimal(
        "16.75"
    )


def test_pu05_cp04_lista_desconocida_lanza_value_error(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-05-CP-04: rechaza una lista de precios no registrada."""
    with pytest.raises(ValueError):
        obtener_precio_producto("PRO-101", "mayorista", catalogo_prueba)


def test_pu05_cp05_producto_inexistente_lanza_value_error(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-05-CP-05: rechaza la consulta de precio para un código inexistente."""
    with pytest.raises(ValueError):
        obtener_precio_producto("NO-999", "cliente_final", catalogo_prueba)


def test_pu05_cp06_precio_negativo_lanza_value_error(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-05-CP-06: rechaza un catálogo que contiene un precio negativo."""
    catalogo = deepcopy(catalogo_prueba)
    precios = catalogo["PRO-101"]["precios"]
    assert isinstance(precios, dict)
    precios["integrador"] = Decimal("-0.01")

    with pytest.raises(ValueError):
        obtener_precio_producto("PRO-101", "cliente_final", catalogo)
