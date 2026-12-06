import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class ProductoElectrico:
    codigo: str
    nombre_tecnico: str
    sinonimos: list[str]
    unidad_medida: str
    stock: float
    precio_base: float
    complementos: list[str]


CATALOGO_INICIAL: dict[str, ProductoElectrico] = {
    "PRO-101": ProductoElectrico(
        codigo="PRO-101",
        nombre_tecnico="Presostato para bomba de agua 110V/220V",
        sinonimos=["automatico", "automático", "control presion"],
        unidad_medida="unidad",
        stock=12.0,
        precio_base=18.50,
        complementos=["CON-201", "CIN-301"],
    ),
    "CON-201": ProductoElectrico(
        codigo="CON-201",
        nombre_tecnico="Contactor magnetico 25A bobina 220V",
        sinonimos=["automatico", "automático", "contactor"],
        unidad_medida="unidad",
        stock=7.0,
        precio_base=24.00,
        complementos=["REL-401"],
    ),
    "REL-401": ProductoElectrico(
        codigo="REL-401",
        nombre_tecnico="Rele termico de sobrecarga 16A-25A",
        sinonimos=["automatico", "automático", "rele"],
        unidad_medida="unidad",
        stock=0.0,
        precio_base=21.75,
        complementos=[],
    ),
    "CIN-301": ProductoElectrico(
        codigo="CIN-301",
        nombre_tecnico="Cinta aislante electrica 3/4 pulgada",
        sinonimos=["taipe", "cinta"],
        unidad_medida="rollo",
        stock=35.0,
        precio_base=1.50,
        complementos=[],
    ),
}


def normalizar_texto(texto: str | None) -> str:
    if not isinstance(texto, str):
        return ""
    return texto.strip().lower()


def buscar_productos(
    termino: str | None,
    catalogo: dict[str, ProductoElectrico] = CATALOGO_INICIAL,
) -> list[dict[str, object]]:
    """Busca productos por código, nombre técnico o sinónimo local sin sustituir automáticamente."""
    try:
        termino_limpio = normalizar_texto(termino)
        if not termino_limpio:
            return []

        resultados: list[dict[str, object]] = []
        for prod in catalogo.values():
            coincide_codigo = normalizar_texto(prod.codigo) == termino_limpio
            coincide_nombre = termino_limpio in normalizar_texto(prod.nombre_tecnico)
            coincide_sinonimo = any(termino_limpio == normalizar_texto(s) for s in prod.sinonimos)

            if coincide_codigo or coincide_nombre or coincide_sinonimo:
                resultados.append({
                    "codigo": prod.codigo,
                    "nombre_tecnico": prod.nombre_tecnico,
                    "unidad_medida": prod.unidad_medida,
                    "stock": prod.stock,
                    "disponible": prod.stock > 0,
                    "precio_base": prod.precio_base,
                    "requiere_confirmacion_vendedor": True,
                })
        return resultados
    except (AttributeError, TypeError, KeyError) as exc:
        logger.error("Error de datos en busqueda de productos: %s", exc)
        return []


def sugerir_complementos(
    codigo_producto: str | None,
    catalogo: dict[str, ProductoElectrico] = CATALOGO_INICIAL,
) -> list[str]:
    """Devuelve complementos con stock > 0 para que el vendedor decida."""
    codigo_limpio = normalizar_texto(codigo_producto).upper()
    if not codigo_limpio:
        return []

    prod: ProductoElectrico | None = catalogo.get(codigo_limpio)
    if prod is None:
        return []

    sugeridos: list[str] = []
    for cod_comp in prod.complementos:
        comp = catalogo.get(cod_comp)
        if comp and comp.stock > 0:
            sugeridos.append(f"{comp.codigo} - {comp.nombre_tecnico} ({comp.stock} {comp.unidad_medida})")
    return sugeridos


if __name__ == "__main__":
    hallazgos = buscar_productos("automático")
    print("Coincidencias para 'automático':", len(hallazgos))
    for item in hallazgos:
        print(" -", item["nombre_tecnico"], "| Stock:", item["stock"])
    print("Complementos PRO-101:", sugerir_complementos("PRO-101"))