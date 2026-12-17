"""Pruebas de carga segura de configuración para Groq."""

from config import get_settings


def test_carga_clave_y_modelo_groq_sin_incluir_clave_en_repr(tmp_path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "APP_MODE=memory\nGROQ_API_KEY=local-test-key\nGROQ_MODEL=custom/model\n",
        encoding="utf-8",
    )

    settings = get_settings(environ={}, env_file=env_file)

    assert settings.groq_api_key == "local-test-key"
    assert settings.groq_model == "custom/model"
    assert "local-test-key" not in repr(settings)


def test_modelo_groq_tiene_un_default_actual(tmp_path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("APP_MODE=memory\n", encoding="utf-8")

    settings = get_settings(environ={}, env_file=env_file)

    assert settings.groq_model == "openai/gpt-oss-20b"
