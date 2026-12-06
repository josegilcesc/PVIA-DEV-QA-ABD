"""Datos sintéticos de demostración para el modo local y las pruebas futuras."""

from decimal import Decimal
from typing import TypedDict


class ProductoInicial(TypedDict):
    """Forma de un producto incluido en el catálogo de demostración."""

    codigo: str
    codigo_barras: str
    nombre: str
    categoria: str
    seccion_percha: str
    marca: str
    unidad_medida: str
    sinonimos: tuple[str, ...]
    atributos_tecnicos: dict[str, str | int | Decimal]
    stock: Decimal
    stock_minimo: Decimal
    precios: dict[str, Decimal]
    complementos: tuple[str, ...]
    equivalencias: tuple[str, ...]


UNIDADES_MEDIDA: tuple[str, ...] = ("metro", "rollo", "unidad", "caja")

CATEGORIAS_INICIALES: tuple[str, ...] = (
    "bombas",
    "automatizacion",
    "luminarias",
    "conductores",
    "accesorios",
)

LISTAS_PRECIOS: tuple[str, ...] = ("cliente_final", "integrador", "especial")

CATALOGO_INICIAL: dict[str, ProductoInicial] = {
    "PRO-101": {
        "codigo": "PRO-101",
        "codigo_barras": "0000000000101",
        "nombre": "Presostato para bomba de agua 110/220 V",
        "categoria": "automatizacion",
        "seccion_percha": "automatizacion",
        "marca": "Demo",
        "unidad_medida": "unidad",
        "sinonimos": ("automatico", "automático", "control de presion"),
        "atributos_tecnicos": {"tension_v": "110/220"},
        "stock": Decimal("12"),
        "stock_minimo": Decimal("3"),
        "precios": {
            "cliente_final": Decimal("18.50"),
            "integrador": Decimal("17.50"),
            "especial": Decimal("16.75"),
        },
        "complementos": ("CON-201", "CIN-301"),
        "equivalencias": (),
    },
    "CON-201": {
        "codigo": "CON-201",
        "codigo_barras": "0000000000201",
        "nombre": "Contactor magnético 25 A bobina 220 V",
        "categoria": "automatizacion",
        "seccion_percha": "automatizacion",
        "marca": "Demo",
        "unidad_medida": "unidad",
        "sinonimos": ("automatico", "automático", "contactor"),
        "atributos_tecnicos": {"corriente_a": 25, "tension_bobina_v": 220},
        "stock": Decimal("7"),
        "stock_minimo": Decimal("2"),
        "precios": {
            "cliente_final": Decimal("24.00"),
            "integrador": Decimal("22.50"),
            "especial": Decimal("21.00"),
        },
        "complementos": ("REL-401",),
        "equivalencias": (),
    },
    "REL-401": {
        "codigo": "REL-401",
        "codigo_barras": "0000000000401",
        "nombre": "Relé térmico de sobrecarga 16-25 A",
        "categoria": "automatizacion",
        "seccion_percha": "automatizacion",
        "marca": "Demo",
        "unidad_medida": "unidad",
        "sinonimos": ("automatico", "automático", "rele", "relé", "protector de motor"),
        "atributos_tecnicos": {"corriente_minima_a": 16, "corriente_maxima_a": 25},
        "stock": Decimal("0"),
        "stock_minimo": Decimal("2"),
        "precios": {
            "cliente_final": Decimal("21.75"),
            "integrador": Decimal("20.00"),
            "especial": Decimal("19.00"),
        },
        "complementos": (),
        "equivalencias": (),
    },
    "CIN-301": {
        "codigo": "CIN-301",
        "codigo_barras": "0000000000301",
        "nombre": "Cinta aislante eléctrica de 3/4 pulgada",
        "categoria": "accesorios",
        "seccion_percha": "accesorios",
        "marca": "Demo",
        "unidad_medida": "rollo",
        "sinonimos": ("taipe", "cinta"),
        "atributos_tecnicos": {"ancho_pulgadas": Decimal("0.75")},
        "stock": Decimal("35"),
        "stock_minimo": Decimal("8"),
        "precios": {
            "cliente_final": Decimal("1.50"),
            "integrador": Decimal("1.35"),
            "especial": Decimal("1.20"),
        },
        "complementos": (),
        "equivalencias": (),
    },
    "BOM-501": {
        "codigo": "BOM-501",
        "codigo_barras": "0000000000501",
        "nombre": "Bomba periférica de agua 1 HP",
        "categoria": "bombas",
        "seccion_percha": "bombas",
        "marca": "Demo",
        "unidad_medida": "unidad",
        "sinonimos": ("bomba bala", "bomba de agua"),
        "atributos_tecnicos": {
            "potencia_hp": 1,
            "tension_v": 110,
            "corriente_a": Decimal("8.5"),
            "dimensiones_mm": "280x160x140",
        },
        "stock": Decimal("3"),
        "stock_minimo": Decimal("1"),
        "precios": {
            "cliente_final": Decimal("79.00"),
            "integrador": Decimal("74.00"),
            "especial": Decimal("70.00"),
        },
        "complementos": ("PRO-101",),
        "equivalencias": ("BOM-502",),
    },
    "BOM-502": {
        "codigo": "BOM-502",
        "codigo_barras": "0000000000502",
        "nombre": "Bomba periférica equivalente de agua 1 HP",
        "categoria": "bombas",
        "seccion_percha": "bombas",
        "marca": "Demo",
        "unidad_medida": "unidad",
        "sinonimos": ("bomba equivalente 1 hp",),
        "atributos_tecnicos": {
            "potencia_hp": 1,
            "tension_v": 110,
            "corriente_a": Decimal("8.5"),
            "dimensiones_mm": "280x160x140",
        },
        "stock": Decimal("2"),
        "stock_minimo": Decimal("1"),
        "precios": {
            "cliente_final": Decimal("82.00"),
            "integrador": Decimal("77.00"),
            "especial": Decimal("73.00"),
        },
        "complementos": ("PRO-101",),
        "equivalencias": ("BOM-501",),
    },
    "LUM-601": {
        "codigo": "LUM-601",
        "codigo_barras": "0000000000601",
        "nombre": "Lámpara LED tipo vela 9 W",
        "categoria": "luminarias",
        "seccion_percha": "luminarias",
        "marca": "Demo",
        "unidad_medida": "unidad",
        "sinonimos": ("vela", "foco vela", "lampara vela"),
        "atributos_tecnicos": {"potencia_w": 9, "tension_v": 110},
        "stock": Decimal("20"),
        "stock_minimo": Decimal("5"),
        "precios": {
            "cliente_final": Decimal("2.25"),
            "integrador": Decimal("2.05"),
            "especial": Decimal("1.90"),
        },
        "complementos": (),
        "equivalencias": (),
    },
    "CAB-701": {
        "codigo": "CAB-701",
        "codigo_barras": "0000000000701",
        "nombre": "Cable eléctrico flexible calibre 12",
        "categoria": "conductores",
        "seccion_percha": "conductores",
        "marca": "Demo",
        "unidad_medida": "metro",
        "sinonimos": ("cable numero 12", "conductor calibre 12"),
        "atributos_tecnicos": {"calibre_awg": 12, "material": "cobre"},
        "stock": Decimal("125.5"),
        "stock_minimo": Decimal("20"),
        "precios": {
            "cliente_final": Decimal("1.10"),
            "integrador": Decimal("1.00"),
            "especial": Decimal("0.92"),
        },
        "complementos": ("CIN-301",),
        "equivalencias": (),
    },
}
