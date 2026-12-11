"""Gate tests: the oracle passes all twenty checks and each mutation is caught."""
from __future__ import annotations

import copy
from typing import Any

from supplier_rating.domain import spec
from supplier_rating.domain.gate import check_output, run_gate


def _failed(output: dict[str, Any], facts: dict[str, Any]) -> list[str]:
    return check_output(output, facts)["failed"]


def test_oracle_passes_every_check(facts: dict[str, Any], oracle: dict[str, Any]) -> None:
    gate = check_output(oracle, facts)
    assert gate["passed"] is True
    assert gate["failed"] == []
    assert gate["checks_count"] == spec.GATE_CHECKS == 20
    assert [check["id"] for check in gate["checks"]] == list(spec.CHECK_IDS)
    assert run_gate(oracle, facts)["passed"] is True


def test_short_summary_fails_length_gate(facts: dict[str, Any], oracle: dict[str, Any]) -> None:
    output = copy.deepcopy(oracle)
    output["summary"] = output["summary"][:150]
    assert "G1-1" in _failed(output, facts)


def test_dropping_a_blocking_item_fails_coverage(
    facts: dict[str, Any], oracle: dict[str, Any]
) -> None:
    output = copy.deepcopy(oracle)
    output["findings"] = [f for f in output["findings"] if f["item_id"] != "QF-02"]
    assert "G2-2" in _failed(output, facts)


def test_invented_item_id_fails_membership(facts: dict[str, Any], oracle: dict[str, Any]) -> None:
    output = copy.deepcopy(oracle)
    output["findings"][-1]["item_id"] = "QF-99"
    assert "G2-1" in _failed(output, facts)


def test_reason_code_must_be_copied(facts: dict[str, Any], oracle: dict[str, Any]) -> None:
    output = copy.deepcopy(oracle)
    output["findings"][0]["reason_code"] = "ON_TIME_LOW"
    assert "G2-3" in _failed(output, facts)


def test_value_text_must_be_copied(facts: dict[str, Any], oracle: dict[str, Any]) -> None:
    output = copy.deepcopy(oracle)
    output["findings"][0]["value_text"] += "（复核后调整）"
    assert "G2-4" in _failed(output, facts)


def test_attribution_must_keep_three_anchors(facts: dict[str, Any], oracle: dict[str, Any]) -> None:
    output = copy.deepcopy(oracle)
    item = next(i for i in facts["items"] if i["item_id"] == output["findings"][0]["item_id"])
    output["findings"][0]["attribution"] = (
        f"{item['supplier_id']} {item['label']}{item['score_text']}，"
        f"{item['metric_text']}，低于复核口径要求，本轮列为优先跟进项。"
    )
    assert "G3-4" in _failed(output, facts)


def test_evidence_must_be_a_traceable_excerpt(
    facts: dict[str, Any], oracle: dict[str, Any]
) -> None:
    output = copy.deepcopy(oracle)
    output["findings"][0]["evidence"] = "证据见附件与往来邮件"
    assert "G4-1" in _failed(output, facts)


def test_note_must_carry_item_id(facts: dict[str, Any], oracle: dict[str, Any]) -> None:
    output = copy.deepcopy(oracle)
    output["findings"][0]["note"] = "判断边界以采购档案与质检记录为准，须双向核实。"
    assert "G4-2" in _failed(output, facts)


def test_forbidden_promise_is_rejected(facts: dict[str, Any], oracle: dict[str, Any]) -> None:
    output = copy.deepcopy(oracle)
    output["findings"][0]["action"] = "保证中标，30 天内完成整改并复核指标"
    assert "G5-1" in _failed(output, facts)


def test_action_needs_action_word_and_number(facts: dict[str, Any], oracle: dict[str, Any]) -> None:
    output = copy.deepcopy(oracle)
    output["findings"][0]["action"] = "约谈供应商并复核整改情况"
    assert "G6-1" in _failed(output, facts)


def test_too_few_checks_fail(facts: dict[str, Any], oracle: dict[str, Any]) -> None:
    output = copy.deepcopy(oracle)
    output["checks"] = output["checks"][:1]
    assert "G6-1" in _failed(output, facts)


def test_order_must_start_with_largest_blocking_item(
    facts: dict[str, Any], oracle: dict[str, Any]
) -> None:
    output = copy.deepcopy(oracle)
    output["findings"] = list(reversed(output["findings"]))
    assert "G6-2" in _failed(output, facts)


def test_invented_number_fails_whitelist(facts: dict[str, Any], oracle: dict[str, Any]) -> None:
    output = copy.deepcopy(oracle)
    output["summary"] += "另据内部口径，可再压降 777 万元。"
    assert "G7-1" in _failed(output, facts)


def test_composition_score_text_must_be_copied(
    facts: dict[str, Any], oracle: dict[str, Any]
) -> None:
    output = copy.deepcopy(oracle)
    output["composition"][0]["score_text"] = "0.00 分"
    assert "G7-2" in _failed(output, facts)


def test_composition_explanation_length_is_enforced(
    facts: dict[str, Any], oracle: dict[str, Any]
) -> None:
    output = copy.deepcopy(oracle)
    output["composition"][0]["explanation"] = "资质失分偏高。"
    assert "G1-5" in _failed(output, facts)


def test_gate_reports_all_failures_together(facts: dict[str, Any], oracle: dict[str, Any]) -> None:
    output = copy.deepcopy(oracle)
    output["summary"] = "太短"
    output["checks"] = []
    failed = _failed(output, facts)
    assert {"G1-1", "G6-1"} <= set(failed)
