"""Read-only evidence tools for supplier-rating."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from typing import Any

TOOL_VERSION = "1.0"
TOOL_STEP_LIMIT = 5


class ToolError(ValueError):
    """Unknown tool, bad arguments or unavailable object."""


class ToolNotFoundError(ToolError):
    """The requested tool is not registered."""


class ToolArgumentError(ToolError):
    """Arguments do not match the tool contract."""


def _sha(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _str(args: dict[str, Any], key: str) -> str:
    value = args.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ToolArgumentError(f"argument {key} must be a non-empty string")
    return value.strip()


def _only(args: dict[str, Any], keys: tuple[str, ...]) -> None:
    extra = [key for key in args if key not in keys]
    if extra:
        raise ToolArgumentError(f"unexpected arguments: {sorted(extra)}")


class ToolRegistry:
    """Deterministic read-only view over the recomputed supplier scorecard."""

    def __init__(self, facts: dict[str, Any], source_refs: list[dict[str, Any]]) -> None:
        self.facts = facts
        self.source_refs = source_refs
        self._suppliers = {row["supplier_id"]: row for row in facts["suppliers"]}
        self._items = {row["item_id"]: row for row in facts["items"]}
        self._parts = {row["part_key"]: row for row in facts["composition"]}
        self._tools: dict[str, tuple[str, Callable[[dict[str, Any]], dict[str, Any]]]] = {
            "supplier_overview": (
                "总览：买方品类、评分政策、家数、等级分布、结论与整改编号",
                self._overview,
            ),
            "supplier_detail": (
                "按供应商编号读取四维得分、总分、等级、指标与档案行",
                self._supplier,
            ),
            "item_detail": ("按整改条目编号读取类别、证据、锚点、规则与数字", self._item),
            "composition_detail": ("按构成键读取四类失分金额、占比与算式", self._part),
            "qualification_detail": ("按供应商读取必备资质完备情况与缺失证书", self._qualification),
            "delivery_detail": ("按供应商读取订单准时率、批次合格率与交付数量", self._delivery),
            "source_lookup": ("按 S 序号读取来源名称与版本", self._source),
        }

    def describe(self) -> list[dict[str, Any]]:
        return [
            {"name": name, "description": desc} for name, (desc, _) in sorted(self._tools.items())
        ]

    def call(self, name: Any, args: Any) -> dict[str, Any]:
        if not isinstance(name, str) or name not in self._tools:
            raise ToolNotFoundError(f"unknown tool: {name!r}")
        if not isinstance(args, dict):
            raise ToolArgumentError("arguments must be an object")
        _, handler = self._tools[name]
        observation = handler(args)
        return {
            "tool": name,
            "args": args,
            "observation": observation,
            "observation_sha256": _sha(observation),
        }

    def _overview(self, args: dict[str, Any]) -> dict[str, Any]:
        _only(args, ())
        facts = self.facts
        return {
            "as_of": facts["as_of"],
            "buyer": dict(facts["buyer"]),
            "policy": dict(facts["policy"]),
            "counts": dict(facts["counts"]),
            "totals": dict(facts["totals"]),
            "verdict": facts["verdict"],
            "anchors": dict(facts["anchors"]),
            "item_ids": list(facts["item_ids"]),
            "blocking_ids": list(facts["blocking_ids"]),
        }

    def _supplier_row(self, args: dict[str, Any]) -> dict[str, Any]:
        supplier_id = _str(args, "supplier_id")
        _only(args, ("supplier_id",))
        row = self._suppliers.get(supplier_id)
        if row is None:
            raise ToolArgumentError(f"unknown supplier_id: {supplier_id}")
        return row

    def _supplier(self, args: dict[str, Any]) -> dict[str, Any]:
        return dict(self._supplier_row(args))

    def _item(self, args: dict[str, Any]) -> dict[str, Any]:
        item_id = _str(args, "item_id")
        _only(args, ("item_id",))
        row = self._items.get(item_id)
        if row is None:
            raise ToolArgumentError(f"unknown item_id: {item_id}")
        return dict(row)

    def _part(self, args: dict[str, Any]) -> dict[str, Any]:
        part_key = _str(args, "part_key")
        _only(args, ("part_key",))
        row = self._parts.get(part_key)
        if row is None:
            raise ToolArgumentError(f"unknown part_key: {part_key}")
        return dict(row)

    def _qualification(self, args: dict[str, Any]) -> dict[str, Any]:
        row = self._supplier_row(args)
        return {
            "supplier_id": row["supplier_id"],
            "name": row["name"],
            "required_total": row["required_total"],
            "required_ok": row["required_ok"],
            "missing_required": list(row["missing_required"]),
            "veto": row["veto"],
            "grade": row["grade"],
            "score": row["scores"]["QUAL"],
            "line": row["line"],
        }

    def _delivery(self, args: dict[str, Any]) -> dict[str, Any]:
        row = self._supplier_row(args)
        return {
            "supplier_id": row["supplier_id"],
            "name": row["name"],
            "orders": row["orders"],
            "on_time_orders": row["on_time_orders"],
            "on_time_rate": row["on_time_rate"],
            "delivered": row["delivered"],
            "accepted": row["accepted"],
            "pass_rate": row["pass_rate"],
            "score": row["scores"]["DELIV"],
            "line": row["line"],
        }

    def _source(self, args: dict[str, Any]) -> dict[str, Any]:
        source_id = _str(args, "source_id")
        _only(args, ("source_id",))
        if not source_id.startswith("S") or not source_id[1:].isdigit():
            raise ToolArgumentError("source_id must look like S1")
        position = int(source_id[1:]) - 1
        if position < 0 or position >= len(self.source_refs):
            raise ToolArgumentError(f"unknown source: {source_id}")
        return {"source_id": source_id, **self.source_refs[position]}


__all__ = [
    "TOOL_STEP_LIMIT",
    "TOOL_VERSION",
    "ToolArgumentError",
    "ToolError",
    "ToolNotFoundError",
    "ToolRegistry",
]
