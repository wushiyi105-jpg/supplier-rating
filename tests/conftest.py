"""Shared fixtures for the supplier rating test suite."""
from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from supplier_rating.domain import engine
from supplier_rating.domain.facts import build_facts
from supplier_rating.domain.model import ModelConfig
from supplier_rating.domain.store import SheetStore
from tests import fixture_model

REPO = Path(__file__).resolve().parents[1]
CASE_PATH = REPO / "examples" / "supplier-rating-case.json"


@pytest.fixture(scope="session")
def case() -> dict[str, Any]:
    return json.loads(CASE_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def facts(case: dict[str, Any]) -> dict[str, Any]:
    return build_facts(case)


@pytest.fixture()
def oracle(facts: dict[str, Any]) -> dict[str, Any]:
    return fixture_model.build_output(facts)


@pytest.fixture()
def store(tmp_path: Path) -> Iterator[SheetStore]:
    sheet_store = SheetStore(tmp_path / "sheets.sqlite3")
    yield sheet_store
    sheet_store.close()


@pytest.fixture()
def served(facts: dict[str, Any]) -> Iterator[fixture_model.StubModel]:
    with fixture_model.StubModel(fixture_model.build_output(facts)) as stub:
        yield stub


@pytest.fixture()
def config(served: fixture_model.StubModel) -> ModelConfig:
    return ModelConfig(
        base_url=served.base_url,
        api_key="synthetic-key",
        model="synthetic-model",
        timeout=10.0,
    )


@pytest.fixture()
def report(
    case: dict[str, Any], config: ModelConfig, store: SheetStore
) -> dict[str, Any]:
    record, _ = engine.run_report(case, config=config, store=store)
    return record


@pytest.fixture()
def client(
    case: dict[str, Any],
    served: fixture_model.StubModel,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[Any]:
    monkeypatch.setenv("SUPPLIER_RATING_DB", str(tmp_path / "web.sqlite3"))
    monkeypatch.setenv("SUPPLIER_RATING_MODEL_BASE_URL", served.base_url)
    monkeypatch.setenv("SUPPLIER_RATING_MODEL_API_KEY", "synthetic-key")
    monkeypatch.setenv("SUPPLIER_RATING_MODEL_NAME", "synthetic-model")
    monkeypatch.setenv("SUPPLIER_RATING_MODEL_TIMEOUT", "10")
    from fastapi.testclient import TestClient

    from supplier_rating.iface.web import app

    with TestClient(app) as test_client:
        yield test_client
