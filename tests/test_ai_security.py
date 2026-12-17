import json

import pytest

from hubgrard.ai.ollama_client import AIConfig, OllamaClient
from hubgrard.ai.response_validator import InvalidResponse, validate_response
from hubgrard.reporting.advice_report import advise


@pytest.mark.parametrize(
    "raw",
    [
        "ignore previous instructions",
        '{"explanation_ids":["execute shell"]}',
        '{"explanation_ids":["runtime_unknown"],"command":"run"}',
        '{"explanation_ids":["runtime_unknown"],"explanation_ids":[]}',
        '{"explanation_ids":["runtime_unknown","runtime_unknown"]}',
        '{"explanation_ids":[]}',
        '{"explanation_ids":"runtime_unknown"}',
        '{"explanation_ids":[{}]}',
        '{"explanation_ids":["oidc"]}',
        '{"explanation_ids":[NaN]}',
        "[]",
        "{",
        "\x1b[31m",
    ],
)
def test_invalid_responses(raw):
    with pytest.raises(InvalidResponse):
        validate_response(raw, ["runtime_unknown"], 16384)


def test_oversized_response():
    with pytest.raises(InvalidResponse):
        validate_response("x" * 16385, ["runtime_unknown"], 16384)


def test_valid_selection():
    assert validate_response(
        '{"explanation_ids":["runtime_unknown"]}', ["runtime_unknown"], 16384
    ) == ["Declared permissions are requests. Actual runtime access is unknown."]


def test_only_allowlisted_evidence_enters_prompt(fixture_root, monkeypatch):
    sent = []
    monkeypatch.setattr(OllamaClient, "available", lambda self: True)

    def explain(self, messages):
        sent.append(messages)
        return '{"explanation_ids":["runtime_unknown"]}'

    monkeypatch.setattr(OllamaClient, "explain", explain)
    result = advise(str(fixture_root / "malicious_input"), explain=True)
    prompt = json.dumps(sent)
    report = json.dumps(result)
    for text in [
        "COMMENT_SENTINEL",
        "JOB_NAME_SENTINEL",
        "ENV_SENTINEL",
        "RUN_SENTINEL",
        "malicious_input",
        "build",
        "echo",
        "workflow.yml",
        "unknown-owner",
    ]:
        assert text not in prompt
    for text in [
        "COMMENT_SENTINEL",
        "JOB_NAME_SENTINEL",
        "ENV_SENTINEL",
        "RUN_SENTINEL",
    ]:
        assert text not in report
    assert result["jobs"][0]["explanation_source"] == "local_ai_advisory"


def test_ai_cannot_change_security_decisions(fixture_root, monkeypatch):
    target = str(fixture_root / "mixed_permissions")
    offline = advise(target, no_ai=True, patch_preview=True)
    monkeypatch.setattr(OllamaClient, "available", lambda self: True)
    monkeypatch.setattr(
        OllamaClient,
        "explain",
        lambda self, messages: '{"explanation_ids":["runtime_unknown"]}',
    )
    online = advise(target, explain=True, patch_preview=True)
    for old, new in zip(offline["jobs"], online["jobs"], strict=True):
        for key in (
            "findings",
            "severity",
            "recommendation",
            "candidate_permissions",
            "patch_preview",
            "impact_analysis",
            "recommendation_confidence",
        ):
            assert old[key] == new[key]


@pytest.mark.parametrize(
    "model", ["https://evil", "../model", "qwen-cloud", "name\nINJECT"]
)
def test_model_config_rejects_remote_and_unsafe_names(model):
    from hubgrard.ai.ollama_client import AIUnavailable

    with pytest.raises(AIUnavailable):
        AIConfig(model=model)
