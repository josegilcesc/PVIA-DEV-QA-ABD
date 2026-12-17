"""Configuración de PVIA desde variables de entorno y un archivo .env opcional."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

_VALID_SSL_MODES = {
    "disable",
    "allow",
    "prefer",
    "require",
    "verify-ca",
    "verify-full",
}
_ENV_KEY_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_DEFAULT_GROQ_MODEL = "openai/gpt-oss-20b"


@dataclass(frozen=True, slots=True)
class Settings:
    """Valores de configuración para el modo local o PostgreSQL."""

    mode: str
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str = field(repr=False)
    db_sslmode: str
    web_secret: str = field(default="", repr=False)
    web_cookie_secure: bool = False
    groq_api_key: str = field(default="", repr=False)
    groq_model: str = _DEFAULT_GROQ_MODEL


def _read_env_file(path: Path) -> dict[str, str]:
    """Lee asignaciones sencillas KEY=VALUE y admite valores entre comillas."""
    if not path.exists():
        return {}
    if not path.is_file():
        raise ValueError(f"La ruta de configuración no es un archivo: {path}")

    values: dict[str, str] = {}
    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            raise ValueError(f"Asignación inválida en {path}, línea {line_number}")

        key, value = (part.strip() for part in line.split("=", 1))
        if not _ENV_KEY_PATTERN.fullmatch(key):
            raise ValueError(f"Nombre de variable inválido en {path}, línea {line_number}")
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        elif value.startswith(("'", '"')) or value.endswith(("'", '"')):
            raise ValueError(f"Comillas sin cerrar en {path}, línea {line_number}")
        values[key] = value
    return values


def get_settings(
    environ: Mapping[str, str] | None = None,
    env_file: str | Path | None = None,
) -> Settings:
    """Carga y valida la configuración; las variables de entorno prevalecen sobre .env."""
    config_path = Path(env_file) if env_file is not None else Path(__file__).with_name(".env")
    if env_file is not None and not config_path.is_file():
        raise FileNotFoundError(f"No se encontró el archivo de configuración: {config_path}")
    values = _read_env_file(config_path)
    values.update(os.environ if environ is None else environ)

    mode = values.get("APP_MODE", "memory").strip().lower()
    if mode not in {"memory", "postgres"}:
        raise ValueError("APP_MODE debe ser 'memory' o 'postgres'")

    raw_port = values.get("DB_PORT", "5432").strip()
    try:
        port = int(raw_port)
    except ValueError as exc:
        raise ValueError("DB_PORT debe ser un número entero entre 1 y 65535") from exc
    if not 1 <= port <= 65535:
        raise ValueError("DB_PORT debe ser un número entero entre 1 y 65535")

    sslmode = values.get("DB_SSLMODE", "prefer").strip().lower()
    if sslmode not in _VALID_SSL_MODES:
        raise ValueError(f"DB_SSLMODE inválido: {sslmode}")

    raw_cookie_secure = values.get("PVIA_COOKIE_SECURE", "false").strip().lower()
    if raw_cookie_secure not in {"true", "false"}:
        raise ValueError("PVIA_COOKIE_SECURE debe ser 'true' o 'false'")

    settings = Settings(
        mode=mode,
        db_host=values.get("DB_HOST", "localhost").strip(),
        db_port=port,
        db_name=values.get("DB_NAME", "pvia_db").strip(),
        db_user=values.get("DB_USER", "pvia_app").strip(),
        db_password=values.get("DB_PASSWORD", ""),
        db_sslmode=sslmode,
        web_secret=values.get("PVIA_WEB_SECRET", "").strip(),
        web_cookie_secure=raw_cookie_secure == "true",
        groq_api_key=values.get("GROQ_API_KEY", "").strip(),
        groq_model=values.get("GROQ_MODEL", _DEFAULT_GROQ_MODEL).strip()
        or _DEFAULT_GROQ_MODEL,
    )
    if mode == "postgres":
        required_fields = {
            "DB_HOST": settings.db_host,
            "DB_NAME": settings.db_name,
            "DB_USER": settings.db_user,
            "DB_PASSWORD": settings.db_password,
        }
        missing_fields = [name for name, value in required_fields.items() if not value]
        if missing_fields:
            missing = ", ".join(missing_fields)
            raise ValueError(f"Faltan variables requeridas para PostgreSQL: {missing}")
    return settings
