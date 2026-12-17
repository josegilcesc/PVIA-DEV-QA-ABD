"""Carga idempotente de productos eléctricos de demostración en PostgreSQL."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

import psycopg
from config import get_settings


@dataclass(frozen=True, slots=True)
class ProductoDemo:
    codigo: str
    nombre: str
    categoria: str
    unidad: str
    abreviatura: str
    precio: Decimal
    stock: Decimal
    stock_minimo: Decimal
    especificaciones: str


def _producto(
    numero: int,
    nombre: str,
    categoria: str,
    unidad: str,
    abreviatura: str,
    precio: str,
    stock: str,
    stock_minimo: str,
    especificaciones: str,
) -> ProductoDemo:
    return ProductoDemo(
        codigo=f"PVIA-DEMO-{numero:03d}",
        nombre=f"[DEMO] {nombre}",
        categoria=categoria,
        unidad=unidad,
        abreviatura=abreviatura,
        precio=Decimal(precio),
        stock=Decimal(stock),
        stock_minimo=Decimal(stock_minimo),
        especificaciones=(
            "DEMO: precio y stock ilustrativos; no son cotización ni inventario real. "
            f"{especificaciones} Confirmar ficha del fabricante y normativa aplicable."
        ),
    )


PRODUCTOS_DEMO = (
    _producto(
        1,
        "Cable THHN cobre #14 AWG 600 V",
        "Conductores",
        "Metro",
        "m",
        "0.45",
        "100",
        "20",
        "Venta por metro.",
    ),
    _producto(
        2,
        "Cable THHN cobre #12 AWG 600 V",
        "Conductores",
        "Metro",
        "m",
        "0.68",
        "100",
        "20",
        "Venta por metro.",
    ),
    _producto(
        3,
        "Cable THHN cobre #10 AWG 600 V",
        "Conductores",
        "Metro",
        "m",
        "1.10",
        "80",
        "15",
        "Venta por metro.",
    ),
    _producto(
        4,
        "Cable flexible 2 x 14 AWG",
        "Conductores",
        "Metro",
        "m",
        "1.20",
        "60",
        "12",
        "Dos conductores; venta por metro.",
    ),
    _producto(
        5,
        "Cable flexible 2 x 12 AWG",
        "Conductores",
        "Metro",
        "m",
        "1.65",
        "60",
        "12",
        "Dos conductores; venta por metro.",
    ),
    _producto(
        6,
        "Conductor de cobre desnudo #8 AWG",
        "Puesta a tierra",
        "Metro",
        "m",
        "1.80",
        "40",
        "10",
        "Conductor para sistema de puesta a tierra; venta por metro.",
    ),
    _producto(
        7,
        "Varilla copperweld 5/8 x 2.4 m",
        "Puesta a tierra",
        "Unidad",
        "und",
        "9.50",
        "12",
        "3",
        "Varilla revestida de cobre; dimensiones referenciales.",
    ),
    _producto(
        8,
        "Tubo conduit PVC 1/2 pulg x 3 m",
        "Canalización",
        "Unidad",
        "und",
        "1.80",
        "30",
        "6",
        "Tramo de 3 m.",
    ),
    _producto(
        9,
        "Tubo conduit PVC 3/4 pulg x 3 m",
        "Canalización",
        "Unidad",
        "und",
        "2.50",
        "24",
        "5",
        "Tramo de 3 m.",
    ),
    _producto(
        10,
        "Tubo EMT 1/2 pulg x 3 m",
        "Canalización",
        "Unidad",
        "und",
        "4.20",
        "20",
        "4",
        "Tramo de 3 m.",
    ),
    _producto(
        11,
        "Tubo EMT 3/4 pulg x 3 m",
        "Canalización",
        "Unidad",
        "und",
        "5.80",
        "16",
        "4",
        "Tramo de 3 m.",
    ),
    _producto(
        12,
        "Codo conduit PVC 1/2 pulg",
        "Canalización",
        "Unidad",
        "und",
        "0.40",
        "30",
        "6",
        "Accesorio para conduit PVC.",
    ),
    _producto(
        13,
        "Unión conduit PVC 1/2 pulg",
        "Canalización",
        "Unidad",
        "und",
        "0.25",
        "30",
        "6",
        "Accesorio para conduit PVC.",
    ),
    _producto(
        14,
        "Conector EMT 1/2 pulg",
        "Canalización",
        "Unidad",
        "und",
        "0.35",
        "30",
        "6",
        "Accesorio de conexión EMT.",
    ),
    _producto(
        15,
        "Caja rectangular PVC 2 x 4 pulg",
        "Cajas eléctricas",
        "Unidad",
        "und",
        "0.35",
        "30",
        "6",
        "Caja para mecanismo eléctrico.",
    ),
    _producto(
        16,
        "Caja cuadrada PVC 4 x 4 pulg",
        "Cajas eléctricas",
        "Unidad",
        "und",
        "0.55",
        "24",
        "5",
        "Caja cuadrada para derivación.",
    ),
    _producto(
        17,
        "Caja octogonal PVC 4 pulg",
        "Cajas eléctricas",
        "Unidad",
        "und",
        "0.65",
        "20",
        "4",
        "Caja octogonal para punto de iluminación.",
    ),
    _producto(
        18,
        "Tapa ciega para caja 4 x 4 pulg",
        "Cajas eléctricas",
        "Unidad",
        "und",
        "0.25",
        "24",
        "5",
        "Tapa para caja cuadrada.",
    ),
    _producto(
        19,
        "Interruptor sencillo 10 A",
        "Mecanismos",
        "Unidad",
        "und",
        "0.90",
        "20",
        "4",
        "Mecanismo sencillo; verificar tensión y compatibilidad.",
    ),
    _producto(
        20,
        "Interruptor doble 10 A",
        "Mecanismos",
        "Unidad",
        "und",
        "1.60",
        "16",
        "4",
        "Mecanismo doble; verificar tensión y compatibilidad.",
    ),
    _producto(
        21,
        "Interruptor conmutador 3 vías 10 A",
        "Mecanismos",
        "Unidad",
        "und",
        "1.80",
        "12",
        "3",
        "Mecanismo conmutador; verificar tensión y compatibilidad.",
    ),
    _producto(
        22,
        "Tomacorriente dúplex 15 A",
        "Mecanismos",
        "Unidad",
        "und",
        "1.50",
        "20",
        "4",
        "Tomacorriente; verificar tensión y especificación del fabricante.",
    ),
    _producto(
        23,
        "Placa decorativa 1 puesto",
        "Mecanismos",
        "Unidad",
        "und",
        "0.40",
        "20",
        "4",
        "Placa para un mecanismo.",
    ),
    _producto(
        24,
        "Placa decorativa 2 puestos",
        "Mecanismos",
        "Unidad",
        "und",
        "0.60",
        "16",
        "4",
        "Placa para dos mecanismos.",
    ),
    _producto(
        25,
        "Breaker termomagnético monopolar 15 A",
        "Protección eléctrica",
        "Unidad",
        "und",
        "4.50",
        "12",
        "3",
        "Corriente nominal referencial; confirmar curva, tensión y compatibilidad.",
    ),
    _producto(
        26,
        "Breaker termomagnético monopolar 20 A",
        "Protección eléctrica",
        "Unidad",
        "und",
        "4.50",
        "12",
        "3",
        "Corriente nominal referencial; confirmar curva, tensión y compatibilidad.",
    ),
    _producto(
        27,
        "Breaker termomagnético bipolar 30 A",
        "Protección eléctrica",
        "Unidad",
        "und",
        "9.00",
        "8",
        "2",
        "Corriente nominal referencial; confirmar curva, tensión y compatibilidad.",
    ),
    _producto(
        28,
        "Tablero de distribución para 8 circuitos",
        "Protección eléctrica",
        "Unidad",
        "und",
        "22.00",
        "5",
        "1",
        "Capacidad referencial; confirmar dimensiones y compatibilidad.",
    ),
    _producto(
        29,
        "Lámpara LED 12 W base E27",
        "Iluminación",
        "Unidad",
        "und",
        "2.50",
        "20",
        "4",
        "Potencia y base referenciales; confirmar tensión y ficha técnica.",
    ),
    _producto(
        30,
        "Panel LED redondo empotrable 12 W",
        "Iluminación",
        "Unidad",
        "und",
        "6.50",
        "10",
        "2",
        "Potencia referencial; confirmar dimensiones, tensión y ficha técnica.",
    ),
)

DESCRIPCION_CATEGORIAS = {
    "Conductores": "Conductores eléctricos de demostración.",
    "Puesta a tierra": "Materiales de puesta a tierra de demostración.",
    "Canalización": "Tuberías y accesorios de canalización de demostración.",
    "Cajas eléctricas": "Cajas y tapas eléctricas de demostración.",
    "Mecanismos": "Interruptores, tomacorrientes y placas de demostración.",
    "Protección eléctrica": "Protecciones y tableros eléctricos de demostración.",
    "Iluminación": "Luminarias eléctricas de demostración.",
}


def _obtener_o_crear_categoria(cursor: psycopg.Cursor, nombre: str) -> int:
    cursor.execute(
        """
        SELECT id_categoria
        FROM public.categoria
        WHERE lower(btrim(nombre_categoria)) = lower(%s)
        ORDER BY id_categoria
        LIMIT 1
        """,
        (nombre,),
    )
    fila = cursor.fetchone()
    if fila is not None:
        return int(fila[0])

    cursor.execute(
        """
        INSERT INTO public.categoria (nombre_categoria, descripcion)
        VALUES (%s, %s)
        RETURNING id_categoria
        """,
        (nombre, DESCRIPCION_CATEGORIAS[nombre]),
    )
    return int(cursor.fetchone()[0])


def _obtener_o_crear_unidad(
    cursor: psycopg.Cursor,
    nombre: str,
    abreviatura: str,
) -> int:
    cursor.execute(
        """
        SELECT id_unidad
        FROM public.unidad_medida
        WHERE lower(btrim(nombre_unidad)) = lower(%s)
           OR lower(btrim(abreviatura)) = lower(%s)
        ORDER BY id_unidad
        LIMIT 1
        """,
        (nombre, abreviatura),
    )
    fila = cursor.fetchone()
    if fila is not None:
        return int(fila[0])

    cursor.execute(
        """
        INSERT INTO public.unidad_medida (nombre_unidad, abreviatura)
        VALUES (%s, %s)
        RETURNING id_unidad
        """,
        (nombre, abreviatura),
    )
    return int(cursor.fetchone()[0])


def cargar_productos_demo() -> tuple[list[tuple[str, str]], list[str], str]:
    settings = get_settings()
    if settings.mode != "postgres":
        raise RuntimeError("La carga requiere APP_MODE=postgres.")

    inserted: list[tuple[str, str]] = []
    skipped: list[str] = []
    connection = psycopg.connect(
        host=settings.db_host,
        port=settings.db_port,
        dbname=settings.db_name,
        user=settings.db_user,
        password=settings.db_password,
        sslmode=settings.db_sslmode,
        connect_timeout=5,
        autocommit=True,
    )
    try:
        with connection.transaction(), connection.cursor() as cursor:
            cursor.execute("SELECT current_database()")
            database_name = str(cursor.fetchone()[0])

            for producto in PRODUCTOS_DEMO:
                id_categoria = _obtener_o_crear_categoria(cursor, producto.categoria)
                id_unidad = _obtener_o_crear_unidad(cursor, producto.unidad, producto.abreviatura)
                cursor.execute(
                    """
                    INSERT INTO public.producto (
                        id_categoria, id_unidad, codigo_barra, nombre_producto,
                        especificaciones_tecnicas, precio_unitario, stock_actual,
                        stock_minimo, activo
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, TRUE)
                    ON CONFLICT (codigo_barra) DO NOTHING
                    RETURNING codigo_barra, nombre_producto
                    """,
                    (
                        id_categoria,
                        id_unidad,
                        producto.codigo,
                        producto.nombre,
                        producto.especificaciones,
                        producto.precio,
                        producto.stock,
                        producto.stock_minimo,
                    ),
                )
                fila = cursor.fetchone()
                if fila is None:
                    skipped.append(producto.codigo)
                else:
                    inserted.append((str(fila[0]), str(fila[1])))
    finally:
        connection.close()

    return inserted, skipped, database_name


def main() -> int:
    inserted, skipped, database_name = cargar_productos_demo()
    print(f"Base PostgreSQL: {database_name}")
    print(f"Productos de ejemplo agregados: {len(inserted)}")
    print(f"Ya existentes, sin modificar: {len(skipped)}")
    for codigo, nombre in inserted:
        print(f"{codigo}: {nombre}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
