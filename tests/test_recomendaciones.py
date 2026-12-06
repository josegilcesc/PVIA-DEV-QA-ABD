"""Pruebas unitarias trazables para PU-11 a PU-15 de recomendaciones."""

from copy import deepcopy

import pytest

from src.recomendaciones import (
    aplicar_sustitucion_confirmada,
    evaluar_compatibilidad,
    generar_recomendaciones,
    obtener_complementos,
    obtener_equivalencias_tecnicas,
)


def test_pu11_cp01_obtener_complementos_con_stock(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-11-CP-01: recomienda solo complementos declarados con existencias."""
    catalogo_prueba["PRO-101"]["complementos"] = ("CON-201", "REL-401")

    complementos = obtener_complementos("PRO-101", catalogo_prueba)

    assert [producto["codigo"] for producto in complementos] == ["CON-201"]


def test_pu11_cp02_sin_complementos_disponibles_devuelve_lista_vacia(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-11-CP-02: devuelve una lista vacía si los complementos están agotados."""
    catalogo_prueba["PRO-101"]["complementos"] = ("REL-401",)

    assert obtener_complementos("PRO-101", catalogo_prueba) == []


def test_pu11_cp03_producto_sin_relaciones_devuelve_lista_vacia(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-11-CP-03: acepta productos sin complementos configurados."""
    assert obtener_complementos("PRO-101", catalogo_prueba) == []


def test_pu11_cp04_rechazar_codigo_inexistente(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-11-CP-04: rechaza la consulta de complementos para código desconocido."""
    with pytest.raises(ValueError):
        obtener_complementos("NO-999", catalogo_prueba)


def test_pu12_cp01_obtener_equivalencia_compatible_y_marcar_confirmacion(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-12-CP-01: etiqueta la equivalencia técnica como pendiente de confirmación."""
    equivalencias = obtener_equivalencias_tecnicas("BOM-501", catalogo_prueba)

    assert [producto["codigo"] for producto in equivalencias] == ["BOM-502"]
    assert equivalencias[0]["requiere_confirmacion_vendedor"] is True


def test_pu12_cp02_omitir_equivalencia_incompatible(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-12-CP-02: no sugiere una equivalencia con tensión diferente."""
    catalogo_prueba["BOM-502"]["atributos_tecnicos"] = {
        "potencia_hp": 1,
        "tension_v": 220,
    }

    assert obtener_equivalencias_tecnicas("BOM-501", catalogo_prueba) == []


def test_pu12_cp03_producto_sin_equivalencias_devuelve_lista_vacia(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-12-CP-03: no inventa equivalencias para productos sin relaciones."""
    assert obtener_equivalencias_tecnicas("PRO-101", catalogo_prueba) == []


def test_pu12_cp04_rechazar_referencia_a_equivalencia_inexistente(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-12-CP-04: rechaza relaciones de equivalencia que no existen."""
    catalogo_prueba["BOM-501"]["equivalencias"] = ("NO-999",)

    with pytest.raises(ValueError):
        obtener_equivalencias_tecnicas("BOM-501", catalogo_prueba)


def test_pu13_cp01_productos_con_atributos_criticos_iguales_son_compatibles(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-13-CP-01: reconoce compatibilidad cuando coinciden potencia y tensión."""
    assert evaluar_compatibilidad(
        catalogo_prueba["BOM-501"], catalogo_prueba["BOM-502"]
    ) is True


def test_pu13_cp02_tension_diferente_no_es_compatible(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-13-CP-02: detecta diferencias en atributos técnicos comparables."""
    equivalente = deepcopy(catalogo_prueba["BOM-502"])
    equivalente["atributos_tecnicos"] = {"potencia_hp": 1, "tension_v": 220}

    assert evaluar_compatibilidad(catalogo_prueba["BOM-501"], equivalente) is False


def test_pu13_cp03_sin_atributos_comunes_lanza_value_error(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-13-CP-03: requiere al menos un atributo técnico comparable."""
    equivalente = deepcopy(catalogo_prueba["BOM-502"])
    equivalente["atributos_tecnicos"] = {"material": "metal"}

    with pytest.raises(ValueError):
        evaluar_compatibilidad(catalogo_prueba["BOM-501"], equivalente)


def test_pu13_cp04_atributos_tecnicos_invalidos_lanzan_value_error(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-13-CP-04: valida los datos de ambos productos antes de compararlos."""
    producto = deepcopy(catalogo_prueba["BOM-501"])
    producto["stock"] = -1

    with pytest.raises(ValueError):
        evaluar_compatibilidad(producto, catalogo_prueba["BOM-502"])


def test_pu14_cp01_agrupar_complementos_y_equivalencias(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-14-CP-01: incluye las sugerencias informativas configuradas."""
    catalogo_prueba["BOM-501"]["complementos"] = ("CON-201", "REL-401")

    recomendaciones = generar_recomendaciones("BOM-501", catalogo_prueba)

    assert [item["codigo"] for item in recomendaciones["complementos"]] == ["CON-201"]
    assert [item["codigo"] for item in recomendaciones["equivalencias"]] == ["BOM-502"]


def test_pu14_cp02_producto_sin_complementos_retorna_lista_vacia(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-14-CP-02: representa sin sugerencias como dos listas vacías."""
    recomendaciones = generar_recomendaciones("PRO-101", catalogo_prueba)

    assert recomendaciones == {"complementos": [], "equivalencias": []}


def test_pu14_cp03_codigo_desconocido_lanza_value_error(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-14-CP-03: rechaza recomendaciones para productos inexistentes."""
    with pytest.raises(ValueError):
        generar_recomendaciones("NO-999", catalogo_prueba)


def test_pu14_cp04_codigo_vacio_lanza_value_error(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-14-CP-04: rechaza códigos vacíos o formados por espacios."""
    with pytest.raises(ValueError):
        generar_recomendaciones("  ", catalogo_prueba)


def test_pu15_cp01_no_sustituir_sin_confirmacion_re02(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-15-CP-01: conserva el producto original si el vendedor no confirma (RE-02)."""
    original_antes = deepcopy(catalogo_prueba["BOM-501"])

    resultado = aplicar_sustitucion_confirmada(
        "BOM-501", "BOM-502", False, catalogo_prueba
    )

    assert resultado == "BOM-501"
    assert catalogo_prueba["BOM-501"] == original_antes


def test_pu15_cp02_sustituir_tras_confirmacion_explicita(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-15-CP-02: aplica la equivalencia compatible tras confirmación explícita."""
    resultado = aplicar_sustitucion_confirmada(
        "BOM-501", "BOM-502", True, catalogo_prueba
    )

    assert resultado == "BOM-502"


def test_pu15_cp03_rechazar_equivalencia_no_declarada(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-15-CP-03: impide sustituir por un producto no declarado como equivalente."""
    with pytest.raises(ValueError):
        aplicar_sustitucion_confirmada(
            "PRO-101", "BOM-502", True, catalogo_prueba
        )


def test_pu15_cp04_rechazar_confirmacion_ambigua_o_incompatibilidad(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-15-CP-04: exige confirmación booleana y equivalencia técnicamente válida."""
    with pytest.raises(ValueError):
        aplicar_sustitucion_confirmada(
            "BOM-501", "BOM-502", "sí", catalogo_prueba  # type: ignore[arg-type]
        )

    catalogo_prueba["BOM-502"]["atributos_tecnicos"] = {
        "potencia_hp": 1,
        "tension_v": 220,
    }
    with pytest.raises(ValueError):
        aplicar_sustitucion_confirmada(
            "BOM-501", "BOM-502", True, catalogo_prueba
        )
