"""Stage C tests: read-only tools, tool-or-final plan, replay and pages."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from supplier_rating.domain.agent import confirm_agent, run_agent_report
from supplier_rating.domain.engine import TamperError
from supplier_rating.domain.facts import build_facts
from supplier_rating.domain.plan import PlanError
from supplier_rating.domain.store import SheetStore
from supplier_rating.domain.tools import ToolArgumentError, ToolNotFoundError, ToolRegistry
from supplier_rating.iface.web import app
from tests.fixture_model import build_output

client = TestClient(app)


def test_seven_tools_and_argument_errors(sample_case: dict, sample_facts: dict) -> None:
    registry = ToolRegistry(sample_facts, sample_case["sources"])
    assert len(registry.describe()) == 7
    overview = registry.call("supplier_overview", {})["observation"]
    assert overview["buyer"]["company"] == sample_facts["buyer"]["company"]
    assert overview["totals"]["average"] == sample_facts["totals"]["average"]
    supplier = sample_facts["suppliers"][0]
    detail = registry.call(
        "supplier_detail", {"supplier_id": supplier["supplier_id"]}
    )["observation"]
    assert detail["name"] == supplier["name"] and detail["line"]
    item = registry.call("item_detail", {"item_id": sample_facts["item_ids"][0]})["observation"]
    assert item["kind"] in {"QUAL", "DELIV", "QUALITY", "PRICE"}
    part = registry.call(
        "composition_detail", {"part_key": sample_facts["composition"][0]["part_key"]}
    )["observation"]
    assert part["score_text"]
    qual = registry.call(
        "qualification_detail", {"supplier_id": supplier["supplier_id"]}
    )["observation"]
    assert qual["required_total"] >= 1
    delivery = registry.call(
        "delivery_detail", {"supplier_id": supplier["supplier_id"]}
    )["observation"]
    assert delivery["orders"] >= 1
    source = registry.call("source_lookup", {"source_id": "S1"})["observation"]
    assert source["version"]
    with pytest.raises(ToolNotFoundError):
        registry.call("missing", {})
    with pytest.raises(ToolArgumentError):
        registry.call("item_detail", {"item_id": "NOPE"})
    with pytest.raises(ToolArgumentError):
        registry.call("supplier_overview", {"x": 1})


def test_plan_requires_two_distinct_tools(sample_case: dict, tmp_path) -> None:
    facts = build_facts(sample_case)
    store = SheetStore(tmp_path / "plans.sqlite3")
    steps = iter(
        [
            {"action": "tool", "tool": "supplier_overview", "args": {}, "reason": "总览"},
            {"action": "final", "output": build_output(facts), "reason": "结论"},
        ]
    )
    with pytest.raises(PlanError):
        run_agent_report(sample_case, decide=lambda state, trace: next(steps), store=store)


def test_agent_run_and_confirm_replay(sample_case: dict, tmp_path) -> None:
    facts = build_facts(sample_case)
    store = SheetStore(tmp_path / "plans.sqlite3")
    supplier_id = facts["suppliers"][0]["supplier_id"]
    steps = iter(
        [
            {"action": "tool", "tool": "supplier_overview", "args": {}, "reason": "总览"},
            {
                "action": "tool",
                "tool": "supplier_detail",
                "args": {"supplier_id": supplier_id},
                "reason": "供应商",
            },
            {"action": "final", "output": build_output(facts), "reason": "结论"},
        ]
    )
    record = run_agent_report(sample_case, decide=lambda state, trace: next(steps), store=store)
    assert record["status"] == "model_validated"
    assert record["agent_plan"]["summary"]["tools"] == [
        "supplier_overview",
        "supplier_detail",
    ]
    assert len(record["plan_sha256"]) == 64
    assert len(record["final_sha256"]) == 64
    assert confirm_agent(record["report_id"], store)["status"] == "confirmed"


def test_confirm_rejects_tampered_observation(sample_case: dict, tmp_path) -> None:
    facts = build_facts(sample_case)
    store = SheetStore(tmp_path / "plans.sqlite3")
    supplier_id = facts["suppliers"][0]["supplier_id"]
    steps = iter(
        [
            {"action": "tool", "tool": "supplier_overview", "args": {}, "reason": "总览"},
            {
                "action": "tool",
                "tool": "supplier_detail",
                "args": {"supplier_id": supplier_id},
                "reason": "供应商",
            },
            {"action": "final", "output": build_output(facts), "reason": "结论"},
        ]
    )
    record = run_agent_report(sample_case, decide=lambda state, trace: next(steps), store=store)
    plan = record["marks"]["agent_plan"]
    plan["trace"][1]["observation"]["name"] = "被篡改的供应商"
    store.save({**record, "marks": {**record["marks"], "agent_plan": plan}})
    with pytest.raises(TamperError):
        confirm_agent(record["report_id"], store)


def test_agent_http_and_pages(
    model_env, model_state, sample_case: dict, tmp_path, monkeypatch
) -> None:
    monkeypatch.setenv("SUPPLIER_RATING_DB", str(tmp_path / "web.sqlite3"))
    facts = build_facts(sample_case)
    supplier_id = facts["suppliers"][0]["supplier_id"]
    model_state.queue = [
        json.dumps(
            {"action": "tool", "tool": "supplier_overview", "args": {}, "reason": "总览"},
            ensure_ascii=False,
        ),
        json.dumps(
            {
                "action": "tool",
                "tool": "supplier_detail",
                "args": {"supplier_id": supplier_id},
                "reason": "供应商",
            },
            ensure_ascii=False,
        ),
        json.dumps(
            {"action": "final", "output": build_output(facts), "reason": "结论"},
            ensure_ascii=False,
        ),
    ]
    response = client.post("/agent/reports", json=sample_case)
    assert response.status_code == 200
    body = response.json()
    assert body["steps"] == 3
    assert body["tools"] == ["supplier_overview", "supplier_detail"]
    for path in ("/", "/workbench", "/intake", "/reports-page", "/agent", "/settings", "/about"):
        assert client.get(path).status_code == 200
    assert client.get(body["page"]).status_code == 200
    assert client.get("/static/app.css").status_code == 200


def test_agent_endpoint_maps_plan_error(model_env, model_state, sample_case: dict) -> None:
    model_state.queue = [
        json.dumps(
            {
                "action": "final",
                "output": build_output(build_facts(sample_case)),
                "reason": "跳步",
            },
            ensure_ascii=False,
        )
    ]
    response = client.post("/agent/reports", json=sample_case)
    assert response.status_code == 422
    assert "final before any successful tool call" in response.json()["detail"]


def test_settings_api_masks_key(model_env, tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("SUPPLIER_RATING_DB", str(tmp_path / "settings.sqlite3"))
    saved = client.post(
        "/settings/api",
        json={
            "base_url": "http://127.0.0.1:9/v1",
            "model": "synthetic-model",
            "api_key": "sk-synthetic-1234",
        },
    )
    assert saved.status_code == 200
    view = saved.json()
    assert view["key_masked"].endswith("1234")
    assert view["source"] == "database"
    assert client.get("/settings/api").json()["has_key"] is True
    cleared = client.delete("/settings/key").json()
    assert cleared["has_key"] is False

