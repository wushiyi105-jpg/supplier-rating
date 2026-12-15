"""Stage C tests: read-only tools, tool-or-final plan, replay and pages."""

from __future__ import annotations

import json

import pytest

from supplier_rating.domain.agent import confirm_agent, run_agent_report
from supplier_rating.domain.engine import TamperError
from supplier_rating.domain.facts import build_facts
from supplier_rating.domain.plan import PlanError
from supplier_rating.domain.store import SheetStore
from supplier_rating.domain.tools import ToolArgumentError, ToolNotFoundError, ToolRegistry
from tests.fixture_model import build_output


def test_seven_tools_and_argument_errors(case: dict, facts: dict) -> None:
    registry = ToolRegistry(facts, case["sources"])
    assert len(registry.describe()) == 7
    overview = registry.call("supplier_overview", {})["observation"]
    assert overview["buyer"]["company"] == facts["buyer"]["company"]
    assert overview["totals"]["average"] == facts["totals"]["average"]
    supplier = facts["suppliers"][0]
    detail = registry.call(
        "supplier_detail", {"supplier_id": supplier["supplier_id"]}
    )["observation"]
    assert detail["name"] == supplier["name"] and detail["line"]
    item = registry.call("item_detail", {"item_id": facts["item_ids"][0]})["observation"]
    assert item["kind"] in {"QUAL", "DELIV", "QUALITY", "PRICE"}
    part = registry.call(
        "composition_detail", {"part_key": facts["composition"][0]["part_key"]}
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


def test_plan_requires_two_distinct_tools(case: dict, tmp_path) -> None:
    facts = build_facts(case)
    store = SheetStore(tmp_path / "plans.sqlite3")
    steps = iter(
        [
            {"action": "tool", "tool": "supplier_overview", "args": {}, "reason": "总览"},
            {"action": "final", "output": build_output(facts), "reason": "结论"},
        ]
    )
    with pytest.raises(PlanError):
        run_agent_report(case, decide=lambda state, trace: next(steps), store=store)


def test_agent_run_and_confirm_replay(case: dict, tmp_path) -> None:
    facts = build_facts(case)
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
    record = run_agent_report(case, decide=lambda state, trace: next(steps), store=store)
    assert record["status"] == "model_validated"
    assert record["agent_plan"]["summary"]["tools"] == [
        "supplier_overview",
        "supplier_detail",
    ]
    assert len(record["plan_sha256"]) == 64
    assert len(record["final_sha256"]) == 64
    assert confirm_agent(record["report_id"], store)["status"] == "confirmed"


def test_confirm_rejects_tampered_observation(case: dict, tmp_path) -> None:
    facts = build_facts(case)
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
    record = run_agent_report(case, decide=lambda state, trace: next(steps), store=store)
    plan = record["marks"]["agent_plan"]
    plan["trace"][1]["observation"]["name"] = "被篡改的供应商"
    store.save({**record, "marks": {**record["marks"], "agent_plan": plan}})
    with pytest.raises(TamperError):
        confirm_agent(record["report_id"], store)


def test_agent_http_and_pages(client, case: dict, facts: dict, served) -> None:
    supplier_id = facts["suppliers"][0]["supplier_id"]
    served.queue[:] = [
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
    response = client.post("/agent/reports", json=case)
    assert response.status_code == 200
    body = response.json()
    assert body["steps"] == 3
    assert body["tools"] == ["supplier_overview", "supplier_detail"]
    for path in ("/", "/workbench", "/intake", "/reports-page", "/agent", "/settings", "/about"):
        assert client.get(path).status_code == 200
    assert client.get(body["page"]).status_code == 200
    assert client.get("/static/app.css").status_code == 200


def test_agent_endpoint_maps_plan_error(client, case: dict, facts: dict, served) -> None:
    served.queue[:] = [
        json.dumps(
            {
                "action": "final",
                "output": build_output(facts),
                "reason": "跳步",
            },
            ensure_ascii=False,
        )
    ]
    response = client.post("/agent/reports", json=case)
    assert response.status_code == 422
    assert "final before any successful tool call" in response.json()["detail"]


def test_settings_api_masks_key(client, monkeypatch) -> None:
    for key in (
        "LLM_BASE_URL",
        "LLM_MODEL",
        "LLM_API_KEY",
        "LLM_TIMEOUT_SECONDS",
        "SUPPLIER_RATING_MODEL_BASE_URL",
        "SUPPLIER_RATING_MODEL_API_KEY",
        "SUPPLIER_RATING_MODEL_NAME",
        "SUPPLIER_RATING_MODEL_TIMEOUT",
    ):
        monkeypatch.delenv(key, raising=False)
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

