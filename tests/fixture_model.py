"""Deterministic stand-in for the runtime model, shared by tests and smoke scripts."""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from supplier_rating.domain import spec


def pick_ids(facts: dict[str, Any]) -> list[str]:
    ids: list[str] = list(facts["blocking_ids"])
    for item in facts["items"]:
        if len(ids) >= 5:
            break
        if item["item_id"] not in ids:
            ids.append(item["item_id"])
    if len(ids) < spec.SELECT_MIN:
        for item in facts["items"]:
            if item["item_id"] not in ids:
                ids.append(item["item_id"])
            if len(ids) >= spec.SELECT_MIN:
                break
    return ids[: spec.SELECT_MAX]


def _attribution(item: dict[str, Any]) -> str:
    return (
        f"{item['supplier_id']} {item['label']}{item['score_text']}，"
        f"失分占比{item['share_text']}，{item['metric_text']}，"
        "低于复核口径要求，本轮列为优先跟进项。"
    )


def _action(item: dict[str, Any]) -> str:
    return (
        f"约谈{item['supplier_name']}质量与采购对接人，要求 30 天内提交整改计划，"
        f"复核 {item['item_id']} 对应指标"
    )


def _note(item: dict[str, Any]) -> str:
    return (
        f"{item['item_id']} 的判断边界以采购档案、质检记录与交付对账为准，"
        "须向质量工程师和采购经理分别核实。"
    )


def _explanation(facts: dict[str, Any], part: dict[str, Any]) -> str:
    kind = spec.KIND_OF_PART[part["part_key"]]
    owners = [
        item["supplier_name"] for item in facts["items"] if item["kind"] == kind
    ]
    names = "、".join(dict.fromkeys(owners)) or "本类无条目"
    return (
        f"{part['label']}共{part['score_text']}，主要来自{names}；"
        "建议逐条核对交付与质检记录，用约谈和抽检把该项失分压回约定区间。"
    )


def _summary(facts: dict[str, Any]) -> str:
    anchors = facts["anchors"]
    head = (
        f"本轮复核覆盖供应商 {anchors['suppliers_text']}，其中战略 {anchors['strategic_text']}、"
        f"一票否决 {anchors['veto_text']}，平均分 {anchors['average_text']}；"
        f"程序整理整改 {anchors['items_text']}，其中阻断 {anchors['blocking_text']}，"
        f"等级分布为 {anchors['distribution_text']}。"
    )
    body = (
        "复核结论以程序算出的四维得分为准，模型只负责取舍跟进顺序与整改动作；"
        "资质类阻断须先补齐证照再谈份额，交付与质量类提醒按批次对账推进，"
        "价格类提醒结合同规格基准价复核。跟进过程不改分数、等级与一票否决结论。"
    )
    text = head + body
    tail = "本轮意见只用于采购复核与整改跟进，不构成续签、中标或索赔结论。"
    while len(text) < spec.LIMITS["summary"][0] + 10:
        text += tail
    return text


def build_output(facts: dict[str, Any]) -> dict[str, Any]:
    by_id = {item["item_id"]: item for item in facts["items"]}
    findings = [
        {
            "item_id": item_id,
            "reason_code": by_id[item_id]["reason_code"],
            "attribution": _attribution(by_id[item_id]),
            "value_text": by_id[item_id]["value_text"],
            "action": _action(by_id[item_id]),
            "evidence": by_id[item_id]["evidence"],
            "note": _note(by_id[item_id]),
        }
        for item_id in pick_ids(facts)
    ]
    composition = [
        {
            "part_key": part["part_key"],
            "label": part["label"],
            "explanation": _explanation(facts, part),
            "score_text": part["score_text"],
        }
        for part in facts["composition"]
    ]
    checks = [
        "阻断条目已全部纳入跟进清单，顺序按失分从大到小排列。",
        "整改动作均写明对接人与完成时限，便于采购复核时逐条对账。",
    ]
    risks = [
        "资质补齐与复评存在时间差，暂停新单期间可能影响交付节奏。",
        "价格类提醒依赖同规格基准价，基准价更新后需重新比对一次。",
    ]
    return {
        "summary": _summary(facts),
        "findings": findings,
        "composition": composition,
        "checks": checks,
        "risks": risks,
    }


def envelope(output: dict[str, Any] | str) -> dict[str, Any]:
    content = output if isinstance(output, str) else json.dumps(output, ensure_ascii=False)
    return {
        "id": "chatcmpl-synthetic",
        "choices": [{"index": 0, "message": {"role": "assistant", "content": content}}],
    }


class _Handler(BaseHTTPRequestHandler):
    output: dict[str, Any] = {}
    queue: list[str] = []
    calls: list[dict[str, Any]] = []

    def do_POST(self) -> None:  # noqa: N802 - http.server API
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode("utf-8"))
        type(self).calls.append(body)
        if type(self).queue:
            content = type(self).queue.pop(0)
        else:
            content = json.dumps(type(self).output, ensure_ascii=False)
        payload = json.dumps(envelope(content), ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


class StubModel:
    """Local OpenAI-compatible endpoint returning one canned scorecard."""

    def __init__(self, output: dict[str, Any]) -> None:
        self.output = output
        self.queue: list[str] = []
        self.calls: list[dict[str, Any]] = []
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    def __enter__(self) -> StubModel:
        handler = type(
            "Handler",
            (_Handler,),
            {"output": self.output, "queue": self.queue, "calls": self.calls},
        )
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc: Any) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)

    @property
    def base_url(self) -> str:
        assert self._server is not None
        host, port = self._server.server_address[:2]
        return f"http://{host}:{port}/v1"
