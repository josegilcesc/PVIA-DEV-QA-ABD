"""Autenticación de cuentas para la interfaz web PVIA."""

from __future__ import annotations

import unicodedata
from collections.abc import Mapping
from typing import Protocol

from werkzeug.security import check_password_hash


class RepositorioAutenticacion(Protocol):
    """Interfaz mínima del repositorio requerida para iniciar sesión."""

    def obtener_usuario_login(self, correo: str) -> dict[str, object] | None: ...


class FormatoHashNoCompatible(ValueError):
    """Indica que el hash guardado debe restablecerse a un formato soportado."""


class RolAplicacionNoReconocido(ValueError):
    """Indica que la cuenta tiene un rol sin permisos configurados en la web."""


_ROLES_APLICACION = {
    "administrador": "admin",
    "cajero": "seller",
    "digitador de inventario": "inventory",
    "inventario": "inventory",
    "auditor": "auditor",
}


def _normalizar_rol(nombre_rol: str) -> str:
    normalizado = unicodedata.normalize("NFKD", nombre_rol.casefold())
    return "".join(
        caracter for caracter in normalizado if not unicodedata.combining(caracter)
    ).strip()


def autenticar_usuario(
    repositorio: RepositorioAutenticacion,
    correo: str,
    password: str,
) -> dict[str, object] | None:
    """Valida cuenta activa, hash seguro y rol existente; nunca devuelve el hash."""
    registro = repositorio.obtener_usuario_login(correo)
    if registro is None:
        return None
    if registro.get("estado") is not True or registro.get("rol_activo") is not True:
        return None

    hash_guardado = registro.get("password_hash")
    if not isinstance(hash_guardado, str) or not hash_guardado.startswith(
        ("scrypt:", "pbkdf2:sha256:")
    ):
        raise FormatoHashNoCompatible(
            "Restablece la contraseña usando el comando seguro de PVIA."
        )

    try:
        password_valido = check_password_hash(hash_guardado, password)
    except (TypeError, ValueError) as exc:
        raise FormatoHashNoCompatible(
            "El hash guardado no es válido; restablece la contraseña."
        ) from exc
    if not password_valido:
        return None

    nombre_rol = registro.get("nombre_rol")
    if not isinstance(nombre_rol, str):
        raise RolAplicacionNoReconocido("La cuenta no tiene un rol de aplicación válido")
    rol = _ROLES_APLICACION.get(_normalizar_rol(nombre_rol))
    if rol is None:
        raise RolAplicacionNoReconocido("La cuenta tiene un rol no configurado")

    nombre = " ".join(
        str(registro.get(campo, "")).strip()
        for campo in ("nombre", "apellido")
        if registro.get(campo)
    )
    return {
        "id_usuario": registro["id_usuario"],
        "nombre": nombre or str(registro["id_usuario"]),
        "rol": rol,
        "rol_nombre": nombre_rol,
    }


def es_identidad_valida(identidad: Mapping[str, object] | None) -> bool:
    """Comprueba la forma básica de una identidad antes de guardarla en sesión."""
    if identidad is None:
        return False
    rol = identidad.get("rol")
    return bool(
        identidad.get("id_usuario") is not None
        and isinstance(identidad.get("nombre"), str)
        and isinstance(rol, str)
        and rol in {"admin", "seller", "inventory", "auditor"}
        and isinstance(identidad.get("rol_nombre"), str)
    )
