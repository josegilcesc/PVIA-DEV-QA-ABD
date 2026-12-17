"""Restablece interactivamente la contraseña de una cuenta PVIA en PostgreSQL."""

from __future__ import annotations

import hmac
from getpass import getpass

from config import get_settings
from werkzeug.security import generate_password_hash

from db.repositorio_pg import RepositorioPVIA

_MIN_PASSWORD_LENGTH = 12


def main() -> int:
    settings = get_settings()
    if settings.mode != "postgres":
        print("Configura APP_MODE=postgres y conecta el túnel SSH antes de continuar.")
        return 1

    repositorio = RepositorioPVIA(settings)
    try:
        correo = input("Correo de la cuenta que deseas restablecer: ").strip()
        estado_cuenta = repositorio.obtener_estado_usuario_para_reset(correo)
        if estado_cuenta is None:
            print("No existe una cuenta con ese correo; no se modificó nada.")
            return 1
        if not estado_cuenta:
            print("La cuenta está inactiva; un administrador debe habilitarla primero.")
            return 1

        password = getpass("Nueva contraseña (mínimo 12 caracteres): ")
        confirmacion = getpass("Repite la nueva contraseña: ")
        if len(password) < _MIN_PASSWORD_LENGTH:
            print("La contraseña nueva debe tener al menos 12 caracteres.")
            return 1
        if not hmac.compare_digest(password, confirmacion):
            print("Las contraseñas no coinciden; no se modificó la cuenta.")
            return 1
        if input("Escribe CAMBIAR para confirmar la actualización: ").strip() != "CAMBIAR":
            print("Operación cancelada; no se modificó la cuenta.")
            return 0

        hash_seguro = generate_password_hash(password, method="scrypt")
        repositorio.establecer_password_hash(correo, hash_seguro)
        print("Contraseña actualizada. El valor original no se consultó ni se mostró.")
        return 0
    finally:
        repositorio.cerrar()


if __name__ == "__main__":
    raise SystemExit(main())
