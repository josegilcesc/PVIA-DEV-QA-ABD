"""Pruebas unitarias de autenticación con hashes reconocidos."""

import pytest
from werkzeug.security import generate_password_hash

from src.autenticacion_web import (
    FormatoHashNoCompatible,
    RolAplicacionNoReconocido,
    autenticar_usuario,
)


class RepositorioAutenticacionPrueba:
    def __init__(self, registro):
        self.registro = registro

    def obtener_usuario_login(self, correo):
        return self.registro if correo.casefold() == "ana@example.test" else None


def _registro(password_hash, rol="Cajero", estado=True, rol_activo=True):
    return {
        "id_usuario": 12,
        "nombre": "Ana",
        "apellido": "Mendoza",
        "password_hash": password_hash,
        "estado": estado,
        "nombre_rol": rol,
        "rol_activo": rol_activo,
    }


def test_autentica_hash_scrypt_y_devuelve_identidad_sin_hash():
    password_hash = generate_password_hash("password-de-prueba", method="scrypt")
    repositorio = RepositorioAutenticacionPrueba(_registro(password_hash))

    identidad = autenticar_usuario(repositorio, "ANA@example.test", "password-de-prueba")

    assert identidad == {
        "id_usuario": 12,
        "nombre": "Ana Mendoza",
        "rol": "seller",
        "rol_nombre": "Cajero",
    }
    assert "password_hash" not in identidad


def test_contrasena_incorrecta_cuenta_inactiva_y_hash_desconocido():
    hash_seguro = generate_password_hash("password-de-prueba", method="scrypt")
    repositorio = RepositorioAutenticacionPrueba(_registro(hash_seguro))
    assert autenticar_usuario(repositorio, "ana@example.test", "otra") is None

    repositorio.registro = _registro(hash_seguro, estado=False)
    assert autenticar_usuario(repositorio, "ana@example.test", "password-de-prueba") is None

    repositorio.registro = _registro("hash-no-compatible")
    with pytest.raises(FormatoHashNoCompatible):
        autenticar_usuario(repositorio, "ana@example.test", "password-de-prueba")


def test_rol_no_configurado_no_autentica():
    password_hash = generate_password_hash("password-de-prueba", method="scrypt")
    repositorio = RepositorioAutenticacionPrueba(_registro(password_hash, rol="Otro"))

    with pytest.raises(RolAplicacionNoReconocido):
        autenticar_usuario(repositorio, "ana@example.test", "password-de-prueba")
