"""Deterministic scoring tests: weights, grades, veto and improvement items."""
from __future__ import annotations

import copy
from typing import Any

import pytest

from supplier_rating.domain import spec
from supplier_rating.domain.facts import FactsError, build_facts


def _by_id(facts: dict[str, Any], supplier_id: str) -> dict[str, Any]:
    return next(item for item in facts["suppliers"] if item["supplier_id"] == supplier_id)


def test_supplier_scores_follow_the_four_dimension_weights(facts: dict[str, Any]) -> None:
    one = _by_id(facts, "SYN-SUP-01")
    assert one["total"] == pytest.approx(97.80, abs=0.005)
    assert one["grade"] == "A"
    assert one["scores"][spec.KIND_QUAL] == pytest.approx(30.0)
    assert one["scores"][spec.KIND_DELIV] == pytest.approx(28.20, abs=0.005)
    assert one["scores"][spec.KIND_QUALITY] == pytest.approx(24.75, abs=0.005)
    assert one["scores"][spec.KIND_PRICE] == pytest.approx(14.85, abs=0.005)

    two = _by_id(facts, "SYN-SUP-02")
    assert two["scores"][spec.KIND_DELIV] == pytest.approx(27.38, abs=0.005)
    assert two["scores"][spec.KIND_QUALITY] == pytest.approx(14.25, abs=0.005)

    five = _by_id(facts, "SYN-SUP-05")
    assert five["scores"][spec.KIND_QUALITY] == pytest.approx(19.00, abs=0.005)
    assert five["scores"][spec.KIND_PRICE] == pytest.approx(14.13, abs=0.005)


def test_veto_forces_grade_d_regardless_of_total(facts: dict[str, Any]) -> None:
    two = _by_id(facts, "SYN-SUP-02")
    five = _by_id(facts, "SYN-SUP-05")
    assert two["veto"] is True and two["grade"] == "D"
    assert five["veto"] is True and five["grade"] == "D"
    assert two["missing_required"] == ["IATF16949"]
    assert five["missing_required"] == ["ROHS"]
    assert _by_id(facts, "SYN-SUP-01")["veto"] is False


def test_totals_and_grade_distribution(facts: dict[str, Any]) -> None:
    assert facts["totals"]["suppliers"] == 5
    assert facts["totals"]["average"] == pytest.approx(89.78, abs=0.005)
    assert facts["totals"]["total_loss"] == pytest.approx(50.15, abs=0.01)
    assert facts["totals"]["veto"] == 2
    assert facts["counts"]["grade_a"] == 2
    assert facts["counts"]["grade_b"] == 1
    assert facts["counts"]["grade_c"] == 0
    assert facts["counts"]["grade_d"] == 2
    assert facts["anchors"]["distribution_text"] == "2 家战略、1 家合格、0 家观察、2 家淘汰"
    assert facts["verdict"] == "3 家合格续用、0 家限期整改、2 家暂停新单"


def test_items_are_blocking_first_then_loss_descending(facts: dict[str, Any]) -> None:
    items = facts["items"]
    assert facts["counts"]["items"] == 12
    assert facts["counts"]["blocking"] == 5
    assert facts["counts"]["watch"] == 7
    assert facts["item_ids"][:5] == facts["blocking_ids"] == [
        "QL-01",
        "QF-01",
        "QF-02",
        "QL-02",
        "PR-01",
    ]
    blocking = [item for item in items if item["blocking"]]
    watch = [item for item in items if not item["blocking"]]
    assert [item["impact"] for item in blocking] == sorted(
        (item["impact"] for item in blocking), reverse=True
    )
    assert [item["impact"] for item in watch] == sorted(
        (item["impact"] for item in watch), reverse=True
    )
    assert items[0]["kind"] == spec.KIND_QUALITY
    assert items[0]["supplier_id"] == "SYN-SUP-02"
    assert items[0]["share_text"] == "21.4%"
    for item in items:
        assert item["item_id"].startswith(spec.KIND_PREFIX[item["kind"]])
        assert item["impact"] >= spec.CANDIDATE_MIN_IMPACT
        assert item["evidence"]


def test_composition_parts_add_up_to_total_loss(facts: dict[str, Any]) -> None:
    parts = facts["composition"]
    assert [part["part_key"] for part in parts] == list(spec.PART_ORDER)
    assert sum(part["amount"] for part in parts) == pytest.approx(
        facts["totals"]["total_loss"], abs=0.01
    )
    assert parts[0]["label"] == "资质失分"
    assert parts[0]["score_text"] == "20.00 分"
    assert parts[1]["share_text"] == "22.9%"
    assert parts[2]["share_text"] == "34.4%"


def test_duplicate_supplier_id_is_rejected(case: dict[str, Any]) -> None:
    broken = copy.deepcopy(case)
    broken["facts"]["suppliers"][1]["supplier_id"] = "SYN-SUP-01"
    with pytest.raises(FactsError, match="duplicate supplier_id"):
        build_facts(broken)


def test_accepted_above_delivered_is_rejected(case: dict[str, Any]) -> None:
    broken = copy.deepcopy(case)
    deliveries = broken["facts"]["suppliers"][0]["deliveries"]
    for order in deliveries:
        order["accepted"] = order["delivered"]
    deliveries[0]["accepted"] = deliveries[0]["delivered"] + 1
    with pytest.raises(FactsError, match="accepted quantity"):
        build_facts(broken)


def test_supplier_without_required_qualification_is_rejected(case: dict[str, Any]) -> None:
    broken = copy.deepcopy(case)
    for cert in broken["facts"]["suppliers"][0]["qualifications"]:
        cert["required"] = False
    with pytest.raises(FactsError, match="at least one required qualification"):
        build_facts(broken)


def test_fewer_than_three_suppliers_is_rejected(case: dict[str, Any]) -> None:
    broken = copy.deepcopy(case)
    broken["facts"]["suppliers"] = broken["facts"]["suppliers"][:2]
    with pytest.raises(FactsError, match="at least 3 entries"):
        build_facts(broken)
