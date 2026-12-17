"""Pruebas del formato, límites y validación de sugerencias de Groq."""

import json
from urllib.error import HTTPError

import pytest

import src.asistente_ia as asistente_ia
from src.asistente_ia import AsistenteIAError, recomendar_productos


class _FakeResponse:
    def __init__(self, content: str) -> None:
        self.content = json.dumps(
            {"choices": [{"message": {"content": content}}]}
        ).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self, _limit: int) -> bytes:
        return self.content


def test_sugerencias_de_groq_se_validan_y_solo_se_envia_catalogo_minimo(
    catalogo_prueba: dict[str, dict[str, object]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    respuesta = json.dumps(
        {
            "message": "Puedo mostrarte opciones del catálogo.",
            "suggestions": [
                {"code": "bom-501", "reason": "Coincide con la necesidad descrita."},
                {"code": "NO-999", "reason": "Este código no existe."},
            ],
            "questions": ["¿Qué tensión requiere la aplicación?"],
        }
    )

    def fake_urlopen(request, timeout):
        assert timeout == 20
        assert request.get_header("User-agent") == "PVIA/0.1 (Groq API client)"
        payload = json.loads(request.data)
        assert payload["model"] == "openai/gpt-oss-20b"
        assert payload["response_format"]["json_schema"]["strict"] is True
        user_input = json.loads(payload["messages"][1]["content"])
        assert user_input["necesidad"] == "bomba periférica"
        assert all(
            set(producto) == {"code", "name", "category", "technical_specs", "local_terms"}
            for producto in user_input["catalogo"]
        )
        return _FakeResponse(respuesta)

    monkeypatch.setattr(asistente_ia, "urlopen", fake_urlopen)

    result = recomendar_productos(
        "bomba periférica",
        catalogo_prueba,
        "test-api-key",
        "openai/gpt-oss-20b",
    )

    assert result["suggestions"] == [
        {"codigo": "BOM-501", "motivo": "Coincide con la necesidad descrita."}
    ]
    assert result["questions"] == ["¿Qué tensión requiere la aplicación?"]


def test_asistente_rechaza_consulta_larga_sin_llamar_a_groq(
    catalogo_prueba: dict[str, dict[str, object]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def no_deberia_llamarse(*_args, **_kwargs):
        pytest.fail("No debe llamar al proveedor para una consulta inválida.")

    monkeypatch.setattr(asistente_ia, "urlopen", no_deberia_llamarse)

    with pytest.raises(ValueError, match="500 caracteres"):
        recomendar_productos("x" * 501, catalogo_prueba, "test-api-key", "model")


def test_asistente_muestra_error_de_limite_del_proveedor(
    catalogo_prueba: dict[str, dict[str, object]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def rate_limited(*_args, **_kwargs):
        raise HTTPError("https://api.groq.com", 429, "Too Many Requests", {}, None)

    monkeypatch.setattr(asistente_ia, "urlopen", rate_limited)

    with pytest.raises(AsistenteIAError, match="temporalmente ocupado") as error:
        recomendar_productos("bomba", catalogo_prueba, "test-api-key", "model")

    assert error.value.status_code == 503


def test_asistente_sin_clave_informa_configuracion_requerida(
    catalogo_prueba: dict[str, dict[str, object]],
) -> None:
    with pytest.raises(AsistenteIAError, match="GROQ_API_KEY") as error:
        recomendar_productos("bomba", catalogo_prueba, "", "model")

    assert error.value.status_code == 503
