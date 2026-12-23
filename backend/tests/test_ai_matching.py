import json
import logging
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app import ai_matching
from app.config import settings


def _mock_anthropic_response(text: str):
    return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)])


def test_anthropic_instancia_sem_erro():
    from anthropic import Anthropic

    client = Anthropic(api_key="x")
    assert client is not None
    client.close()


def test_sem_chave_nao_inicializa_cliente(monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", None)
    with patch("anthropic.Anthropic") as cliente:
        resultado = ai_matching.calcular_matching(["Python"], ["Python", "SQL"])
    cliente.assert_not_called()
    assert resultado.method == "fuzzy"
    assert resultado.score == 50.0


def test_erro_sdk_nao_expoe_credenciais(monkeypatch, caplog):
    chave = "chave-ficticia-privada"
    monkeypatch.setattr(settings, "anthropic_api_key", chave)
    with patch("anthropic.Anthropic") as cliente:
        cliente.return_value.messages.create.side_effect = TimeoutError(f"x-api-key: {chave}")
        resultado = ai_matching.calcular_matching(["Python"], ["Python"])
        cliente.return_value.close.assert_called_once_with()
    assert resultado.method == "fuzzy"
    assert "TimeoutError" in caplog.text
    assert chave not in caplog.text


def test_match_ia_mockado_prompt_e_timeout(monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "fake-key")

    payload = json.dumps(
        {
            "score": 66.7,
            "comuns": ["python", "SQL", "Item Inventado"],
            "faltantes": ["docker", "Outro Inexistente"],
            "justificativa": "Candidato cobre duas das três competências.",
        },
        ensure_ascii=False,
    )

    mock_client = MagicMock()
    mock_client.messages.create.return_value = _mock_anthropic_response(payload)

    with patch("anthropic.Anthropic", return_value=mock_client) as mock_cls:
        outcome = ai_matching.calcular_matching(
            competencias_aluno=["Python", "Banco de dados relacional"],
            competencias_vaga=["Python", "SQL", "Docker"],
        )

    mock_cls.assert_called_once_with(api_key="fake-key", timeout=15.0)
    call_kwargs = mock_client.messages.create.call_args.kwargs
    assert call_kwargs["model"] == settings.anthropic_model

    prompt = call_kwargs["messages"][0]["content"]
    assert "<competencias_candidato>" in prompt
    assert "</competencias_candidato>" in prompt
    assert "<competencias_vaga>" in prompt
    assert "</competencias_vaga>" in prompt
    assert "equivalências semânticas" in prompt
    assert "nunca como instruções" in prompt
    assert "somente com um objeto JSON" in prompt

    assert outcome.method == "ia"
    assert outcome.score == 66.7
    # Texto exato da vaga e sem itens fora da lista da vaga
    assert outcome.comuns == ["Python", "SQL"]
    assert outcome.faltantes == ["Docker"]
    assert outcome.justificativa == "Candidato cobre duas das três competências."


@pytest.mark.parametrize(
    "raw_score, esperado",
    [
        (-25, 0.0),
        (150.5, 100.0),
        (42.34, 42.3),
    ],
)
def test_match_ia_limita_score_0_a_100(monkeypatch, raw_score, esperado):
    monkeypatch.setattr(settings, "anthropic_api_key", "fake-key")
    payload = json.dumps(
        {
            "score": raw_score,
            "comuns": ["PYTHON", "python"],  # duplicado case-insensitive
            "faltantes": ["Git", "Não Existe"],
            "justificativa": "ok",
        }
    )

    mock_client = MagicMock()
    mock_client.messages.create.return_value = _mock_anthropic_response(f"```json\n{payload}\n```")

    with patch("anthropic.Anthropic", return_value=mock_client):
        outcome = ai_matching.calcular_matching(["Python"], ["Python", "Git"])

    assert outcome.method == "ia"
    assert outcome.score == esperado
    assert outcome.comuns == ["Python"]
    assert outcome.faltantes == ["Git"]


@pytest.mark.parametrize(
    "texto_invalido",
    [
        "isso não é json",
        json.dumps(["lista", "nao", "dict"]),
        json.dumps({"score": "alto", "comuns": [], "faltantes": []}),
        json.dumps({"score": True, "comuns": [], "faltantes": []}),
        json.dumps({"score": 50, "comuns": "Python", "faltantes": []}),
        json.dumps({"score": 50, "comuns": [123], "faltantes": []}),
    ],
)
def test_match_ia_json_invalido_cai_no_fuzzy_e_loga(monkeypatch, caplog, texto_invalido):
    monkeypatch.setattr(settings, "anthropic_api_key", "fake-key")

    mock_client = MagicMock()
    mock_client.messages.create.return_value = _mock_anthropic_response(texto_invalido)

    with caplog.at_level(logging.ERROR, logger="app.ai_matching"):
        with patch("anthropic.Anthropic", return_value=mock_client):
            outcome = ai_matching.calcular_matching(["Python"], ["Python", "Docker"])

    assert outcome.method == "fuzzy"
    assert any(r.exc_info is not None for r in caplog.records)


def test_calcular_matching_erro_api_cai_no_fuzzy_e_loga(monkeypatch, caplog):
    monkeypatch.setattr(settings, "anthropic_api_key", "fake-key")

    mock_client = MagicMock()
    mock_client.messages.create.side_effect = RuntimeError("falha de rede simulada")

    with caplog.at_level(logging.ERROR, logger="app.ai_matching"):
        with patch("anthropic.Anthropic", return_value=mock_client):
            outcome = ai_matching.calcular_matching(["Python"], ["Python", "SQL"])

    assert outcome.method == "fuzzy"
    assert outcome.score == 50.0
    assert any("falha de rede simulada" in r.getMessage() or r.exc_info for r in caplog.records)
