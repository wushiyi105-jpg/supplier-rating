"""Runtime model client tests: configuration, payload, envelope and failure modes."""
from __future__ import annotations

import json
from typing import Any

import pytest

from supplier_rating.domain import model as model_mod
from supplier_rating.domain import spec
from supplier_rating.domain.model import (
    HttpTransport,
    ModelConfig,
    ModelConfigError,
    ModelHTTPError,
    ModelOutputError,
    ModelTimeout,
    build_messages,
    generate,
    parse_envelope,
    parse_output,
)
from tests.fixture_model import StubModel


class FakeResponse:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *exc: Any) -> None:
        return None

    def read(self) -> bytes:
        return self._body


def test_from_env_requires_all_three_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "SUPPLIER_RATING_MODEL_BASE_URL",
        "SUPPLIER_RATING_MODEL_API_KEY",
        "SUPPLIER_RATING_MODEL_NAME",
    ):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(ModelConfigError, match="must be set"):
        ModelConfig.from_env()

    monkeypatch.setenv("SUPPLIER_RATING_MODEL_BASE_URL", "http://127.0.0.1:9/v1")
    monkeypatch.setenv("SUPPLIER_RATING_MODEL_API_KEY", "k")
    monkeypatch.setenv("SUPPLIER_RATING_MODEL_NAME", "m")
    monkeypatch.setenv("SUPPLIER_RATING_MODEL_TIMEOUT", "12")
    config = ModelConfig.from_env()
    assert config.timeout == 12.0
    assert config.base_url.endswith("/v1")


def test_payload_carries_candidates_and_top_blocking(facts: dict[str, Any]) -> None:
    messages = build_messages(facts)
    assert messages[0]["role"] == "system"
    assert "供应商" in messages[0]["content"]
    payload = json.loads(messages[1]["content"].split("\n", 1)[1])
    assert payload["candidate_ids"] == facts["item_ids"]
    assert payload["blocking_ids"] == facts["blocking_ids"]
    assert payload["top_blocking"] == facts["blocking_ids"][0] == "QL-01"
    assert len(payload["items"]) == 12
    assert payload["counts"]["suppliers"] == 5
    assert [part["part_key"] for part in payload["composition"]] == list(spec.PART_ORDER)
    assert payload["output_schema"]["findings"][0]["item_id"] == "string"


def test_generate_posts_once_to_an_openai_compatible_endpoint(
    facts: dict[str, Any], served: StubModel, config: ModelConfig
) -> None:
    output, requests = generate(config, facts)
    assert requests == 1
    assert len(served.calls) == 1
    assert served.calls[0]["model"] == "synthetic-model"
    assert output["findings"]
    assert output["summary"]


def test_http_errors_timeouts_and_bad_json_are_explicit(
    facts: dict[str, Any], monkeypatch: pytest.MonkeyPatch, config: ModelConfig
) -> None:
    def raise_http(*args: Any, **kwargs: Any) -> Any:
        raise model_mod.urllib.error.HTTPError("http://x", 500, "boom", None, None)

    monkeypatch.setattr(model_mod.urllib.request, "urlopen", raise_http)
    with pytest.raises(ModelHTTPError, match="HTTP 500"):
        generate(config, facts)

    def raise_timeout(*args: Any, **kwargs: Any) -> Any:
        raise TimeoutError

    monkeypatch.setattr(model_mod.urllib.request, "urlopen", raise_timeout)
    with pytest.raises(ModelTimeout, match="timed out"):
        generate(config, facts)

    monkeypatch.setattr(
        model_mod.urllib.request, "urlopen", lambda *a, **k: FakeResponse(b"not json")
    )
    with pytest.raises(ModelOutputError, match="not JSON"):
        generate(config, facts)

    monkeypatch.setattr(
        model_mod.urllib.request, "urlopen", lambda *a, **k: FakeResponse(b"{}")
    )
    with pytest.raises(ModelOutputError, match="choices"):
        generate(config, facts)


def test_parse_output_strips_fences_and_validates_shape(facts: dict[str, Any]) -> None:
    body = json.dumps(
        {"summary": "s", "findings": [], "composition": [], "checks": [], "risks": []}
    )
    fenced = "```json\n" + body + "\n```"
    assert parse_output(fenced)["summary"] == "s"
    with pytest.raises(ModelOutputError, match="misses keys"):
        parse_output('{"summary": "s"}')
    with pytest.raises(ModelOutputError, match="must be an array"):
        parse_output(
            '{"summary": "s", "findings": {}, "composition": [], "checks": [], "risks": []}'
        )
    with pytest.raises(ModelOutputError, match="JSON object"):
        parse_output("[1, 2]")
    with pytest.raises(ModelOutputError, match="empty"):
        parse_envelope({"choices": [{"message": {"content": "  "}}]})


def test_transport_counts_requests(config: ModelConfig) -> None:
    transport = HttpTransport(config)
    assert transport.requests_made == 0
