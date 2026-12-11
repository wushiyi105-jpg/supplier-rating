"""Deterministic supplier scoring and improvement items."""
from __future__ import annotations

import re
from typing import Any

from supplier_rating.domain import spec

GRADE_ORDER = ("A", "B", "C", "D")


class FactsError(ValueError):
    """Raised when supplier facts cannot be turned into a scorecard."""


def _num(value: Any, field: str, *, minimum: float = 0.0) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise FactsError(f"{field} must be a number")
    number = float(value)
    if number < minimum:
        raise FactsError(f"{field} must be >= {minimum}")
    return number


def _int(value: Any, field: str, *, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise FactsError(f"{field} must be an integer")
    if value < minimum:
        raise FactsError(f"{field} must be >= {minimum}")
    return value


def _text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise FactsError(f"{field} must be a non-empty string")
    return value.strip()


def _obj(value: Any, field: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise FactsError(f"{field} must be an object")
    return value


def _pick(source: dict[str, Any], key: str, field: str) -> Any:
    if key not in source:
        raise FactsError(f"missing field: {field}.{key}")
    return source[key]


def _list(value: Any, field: str, *, minimum: int = 1) -> list[Any]:
    if not isinstance(value, list) or len(value) < minimum:
        raise FactsError(f"{field} must list at least {minimum} entries")
    return value


def _pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def _fmt(value: float) -> str:
    return f"{value:.2f}"


def _flag(kind: str, value: float) -> str | None:
    if kind == spec.KIND_QUAL:
        return "block" if value < 1.0 else None
    if kind == spec.KIND_DELIV:
        return None
    if kind == spec.KIND_QUALITY:
        return None
    if kind == spec.KIND_PRICE:
        return None
    return None


def _supplier(raw: Any, index: int) -> dict[str, Any]:
    supplier = _obj(raw, f"suppliers[{index}]")
    supplier_id = _text(_pick(supplier, "supplier_id", "supplier"), "supplier_id")
    name = _text(_pick(supplier, "name", "supplier"), f"{supplier_id}.name")
    region = _text(_pick(supplier, "region", "supplier"), f"{supplier_id}.region")
    tier_current = _text(
        _pick(supplier, "tier_current", "supplier"), f"{supplier_id}.tier_current"
    )
    qualifications = _list(
        _pick(supplier, "qualifications", "supplier"), f"{supplier_id}.qualifications"
    )
    required_total = 0
    required_ok = 0
    missing: list[str] = []
    for q_index, item in enumerate(qualifications):
        cert = _obj(item, f"{supplier_id}.qualifications[{q_index}]")
        code = _text(_pick(cert, "code", "cert"), f"{supplier_id}.cert.code")
        _text(_pick(cert, "name", "cert"), f"{supplier_id}.{code}.name")
        required = cert.get("required", True)
        if not isinstance(required, bool):
            raise FactsError(f"{supplier_id}.{code}.required must be a boolean")
        valid = cert.get("valid")
        if not isinstance(valid, bool):
            raise FactsError(f"{supplier_id}.{code}.valid must be a boolean")
        if required:
            required_total += 1
            if valid:
                required_ok += 1
            else:
                missing.append(code)
    if required_total == 0:
        raise FactsError(f"{supplier_id} must declare at least one required qualification")

    deliveries = _list(_pick(supplier, "deliveries", "supplier"), f"{supplier_id}.deliveries")
    orders = 0
    on_time_orders = 0
    delivered = 0
    accepted = 0
    for d_index, item in enumerate(deliveries):
        order = _obj(item, f"{supplier_id}.deliveries[{d_index}]")
        _text(_pick(order, "order_id", "order"), f"{supplier_id}.order.order_id")
        on_time = order.get("on_time")
        if not isinstance(on_time, bool):
            raise FactsError(f"{supplier_id}.order.on_time must be a boolean")
        orders += 1
        on_time_orders += 1 if on_time else 0
        delivered += _int(
            _pick(order, "delivered", "order"), f"{supplier_id}.order.delivered", minimum=1
        )
        accepted += _int(
            _pick(order, "accepted", "order"), f"{supplier_id}.order.accepted"
        )
    if accepted > delivered:
        raise FactsError(f"{supplier_id} accepted quantity exceeds delivered quantity")

    quality = _list(_pick(supplier, "quality", "supplier"), f"{supplier_id}.quality")
    inspected = 0
    defects = 0
    critical = 0
    for q_index, item in enumerate(quality):
        batch = _obj(item, f"{supplier_id}.quality[{q_index}]")
        _text(_pick(batch, "batch_id", "batch"), f"{supplier_id}.batch.batch_id")
        inspected += _int(
            _pick(batch, "inspected", "batch"), f"{supplier_id}.batch.inspected", minimum=1
        )
        defects += _int(_pick(batch, "defects", "batch"), f"{supplier_id}.batch.defects")
        critical += _int(
            batch.get("critical", 0), f"{supplier_id}.batch.critical"
        )
    if defects > inspected:
        raise FactsError(f"{supplier_id} defects exceed inspected quantity")

    price = _obj(_pick(supplier, "price", "supplier"), f"{supplier_id}.price")
    quote = _num(_pick(price, "quote", "price"), f"{supplier_id}.price.quote", minimum=0.0001)
    benchmark = _num(
        _pick(price, "benchmark", "price"), f"{supplier_id}.price.benchmark", minimum=0.0001
    )
    currency = _text(price.get("currency", "CNY"), f"{supplier_id}.price.currency")

    on_time_rate = on_time_orders / orders
    pass_rate = accepted / delivered
    defect_rate = defects / inspected
    price_index = quote / benchmark
    score_qual = spec.WEIGHTS[spec.KIND_QUAL] * required_ok / required_total
    score_deliv = (
        on_time_rate * spec.WEIGHTS[spec.KIND_DELIV] * 0.5
        + pass_rate * spec.WEIGHTS[spec.KIND_DELIV] * 0.5
    )
    score_quality = max(
        0.0,
        (1 - defect_rate) * spec.WEIGHTS[spec.KIND_QUALITY]
        - critical * spec.CRITICAL_PENALTY,
    )
    score_price = max(
        0.0,
        spec.WEIGHTS[spec.KIND_PRICE] * (1 - max(0.0, price_index - 1.0) * 50 / 100),
    )
    scores = {
        spec.KIND_QUAL: score_qual,
        spec.KIND_DELIV: score_deliv,
        spec.KIND_QUALITY: score_quality,
        spec.KIND_PRICE: score_price,
    }
    total = sum(scores.values())
    veto = required_ok < required_total
    if veto:
        grade = "D"
    else:
        grade = "D"
        for letter in ("A", "B", "C"):
            if total >= spec.GRADE_CUTS[letter]:
                grade = letter
                break
    return {
        "supplier_id": supplier_id,
        "name": name,
        "region": region,
        "tier_current": tier_current,
        "required_total": required_total,
        "required_ok": required_ok,
        "missing_required": missing,
        "orders": orders,
        "on_time_orders": on_time_orders,
        "on_time_rate": on_time_rate,
        "delivered": delivered,
        "accepted": accepted,
        "pass_rate": pass_rate,
        "inspected": inspected,
        "defects": defects,
        "defect_rate": defect_rate,
        "critical": critical,
        "quote": quote,
        "benchmark": benchmark,
        "price_index": price_index,
        "currency": currency,
        "scores": scores,
        "total": total,
        "veto": veto,
        "grade": grade,
        "verdict": spec.GRADE_VERDICTS[grade],
        "tier": spec.GRADE_TIERS[grade],
    }


def _flags(supplier: dict[str, Any]) -> dict[str, dict[str, Any]]:
    flags: dict[str, dict[str, Any]] = {}
    if supplier["veto"]:
        flags[spec.KIND_QUAL] = {
            "level": "block",
            "value": supplier["required_ok"] / supplier["required_total"],
        }
    on_time_block, on_time_watch = spec.ON_TIME_RULE
    if supplier["on_time_rate"] < on_time_block:
        flags[spec.KIND_DELIV] = {"level": "block", "value": supplier["on_time_rate"]}
    elif supplier["on_time_rate"] < on_time_watch:
        flags[spec.KIND_DELIV] = {"level": "watch", "value": supplier["on_time_rate"]}
    pass_block, pass_watch = spec.PASS_RATE_RULE
    if supplier["pass_rate"] < pass_block:
        flags[spec.KIND_DELIV] = {"level": "block", "value": supplier["pass_rate"]}
    elif supplier["pass_rate"] < pass_watch and spec.KIND_DELIV not in flags:
        flags[spec.KIND_DELIV] = {"level": "watch", "value": supplier["pass_rate"]}

    defect_block, defect_watch = spec.DEFECT_RATE_RULE
    quality_level = None
    if supplier["critical"] >= spec.CRITICAL_DEFECT_BLOCK:
        quality_level = "block"
    elif supplier["defect_rate"] >= defect_block:
        quality_level = "block"
    elif supplier["defect_rate"] >= defect_watch:
        quality_level = "watch"
    if quality_level:
        flags[spec.KIND_QUALITY] = {"level": quality_level, "value": supplier["defect_rate"]}

    price_block, price_watch = spec.PRICE_INDEX_RULE
    if supplier["price_index"] >= price_block:
        flags[spec.KIND_PRICE] = {"level": "block", "value": supplier["price_index"]}
    elif supplier["price_index"] >= price_watch:
        flags[spec.KIND_PRICE] = {"level": "watch", "value": supplier["price_index"]}
    return flags


def _score_text(supplier: dict[str, Any], kind: str) -> str:
    weight = spec.WEIGHTS[kind]
    return f"{_fmt(supplier['scores'][kind])}/{weight:.0f} 分"


def _metric_text(supplier: dict[str, Any], kind: str) -> str:
    if kind == spec.KIND_QUAL:
        return f"必备资质 {supplier['required_ok']}/{supplier['required_total']}"
    if kind == spec.KIND_DELIV:
        return (
            f"准时率 {_pct(supplier['on_time_rate'])} / "
            f"合格率 {_pct(supplier['pass_rate'])}"
        )
    if kind == spec.KIND_QUALITY:
        return (
            f"不良率 {_pct(supplier['defect_rate'])} / "
            f"重大缺陷 {supplier['critical']} 次"
        )
    return f"价格指数 {supplier['price_index'] * 100:.1f}"


def _value_text(supplier: dict[str, Any], kind: str) -> str:
    score_text = _score_text(supplier, kind)
    if kind == spec.KIND_QUAL:
        return (
            f"资质 {score_text}，必备资质 "
            f"{supplier['required_ok']}/{supplier['required_total']} 有效"
        )
    if kind == spec.KIND_DELIV:
        return (
            f"交付 {score_text}，准时率 {_pct(supplier['on_time_rate'])} "
            f"合格率 {_pct(supplier['pass_rate'])}"
        )
    if kind == spec.KIND_QUALITY:
        return (
            f"质量 {score_text}，不良率 {_pct(supplier['defect_rate'])} "
            f"重大缺陷 {supplier['critical']} 次"
        )
    return f"价格 {score_text}，价格指数 {supplier['price_index'] * 100:.1f}"


def _line(supplier: dict[str, Any]) -> str:
    return (
        f"{supplier['supplier_id']} {supplier['name']} 资质 "
        f"{supplier['required_ok']}/{supplier['required_total']} 有效 交付 "
        f"{supplier['on_time_orders']}/{supplier['orders']} 准时 合格 "
        f"{supplier['accepted']}/{supplier['delivered']} 质量 不良 "
        f"{supplier['defects']}/{supplier['inspected']} 重大 {supplier['critical']} 次 报价 "
        f"{_fmt(supplier['quote'])} 基准 {_fmt(supplier['benchmark'])}"
    )


def build_facts(case: dict[str, Any]) -> dict[str, Any]:
    facts = _obj(_pick(case, "facts", "facts"), "facts")
    buyer = _obj(_pick(facts, "buyer", "facts"), "buyer")
    policy = _obj(_pick(facts, "policy", "facts"), "policy")
    as_of = _text(facts.get("as_of", ""), "facts.as_of")
    synthetic = bool(facts.get("synthetic", False))
    company = _text(_pick(buyer, "company", "buyer"), "company")
    category = _text(_pick(buyer, "category", "buyer"), "category")
    policy_version = _text(_pick(policy, "version", "policy"), "policy.version")
    period = _text(_pick(policy, "period", "policy"), "policy.period")

    raw_suppliers = _list(_pick(facts, "suppliers", "facts"), "facts.suppliers", minimum=3)
    suppliers: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, item in enumerate(raw_suppliers):
        supplier = _supplier(item, index)
        if supplier["supplier_id"] in seen:
            raise FactsError(f"duplicate supplier_id: {supplier['supplier_id']}")
        seen.add(supplier["supplier_id"])
        suppliers.append(supplier)

    trace_parts = [
        f"{company} {category} 供应商复核 {policy_version} 评价期 {period} "
        f"{as_of} 供应商 {len(suppliers)} 家",
        f"评分权重 资质 {spec.WEIGHTS[spec.KIND_QUAL]:.0f} 交付 "
        f"{spec.WEIGHTS[spec.KIND_DELIV]:.0f} 质量 {spec.WEIGHTS[spec.KIND_QUALITY]:.0f} "
        f"价格 {spec.WEIGHTS[spec.KIND_PRICE]:.0f} 满分 100",
    ]
    for supplier in suppliers:
        trace_parts.append(_line(supplier))
        trace_parts.append(
            f"{supplier['supplier_id']} 总分 {_fmt(supplier['total'])} 等级 "
            f"{supplier['grade']} 资质 {_fmt(supplier['scores'][spec.KIND_QUAL])} "
            f"交付 {_fmt(supplier['scores'][spec.KIND_DELIV])} 质量 "
            f"{_fmt(supplier['scores'][spec.KIND_QUALITY])} 价格 "
            f"{_fmt(supplier['scores'][spec.KIND_PRICE])}"
        )
    for rule in spec.RULES:
        trace_parts.append(f"{rule['code']} {rule['text']}")
    trace_text = "\n".join(trace_parts)

    impacts: list[dict[str, Any]] = []
    for supplier in suppliers:
        flags = _flags(supplier)
        for kind in spec.ITEM_KINDS:
            if kind not in flags:
                continue
            impact = spec.WEIGHTS[kind] - supplier["scores"][kind]
            if impact < spec.CANDIDATE_MIN_IMPACT:
                continue
            impacts.append(
                {
                    "supplier": supplier,
                    "kind": kind,
                    "level": flags[kind]["level"],
                    "impact": impact,
                }
            )
    total_loss = sum(entry["impact"] for entry in impacts) or 1.0

    items: list[dict[str, Any]] = []
    for entry in impacts:
        supplier = entry["supplier"]
        kind = entry["kind"]
        impact = entry["impact"]
        level = entry["level"]
        value_text = _value_text(supplier, kind)
        if not spec.LIMITS["value_text"][0] <= len(value_text) <= spec.LIMITS["value_text"][1]:
            raise FactsError(
                f"{supplier['supplier_id']} {kind} value_text length {len(value_text)} "
                "out of limits"
            )
        items.append(
            {
                "kind": kind,
                "label": spec.KIND_LABELS[kind],
                "reason_code": spec.REASON_CODES[kind],
                "reason_label": spec.REASON_LABELS[spec.REASON_CODES[kind]],
                "rule_code": spec.RULE_BY_KIND[kind],
                "supplier_id": supplier["supplier_id"],
                "supplier_name": supplier["name"],
                "grade": supplier["grade"],
                "veto": supplier["veto"],
                "blocking": level == "block",
                "score": supplier["scores"][kind],
                "weight": spec.WEIGHTS[kind],
                "impact": impact,
                "share": impact / total_loss,
                "score_text": _score_text(supplier, kind),
                "share_text": _pct(impact / total_loss),
                "value_text": value_text,
                "metric_text": _metric_text(supplier, kind),
                "anchors": [
                    _score_text(supplier, kind),
                    _pct(impact / total_loss),
                    _metric_text(supplier, kind),
                ],
                "evidence": _line(supplier),
                "numbers": {
                    "score": supplier["scores"][kind],
                    "impact": impact,
                    "total": supplier["total"],
                    "on_time_rate": supplier["on_time_rate"],
                    "pass_rate": supplier["pass_rate"],
                    "defect_rate": supplier["defect_rate"],
                    "critical": float(supplier["critical"]),
                    "price_index": supplier["price_index"],
                    "required_ok": float(supplier["required_ok"]),
                    "required_total": float(supplier["required_total"]),
                },
            }
        )
    items.sort(
        key=lambda item: (
            0 if item["blocking"] else 1,
            -item["impact"],
            item["supplier_id"],
            spec.ITEM_KINDS.index(item["kind"]),
        )
    )
    counters = {kind: 0 for kind in spec.ITEM_KINDS}
    for item in items:
        counters[item["kind"]] += 1
        item["item_id"] = f"{spec.KIND_PREFIX[item['kind']]}-{counters[item['kind']]:02d}"

    blocking = sum(1 for item in items if item["blocking"])
    parts = []
    for part_key in spec.PART_ORDER:
        kind = spec.KIND_OF_PART[part_key]
        amount = sum(item["impact"] for item in items if item["kind"] == kind)
        parts.append(
            {
                "part_key": part_key,
                "label": spec.PART_LABELS[part_key],
                "amount": amount,
                "score_text": f"{_fmt(amount)} 分",
                "share": amount / total_loss,
                "share_text": _pct(amount / total_loss),
                "formula": spec.REASON_LABELS[spec.REASON_CODES[kind]],
            }
        )
    part_sum = sum(part["amount"] for part in parts)
    if abs(part_sum - sum(item["impact"] for item in items)) > 0.01:
        raise FactsError("composition parts do not add up to the total loss")

    grade_counts = {letter: 0 for letter in spec.GRADES}
    for supplier in suppliers:
        grade_counts[supplier["grade"]] += 1
    veto_suppliers = [supplier for supplier in suppliers if supplier["veto"]]
    average = sum(supplier["total"] for supplier in suppliers) / len(suppliers)
    distribution = "、".join(
        f"{grade_counts[letter]} 家{spec.GRADE_TIERS[letter]}" for letter in spec.GRADES
    )
    verdict = (
        f"{grade_counts['A'] + grade_counts['B']} 家合格续用、"
        f"{grade_counts['C']} 家限期整改、{grade_counts['D']} 家暂停新单"
    )

    counts = {
        "suppliers": len(suppliers),
        "candidates": len(items),
        "items": len(items),
        "blocking": blocking,
        "watch": len(items) - blocking,
        "qual": sum(1 for item in items if item["kind"] == spec.KIND_QUAL),
        "deliv": sum(1 for item in items if item["kind"] == spec.KIND_DELIV),
        "quality": sum(1 for item in items if item["kind"] == spec.KIND_QUALITY),
        "price": sum(1 for item in items if item["kind"] == spec.KIND_PRICE),
        "parts": len(parts),
        "rules": len(spec.RULES),
        "veto": len(veto_suppliers),
        "grade_a": grade_counts["A"],
        "grade_b": grade_counts["B"],
        "grade_c": grade_counts["C"],
        "grade_d": grade_counts["D"],
    }

    busy = {
        "as_of": as_of,
        "synthetic": synthetic,
        "buyer": {"company": company, "category": category},
        "policy": {"version": policy_version, "period": period},
        "suppliers": [
            {
                "supplier_id": supplier["supplier_id"],
                "name": supplier["name"],
                "region": supplier["region"],
                "tier_current": supplier["tier_current"],
                "required_ok": supplier["required_ok"],
                "required_total": supplier["required_total"],
                "missing_required": supplier["missing_required"],
                "orders": supplier["orders"],
                "on_time_orders": supplier["on_time_orders"],
                "on_time_rate": supplier["on_time_rate"],
                "delivered": supplier["delivered"],
                "accepted": supplier["accepted"],
                "pass_rate": supplier["pass_rate"],
                "inspected": supplier["inspected"],
                "defects": supplier["defects"],
                "defect_rate": supplier["defect_rate"],
                "critical": supplier["critical"],
                "quote": supplier["quote"],
                "benchmark": supplier["benchmark"],
                "price_index": supplier["price_index"],
                "scores": supplier["scores"],
                "total": supplier["total"],
                "veto": supplier["veto"],
                "grade": supplier["grade"],
                "tier": supplier["tier"],
                "verdict": supplier["verdict"],
                "line": _line(supplier),
            }
            for supplier in suppliers
        ],
        "items": items,
        "item_ids": [item["item_id"] for item in items],
        "blocking_ids": [item["item_id"] for item in items if item["blocking"]],
        "composition": parts,
        "totals": {
            "suppliers": len(suppliers),
            "average": average,
            "total_loss": sum(item["impact"] for item in items),
            "veto": len(veto_suppliers),
            "grade_a": grade_counts["A"],
            "grade_b": grade_counts["B"],
            "grade_c": grade_counts["C"],
            "grade_d": grade_counts["D"],
        },
        "anchors": {
            "suppliers_text": f"{len(suppliers)} 家",
            "strategic_text": f"{grade_counts['A']} 家",
            "veto_text": f"{len(veto_suppliers)} 家",
            "average_text": f"{_fmt(average)} 分",
            "items_text": f"{len(items)} 条",
            "blocking_text": f"{blocking} 条",
            "distribution_text": distribution,
            "policy_version": policy_version,
            "period": period,
            "verdict": verdict,
        },
        "counts": counts,
        "verdict": verdict,
        "trace_text": trace_text,
    }

    numbers: set[float] = set()
    _collect_numbers(busy, numbers)
    busy["allowed_numbers"] = sorted(numbers)
    return busy


def _collect_numbers(value: Any, out: set[float]) -> None:
    if isinstance(value, bool) or value is None:
        return
    if isinstance(value, (int, float)):
        out.add(round(float(value), 4))
        return
    if isinstance(value, str):
        for token in re.findall(r"\d+(?:\.\d+)?", value):
            out.add(round(float(token), 4))
        return
    if isinstance(value, dict):
        for item in value.values():
            _collect_numbers(item, out)
        return
    if isinstance(value, (list, tuple)):
        for item in value:
            _collect_numbers(item, out)


__all__ = ["FactsError", "build_facts"]
