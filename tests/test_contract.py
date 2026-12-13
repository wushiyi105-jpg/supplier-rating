"""Contract tests for supplier_rating: samples, surfaces and packaging."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from typer.testing import CliRunner

import supplier_rating
from supplier_rating.domain import spec
from supplier_rating.domain.engine import CaseValidationError, build_draft, canonical_digest
from supplier_rating.iface.cli import app
from supplier_rating.iface.web import app as web_app

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_PATH = ROOT / "examples" / "supplier-rating-case.json"
runner = CliRunner()


def sample() -> dict[str, Any]:
    return json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))


def test_sample_is_synthetic_and_scoped() -> None:
    case = sample()
    facts = case["facts"]
    assert case["case_id"] == "supplier-rating-synthetic-001"
    assert facts["synthetic"] is True
    assert len(facts["suppliers"]) == 5
    assert case["sources"]
    assert all(source.get("version") for source in case["sources"])


def test_draft_is_model_pending_and_keeps_source_refs() -> None:
    draft = build_draft(sample())
    assert draft["status"] == "model_pending"
    assert draft["artifact_kind"] == spec.ARTIFACT_KIND == "供应商证据评分卡"
    assert draft["model_task"] == spec.MODEL_TASK
    assert draft["schema_version"] == spec.SCHEMA_VERSION
    assert draft["source_refs"]
    assert len(draft["input_sha256"]) == 64


def test_invalid_cases_are_rejected() -> None:
    case = sample()
    case["sources"] = []
    try:
        build_draft(case)
    except CaseValidationError as exc:
        assert "sources" in str(exc)
    else:
        raise AssertionError("empty sources must be rejected")

    broken = sample()
    del broken["facts"]
    try:
        build_draft(broken)
    except CaseValidationError as exc:
        assert "facts" in str(exc)
    else:
        raise AssertionError("missing facts must be rejected")


def test_digest_is_stable_and_order_insensitive() -> None:
    case = sample()
    reordered = {key: case[key] for key in reversed(list(case))}
    assert canonical_digest(case) == canonical_digest(sample())
    assert canonical_digest(case) == canonical_digest(reordered)


def test_cli_exposes_ten_commands() -> None:
    names = {command.callback.__name__ for command in app.registered_commands}
    assert names == {
        "intake",
        "run",
        "show",
        "export",
        "revise",
        "confirm",
        "history",
        "doctor",
        "agent_run",
        "agent_confirm",
    }
    assert {group.name for group in app.registered_groups} == {"settings"}


def test_web_exposes_stage_c_routes() -> None:
    routes = {
        (route.path, tuple(sorted(route.methods or [])))
        for route in web_app.routes
        if hasattr(route, "methods")
    }
    expected = {
        ("/", ("GET",)),
        ("/intake", ("GET",)),
        ("/intake", ("POST",)),
        ("/reports", ("GET",)),
        ("/reports", ("POST",)),
        ("/reports/{report_id}", ("GET",)),
        ("/reports/{report_id}/page", ("GET",)),
        ("/reports/{report_id}/sheet", ("GET",)),
        ("/reports/{report_id}/edits", ("POST",)),
        ("/reports/{report_id}/confirm", ("POST",)),
        ("/sample", ("GET",)),
        ("/healthz", ("GET",)),
        ("/workbench", ("GET",)),
        ("/reports-page", ("GET",)),
        ("/agent", ("GET",)),
        ("/agent/reports", ("POST",)),
        ("/agent/run", ("POST",)),
        ("/agent/{report_id}/confirm", ("POST",)),
        ("/settings", ("GET",)),
        ("/settings/api", ("GET",)),
        ("/settings/api", ("POST",)),
        ("/settings/test", ("POST",)),
        ("/settings/key", ("DELETE",)),
        ("/about", ("GET",)),
    }
    assert expected <= routes
    assert len(expected) == 24


def test_packaging_and_schema_are_aligned() -> None:
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'name = "supplier-rating"' in text
    assert 'version = "0.3.0"' in text
    assert supplier_rating.__version__ == "0.3.0"
    assert 'supplier_rating = "supplier_rating.iface.cli:app"' in text
    assert "Genevieve Archer" in text and "JohnAbuhl@outlook.com" in text
    assert set(spec.OUTPUT_KEYS) == {"summary", "findings", "composition", "checks", "risks"}
    assert len(spec.CHECK_IDS) == spec.GATE_CHECKS == 20
