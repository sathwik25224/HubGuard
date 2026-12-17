import pytest

from hubgrard.ai.ollama_client import AIUnavailable, OllamaClient
from hubgrard.reporting.advice_report import advise


def forbidden(*args, **kwargs):
    raise AssertionError("Network forbidden")


def test_offline_and_explicit_disable(fixture_root, monkeypatch):
    monkeypatch.setattr(OllamaClient, "available", forbidden)
    monkeypatch.setenv("HUBGRARD_AI_ENABLED", "true")
    result = advise(str(fixture_root / "checkout_only"), no_ai=True)
    assert result["ai_enabled"] is False and result["analysis_status"] == "complete"


def test_default_offline(fixture_root, monkeypatch):
    monkeypatch.delenv("HUBGRARD_AI_ENABLED", raising=False)
    monkeypatch.setattr(OllamaClient, "available", forbidden)
    assert not advise(str(fixture_root / "checkout_only"))["ai_enabled"]


@pytest.mark.parametrize("failure", ["unavailable", "malformed", "oversized"])
def test_graceful_fallback(fixture_root, monkeypatch, failure):
    def available(self):
        if failure == "unavailable":
            raise AIUnavailable("provider_unavailable")
        return True

    monkeypatch.setattr(OllamaClient, "available", available)
    monkeypatch.setattr(
        OllamaClient,
        "explain",
        lambda *a: "x" * (16385 if failure == "oversized" else 1),
    )
    result = advise(str(fixture_root / "checkout_only"), explain=True)
    job = result["jobs"][0]
    assert result["analysis_status"] == "complete"
    assert job["explanation_source"] == "deterministic" and job["explanation"]


def test_invalid_config_falls_back(fixture_root, monkeypatch):
    monkeypatch.setenv("HUBGRARD_AI_TIMEOUT", "SECRET_BAD_VALUE")
    result = advise(str(fixture_root / "checkout_only"), explain=True)
    assert (
        result["analysis_status"] == "complete"
        and result["ai_status"] == "invalid_configuration"
    )
    assert "SECRET_BAD_VALUE" not in str(result)
