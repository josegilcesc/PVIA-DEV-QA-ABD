"""Pruebas unitarias trazables para PU-06 a PU-10 del inventario."""

from copy import deepcopy
from decimal import Decimal

import pytest

from src.inventario import (
    calcular_stock_critico,
    calcular_stock_proyectado,
    generar_alertas_stock,
    proponer_pedido_reposicion,
    registrar_ingreso,
    registrar_salida,
)


def test_pu21_cp01_proyectar_movimientos_combinados() -> None:
    """PU-21-CP-01: aplica ingresos y salidas en el orden recibido."""
    movimientos = [
        {"tipo": "ingreso", "cantidad": Decimal("1.5")},
        {"tipo": "salida", "cantidad": Decimal("0.25")},
        {"tipo": "ingreso", "cantidad": Decimal("0.05")},
    ]

    assert calcular_stock_proyectado(Decimal("2"), movimientos) == Decimal("3.30")


def test_pu21_cp02_conservar_cantidades_fraccionadas() -> None:
    """PU-21-CP-02: conserva la precisión decimal al proyectar cantidades fraccionadas."""
    movimientos = [
        {"tipo": "ingreso", "cantidad": Decimal("0.01")},
        {"tipo": "salida", "cantidad": Decimal("0.005")},
    ]

    assert calcular_stock_proyectado(Decimal("0.015"), movimientos) == Decimal("0.020")


def test_pu21_cp03_lista_vacia_conserva_stock_inicial() -> None:
    """PU-21-CP-03: devuelve el stock inicial si no hay movimientos."""
    assert calcular_stock_proyectado(Decimal("2.50"), []) == Decimal("2.50")


def test_pu21_cp04_rechazar_movimientos_invalidos() -> None:
    """PU-21-CP-04: rechaza tipo, cantidad y estructura de movimiento inválidos."""
    with pytest.raises(ValueError):
        calcular_stock_proyectado(
            Decimal("1"), [{"tipo": "ajuste", "cantidad": Decimal("1")}]
        )
    with pytest.raises(ValueError):
        calcular_stock_proyectado(
            Decimal("1"), [{"tipo": "ingreso", "cantidad": Decimal("0")}]
        )
    with pytest.raises(ValueError):
        calcular_stock_proyectado(Decimal("1"), [{"tipo": "salida"}])
    with pytest.raises(ValueError):
        calcular_stock_proyectado(
            Decimal("1"),
            [{"tipo": "ingreso", "cantidad": 1, "fecha": "hoy"}],
        )


def test_pu21_cp05_rechazar_salida_superior_al_stock_proyectado() -> None:
    """PU-21-CP-05: rechaza una salida que haría negativo el saldo acumulado."""
    movimientos = [
        {"tipo": "ingreso", "cantidad": Decimal("0.5")},
        {"tipo": "salida", "cantidad": Decimal("1.51")},
    ]

    with pytest.raises(ValueError):
        calcular_stock_proyectado(Decimal("1"), movimientos)


def test_pu21_cp06_rechazar_stock_inicial_o_secuencia_invalidos() -> None:
    """PU-21-CP-06: exige stock inicial no negativo y una secuencia de movimientos."""
    with pytest.raises(ValueError):
        calcular_stock_proyectado(Decimal("-0.01"), [])
    with pytest.raises(ValueError):
        calcular_stock_proyectado(Decimal("1"), "ingreso")


def test_pu06_cp01_registrar_ingreso_entero() -> None:
    """PU-06-CP-01: suma un ingreso entero al stock existente."""
    assert registrar_ingreso(Decimal("2"), Decimal("3")) == Decimal("5")


def test_pu06_cp02_registrar_ingreso_fraccionado() -> None:
    """PU-06-CP-02: conserva la precisión decimal de un ingreso fraccionado."""
    assert registrar_ingreso(Decimal("1.25"), Decimal("0.05")) == Decimal("1.30")


def test_pu06_cp03_rechazar_ingreso_cero() -> None:
    """PU-06-CP-03: rechaza un ingreso de cantidad cero."""
    with pytest.raises(ValueError):
        registrar_ingreso(Decimal("1"), Decimal("0"))


def test_pu06_cp04_rechazar_stock_o_ingreso_negativo() -> None:
    """PU-06-CP-04: rechaza valores negativos de stock y cantidad ingresada."""
    with pytest.raises(ValueError):
        registrar_ingreso(Decimal("-1"), Decimal("1"))
    with pytest.raises(ValueError):
        registrar_ingreso(Decimal("1"), Decimal("-0.01"))


def test_pu07_cp01_registrar_salida_hasta_stock_cero() -> None:
    """PU-07-CP-01: permite retirar exactamente todo el stock."""
    assert registrar_salida(Decimal("2.5"), Decimal("2.5")) == Decimal("0.0")


def test_pu07_cp02_registrar_salida_fraccionada() -> None:
    """PU-07-CP-02: calcula correctamente una salida fraccionada."""
    assert registrar_salida(Decimal("1.25"), Decimal("0.2")) == Decimal("1.05")


def test_pu07_cp03_rechazar_salida_superior_al_stock() -> None:
    """PU-07-CP-03: impide que una salida deje existencias negativas."""
    with pytest.raises(ValueError):
        registrar_salida(Decimal("1"), Decimal("1.01"))


def test_pu07_cp04_rechazar_salida_cero_o_negativa() -> None:
    """PU-07-CP-04: rechaza cantidades de salida cero o negativas."""
    with pytest.raises(ValueError):
        registrar_salida(Decimal("1"), Decimal("0"))
    with pytest.raises(ValueError):
        registrar_salida(Decimal("1"), Decimal("-0.1"))


def test_pu08_cp01_stock_inferior_al_minimo_es_critico() -> None:
    """PU-08-CP-01: identifica como crítico el stock inferior al mínimo."""
    assert calcular_stock_critico(Decimal("0.5"), Decimal("1")) is True


def test_pu08_cp02_stock_igual_al_minimo_es_critico() -> None:
    """PU-08-CP-02: considera crítico el stock igual al mínimo."""
    assert calcular_stock_critico(Decimal("1"), Decimal("1")) is True


def test_pu08_cp03_stock_superior_al_minimo_no_es_critico() -> None:
    """PU-08-CP-03: no marca crítico el stock que supera el mínimo."""
    assert calcular_stock_critico(Decimal("1.01"), Decimal("1")) is False


def test_pu08_cp04_rechazar_stock_o_minimo_negativo() -> None:
    """PU-08-CP-04: rechaza existencias o mínimo negativos."""
    with pytest.raises(ValueError):
        calcular_stock_critico(Decimal("-0.01"), Decimal("1"))
    with pytest.raises(ValueError):
        calcular_stock_critico(Decimal("1"), Decimal("-0.01"))


def test_pu09_cp01_alertar_productos_agotados(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-09-CP-01: devuelve productos agotados cuyo mínimo es positivo."""
    alertas = generar_alertas_stock(catalogo_prueba)

    assert [alerta["codigo"] for alerta in alertas] == ["LUM-601", "REL-401"]


def test_pu09_cp02_incluir_stock_igual_al_minimo(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-09-CP-02: incluye el producto cuyo stock coincide con su mínimo."""
    catalogo_prueba["PRO-101"]["stock"] = Decimal("1")

    alertas = generar_alertas_stock(catalogo_prueba)

    assert any(alerta["codigo"] == "PRO-101" for alerta in alertas)


def test_pu09_cp03_catalogo_sin_stock_critico_devuelve_lista_vacia(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-09-CP-03: devuelve una lista vacía si todos superan su mínimo."""
    for producto in catalogo_prueba.values():
        producto["stock"] = Decimal(str(producto["stock_minimo"])) + Decimal("1")

    assert generar_alertas_stock(catalogo_prueba) == []


def test_pu09_cp04_rechazar_catalogo_con_stock_negativo(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-09-CP-04: valida los datos del catálogo antes de crear alertas."""
    catalogo = deepcopy(catalogo_prueba)
    catalogo["PRO-101"]["stock"] = Decimal("-1")

    with pytest.raises(ValueError):
        generar_alertas_stock(catalogo)


def test_pu10_cp01_proponer_pedido_en_24_horas(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-10-CP-01: propone una reposición con el plazo mínimo permitido."""
    pedido = proponer_pedido_reposicion(
        catalogo_prueba["REL-401"], Decimal("3"), plazo_horas=24
    )

    assert pedido == {
        "codigo": "REL-401",
        "cantidad": Decimal("3"),
        "plazo_horas": 24,
        "estado": "pendiente_de_confirmacion",
    }


def test_pu10_cp02_proponer_pedido_fraccionado_en_48_horas(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-10-CP-02: admite cantidad fraccionada y plazo máximo de 48 horas."""
    producto = catalogo_prueba["LUM-601"]
    pedido = proponer_pedido_reposicion(producto, Decimal("0.25"), 48)

    assert pedido["cantidad"] == Decimal("0.25")
    assert pedido["plazo_horas"] == 48
    assert producto["stock"] == Decimal("0")


def test_pu10_cp03_rechazar_reposicion_con_stock_no_critico(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-10-CP-03: no propone reposición mientras el stock supera el mínimo."""
    with pytest.raises(ValueError):
        proponer_pedido_reposicion(
            catalogo_prueba["PRO-101"], Decimal("1"), plazo_horas=24
        )


def test_pu10_cp04_rechazar_cantidad_o_plazo_fuera_de_rango(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-10-CP-04: rechaza pedidos vacíos y plazos fuera de 24 a 48 horas."""
    producto = catalogo_prueba["REL-401"]
    with pytest.raises(ValueError):
        proponer_pedido_reposicion(producto, Decimal("0"), plazo_horas=24)
    with pytest.raises(ValueError):
        proponer_pedido_reposicion(producto, Decimal("1"), plazo_horas=23)
