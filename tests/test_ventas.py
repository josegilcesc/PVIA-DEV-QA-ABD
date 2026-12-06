"""Pruebas unitarias trazables para PU-16 a PU-20 de ventas."""

from datetime import date
from decimal import Decimal

import pytest

from src.ventas import (
    calcular_subtotal_linea,
    calcular_total_venta,
    crear_detalle_venta,
    crear_proforma,
    generar_reporte_ventas_rotacion_mensual,
)


def test_pu16_cp01_crear_detalle_con_cantidad_fraccionada(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-16-CP-01: crea una línea válida y conserva cantidades fraccionadas."""
    detalle = crear_detalle_venta(
        "BOM-501", Decimal("0.25"), "cliente_final", catalogo_prueba
    )

    assert detalle == {
        "codigo": "BOM-501",
        "cantidad": Decimal("0.25"),
        "precio_unitario": Decimal("79.00"),
        "subtotal": Decimal("19.75"),
    }


def test_pu16_cp02_permitir_venta_hasta_agotar_stock(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-16-CP-02: permite una línea cuya cantidad iguala el stock disponible."""
    detalle = crear_detalle_venta(
        "CON-201", Decimal("2.5"), "integrador", catalogo_prueba
    )

    assert detalle["cantidad"] == Decimal("2.5")
    assert detalle["subtotal"] == Decimal("56.25")


def test_pu16_cp03_rechazar_venta_sobre_stock(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-16-CP-03: rechaza cantidades superiores a las existencias."""
    with pytest.raises(ValueError):
        crear_detalle_venta(
            "CON-201", Decimal("2.51"), "integrador", catalogo_prueba
        )


def test_pu16_cp04_rechazar_cantidad_cero_o_lista_invalida(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-16-CP-04: rechaza cantidades vacías y listas de precios desconocidas."""
    with pytest.raises(ValueError):
        crear_detalle_venta(
            "CON-201", Decimal("0"), "cliente_final", catalogo_prueba
        )
    with pytest.raises(ValueError):
        crear_detalle_venta(
            "CON-201", Decimal("1"), "mayorista", catalogo_prueba
        )


def test_pu17_cp01_calcular_subtotal_decimal_fraccionado() -> None:
    """PU-17-CP-01: calcula y redondea el subtotal a centavos."""
    assert calcular_subtotal_linea(Decimal("1.10"), Decimal("1.25")) == Decimal("1.38")


def test_pu17_cp02_redondear_mitad_de_centavo_hacia_arriba() -> None:
    """PU-17-CP-02: aplica redondeo monetario HALF_UP."""
    assert calcular_subtotal_linea(Decimal("0.01"), Decimal("0.5")) == Decimal("0.01")


def test_pu17_cp03_precio_cero_con_cantidad_positiva() -> None:
    """PU-17-CP-03: permite un precio promocional cero con unidades válidas."""
    assert calcular_subtotal_linea(Decimal("0"), Decimal("2")) == Decimal("0.00")


def test_pu17_cp04_rechazar_importes_o_cantidades_invalidos() -> None:
    """PU-17-CP-04: rechaza precio negativo, cantidad negativa o cantidad cero."""
    with pytest.raises(ValueError):
        calcular_subtotal_linea(Decimal("-0.01"), Decimal("1"))
    with pytest.raises(ValueError):
        calcular_subtotal_linea(Decimal("1"), Decimal("-0.1"))
    with pytest.raises(ValueError):
        calcular_subtotal_linea(Decimal("1"), Decimal("0"))


def test_pu18_cp01_sumar_total_de_varias_lineas() -> None:
    """PU-18-CP-01: suma subtotales de varias líneas como Decimal."""
    detalles = [
        {"subtotal": Decimal("1.10")},
        {"subtotal": Decimal("2.25")},
    ]

    assert calcular_total_venta(detalles) == Decimal("3.35")


def test_pu18_cp02_total_de_una_linea() -> None:
    """PU-18-CP-02: devuelve el subtotal cuando la venta contiene una línea."""
    assert calcular_total_venta([{"subtotal": Decimal("3.5")}]) == Decimal("3.50")


def test_pu18_cp03_rechazar_venta_sin_detalles() -> None:
    """PU-18-CP-03: requiere al menos una línea para calcular el total."""
    with pytest.raises(ValueError):
        calcular_total_venta([])


def test_pu18_cp04_rechazar_subtotal_negativo_o_detalle_invalido() -> None:
    """PU-18-CP-04: valida cada detalle y evita totales basados en importes inválidos."""
    with pytest.raises(ValueError):
        calcular_total_venta([{"subtotal": Decimal("-0.01")}])
    with pytest.raises(ValueError):
        calcular_total_venta([None])  # type: ignore[list-item]


def test_pu19_cp01_proforma_lista_cliente_final(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-19-CP-01: calcula la proforma con la lista cliente_final."""
    proforma = crear_proforma(
        [{"codigo": "PRO-101", "cantidad": Decimal("1")}],
        "cliente_final",
        catalogo_prueba,
    )

    assert proforma["lista_precios"] == "cliente_final"
    assert proforma["total"] == Decimal("18.50")


def test_pu19_cp02_proforma_lista_integrador(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-19-CP-02: calcula la proforma con la lista integrador."""
    proforma = crear_proforma(
        [{"codigo": "PRO-101", "cantidad": Decimal("1")}],
        "integrador",
        catalogo_prueba,
    )

    assert proforma["lista_precios"] == "integrador"
    assert proforma["total"] == Decimal("17.50")


def test_pu19_cp03_proforma_lista_especial(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-19-CP-03: calcula la proforma con la lista especial."""
    proforma = crear_proforma(
        [{"codigo": "PRO-101", "cantidad": Decimal("1")}],
        "especial",
        catalogo_prueba,
    )

    assert proforma["lista_precios"] == "especial"
    assert proforma["total"] == Decimal("16.75")


def test_pu19_cp04_rechazar_lista_o_cantidad_total_invalida(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    """PU-19-CP-04: rechaza listas desconocidas y líneas que exceden stock acumulado."""
    with pytest.raises(ValueError):
        crear_proforma(
            [{"codigo": "PRO-101", "cantidad": Decimal("1")}],
            "mayorista",
            catalogo_prueba,
        )
    with pytest.raises(ValueError):
        crear_proforma(
            [
                {"codigo": "PRO-101", "cantidad": Decimal("2.5")},
                {"codigo": "PRO-101", "cantidad": Decimal("2.5")},
            ],
            "cliente_final",
            catalogo_prueba,
        )


def test_pu20_cp01_reporte_mensual_calcula_ingresos_y_rotacion() -> None:
    """PU-20-CP-01: resume ventas, unidades, ingresos y rotación del mes."""
    ventas = [
        {
            "fecha": date(2025, 5, 10),
            "detalles": [
                {
                    "codigo": "PRO-101",
                    "cantidad": Decimal("2"),
                    "precio_unitario": Decimal("18.50"),
                    "subtotal": Decimal("37.00"),
                }
            ],
            "total": Decimal("37.00"),
        }
    ]

    reporte = generar_reporte_ventas_rotacion_mensual(
        ventas, {"PRO-101": Decimal("4")}, 2025, 5
    )

    assert reporte == {
        "anio": 2025,
        "mes": 5,
        "cantidad_ventas": 1,
        "ingresos_totales": Decimal("37.00"),
        "productos": [
            {
                "codigo": "PRO-101",
                "unidades_vendidas": Decimal("2"),
                "ingresos": Decimal("37.00"),
                "rotacion": Decimal("0.5000"),
            }
        ],
    }


def test_pu20_cp02_ignorar_ventas_fuera_del_mes() -> None:
    """PU-20-CP-02: excluye ventas que no pertenecen al período solicitado."""
    ventas = [
        {
            "fecha": date(2025, 4, 30),
            "detalles": [
                {
                    "codigo": "PRO-101",
                    "cantidad": Decimal("1"),
                    "precio_unitario": Decimal("18.50"),
                    "subtotal": Decimal("18.50"),
                }
            ],
            "total": Decimal("18.50"),
        }
    ]

    reporte = generar_reporte_ventas_rotacion_mensual(
        ventas, {}, 2025, 5
    )

    assert reporte["cantidad_ventas"] == 0
    assert reporte["ingresos_totales"] == Decimal("0.00")
    assert reporte["productos"] == []


def test_pu20_cp03_rechazar_periodo_o_stock_promedio_invalidos() -> None:
    """PU-20-CP-03: valida mes, año y stock promedio positivo."""
    with pytest.raises(ValueError):
        generar_reporte_ventas_rotacion_mensual([], {}, 2025, 13)
    with pytest.raises(ValueError):
        generar_reporte_ventas_rotacion_mensual([], {}, 0, 5)
    with pytest.raises(ValueError):
        generar_reporte_ventas_rotacion_mensual(
            [
                {
                    "fecha": date(2025, 5, 1),
                    "detalles": [
                        {
                            "codigo": "PRO-101",
                            "cantidad": Decimal("1"),
                            "precio_unitario": Decimal("18.50"),
                            "subtotal": Decimal("18.50"),
                        }
                    ],
                    "total": Decimal("18.50"),
                }
            ],
            {"PRO-101": Decimal("0")},
            2025,
            5,
        )


def test_pu20_cp04_rechazar_detalle_con_total_inconsistente() -> None:
    """PU-20-CP-04: detecta importes que no coinciden con cantidad y precio."""
    ventas = [
        {
            "fecha": date(2025, 5, 10),
            "detalles": [
                {
                    "codigo": "PRO-101",
                    "cantidad": Decimal("1"),
                    "precio_unitario": Decimal("18.50"),
                    "subtotal": Decimal("18.00"),
                }
            ],
            "total": Decimal("18.00"),
        }
    ]

    with pytest.raises(ValueError):
        generar_reporte_ventas_rotacion_mensual(
            ventas, {"PRO-101": Decimal("4")}, 2025, 5
        )
