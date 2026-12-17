"""Interfaz de consola sencilla para demostrar PVIA."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from config import get_settings

from db.repositorio_pg import RepositorioPVIA
from src.catalogo import buscar_productos
from src.inventario import generar_alertas_stock, proponer_pedido_reposicion
from src.recomendaciones import generar_recomendaciones
from src.ventas import crear_proforma, generar_reporte_ventas_rotacion_mensual


def _mostrar_menu() -> None:
    print("\n=== PVIA | Ventas y suministros eléctricos ===")
    print("1. Buscar productos")
    print("2. Ver complementos y equivalencias")
    print("3. Ver stock crítico")
    print("4. Registrar ingreso o salida de inventario")
    print("5. Ver Kardex")
    print("6. Proponer reposición 24-48 horas")
    print("7. Crear y confirmar proforma")
    print("8. Reporte de ventas y rotación mensual")
    print("0. Salir")


def _buscar(repo: RepositorioPVIA) -> None:
    termino = input("Código, nombre o sinónimo local: ")
    resultados = buscar_productos(termino, repo.obtener_catalogo())
    if not resultados:
        print("No se encontraron productos.")
        return
    for producto in resultados:
        print(
            f"{producto['codigo']} | {producto['nombre']} | "
            f"{producto['stock']} {producto['unidad_medida']}"
        )


def _mostrar_recomendaciones(repo: RepositorioPVIA) -> None:
    codigo = input("Código del producto: ")
    sugerencias = generar_recomendaciones(codigo, repo.obtener_catalogo())
    for tipo, productos in sugerencias.items():
        print(f"\n{tipo.capitalize()}:")
        if not productos:
            print("  Sin sugerencias.")
        for producto in productos:
            confirmacion = " (requiere confirmación)" if producto.get(
                "requiere_confirmacion_vendedor"
            ) else ""
            print(f"  {producto['codigo']} - {producto['nombre']}{confirmacion}")


def _mostrar_stock_critico(repo: RepositorioPVIA) -> None:
    alertas = generar_alertas_stock(repo.obtener_catalogo())
    if not alertas:
        print("No hay productos con stock crítico.")
        return
    for alerta in alertas:
        print(
            f"{alerta['codigo']}: stock {alerta['stock']} "
            f"(mínimo {alerta['stock_minimo']})"
        )


def _registrar_movimiento(repo: RepositorioPVIA) -> None:
    tipo = input("Tipo de movimiento [ingreso/salida]: ").strip().lower()
    codigo = input("Código del producto: ").strip().upper()
    cantidad = input("Cantidad: ")
    motivo = input("Motivo del movimiento: ")
    stock = repo.registrar_movimiento(codigo, tipo, cantidad, motivo)
    print(f"Movimiento registrado. Nuevo stock de {codigo}: {stock}")


def _mostrar_kardex(repo: RepositorioPVIA) -> None:
    movimientos = repo.obtener_movimientos()
    if not movimientos:
        print("Aún no hay movimientos de inventario.")
        return
    for movimiento in movimientos:
        print(
            f"{movimiento['fecha']} | {movimiento['codigo']} | {movimiento['tipo']} "
            f"{movimiento['cantidad']} | {movimiento['motivo']}"
        )


def _proponer_reposicion(repo: RepositorioPVIA) -> None:
    codigo = input("Código del producto: ").strip().upper()
    catalogo = repo.obtener_catalogo()
    producto = catalogo.get(codigo)
    if producto is None:
        raise ValueError(f"No existe el producto {codigo}")
    cantidad = input("Cantidad a solicitar: ")
    plazo = int(input("Plazo estimado (24 o 48 horas): "))
    propuesta = proponer_pedido_reposicion(producto, cantidad, plazo)
    print(f"Propuesta informativa (no confirmada): {propuesta}")


def _crear_venta(repo: RepositorioPVIA) -> None:
    codigo = input("Código del producto: ").strip().upper()
    cantidad = input("Cantidad (se permiten fracciones): ")
    lista = input("Lista [cliente_final/integrador/especial]: ").strip().lower()
    proforma = crear_proforma(
        [{"codigo": codigo, "cantidad": cantidad}],
        lista,
        repo.obtener_catalogo(),
    )
    print(f"Total de la proforma: ${proforma['total']}")
    if input("¿Confirmar venta? [s/N]: ").strip().lower() != "s":
        print("Proforma descartada; no se modificó el inventario.")
        return
    venta = repo.guardar_venta(proforma)
    print(f"Venta confirmada: {venta['id_venta']}")


def _reporte_mensual(repo: RepositorioPVIA) -> None:
    hoy = date.today()
    catalogo = repo.obtener_catalogo()
    stock_promedio = {
        codigo: max(
            Decimal(str(producto["stock"])),
            Decimal(str(producto["stock_minimo"])),
            Decimal("1"),
        )
        for codigo, producto in catalogo.items()
    }
    reporte = generar_reporte_ventas_rotacion_mensual(
        repo.obtener_ventas(),
        stock_promedio,
        hoy.year,
        hoy.month,
    )
    print(
        f"Ventas del mes: {reporte['cantidad_ventas']} | "
        f"Ingresos: ${reporte['ingresos_totales']}"
    )
    if not reporte["productos"]:
        print("Aún no hay ventas en el período.")
    for producto in reporte["productos"]:
        print(
            f"{producto['codigo']}: {producto['unidades_vendidas']} unidades | "
            f"rotación estimada {producto['rotacion']}"
        )


def ejecutar_menu(repo: RepositorioPVIA) -> None:
    """Ejecuta el menú hasta que el usuario seleccione salir."""
    acciones = {
        "1": _buscar,
        "2": _mostrar_recomendaciones,
        "3": _mostrar_stock_critico,
        "4": _registrar_movimiento,
        "5": _mostrar_kardex,
        "6": _proponer_reposicion,
        "7": _crear_venta,
        "8": _reporte_mensual,
    }
    while True:
        _mostrar_menu()
        opcion = input("Opción: ").strip()
        if opcion == "0":
            print("Hasta luego.")
            return
        accion = acciones.get(opcion)
        if accion is None:
            print("Opción no válida.")
            continue
        try:
            accion(repo)
        except (ValueError, RuntimeError) as exc:
            print(f"No se pudo completar la operación: {exc}")


def main() -> None:
    """Carga configuración y repositorio, y libera la conexión al salir."""
    repo = RepositorioPVIA(get_settings())
    try:
        if repo.settings.mode == "postgres":
            print(
                "La consola no implementa autenticación ni operaciones para el esquema "
                "real de la VM. Usa la interfaz web con sesión y permisos: python web_app.py"
            )
            return
        repo.inicializar_catalogo_si_vacio()
        print(f"Modo de persistencia: {repo.settings.mode}")
        ejecutar_menu(repo)
    finally:
        repo.cerrar()


if __name__ == "__main__":
    main()
