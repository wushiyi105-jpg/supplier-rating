"""Generate a synthetic agent evidence file for CI artifacts."""

from __future__ import annotations

import json
import os
from pathlib import Path

from supplier_rating.domain.agent import run_agent_report
from supplier_rating.domain.facts import build_facts
from supplier_rating.domain.store import SheetStore
from tests.fixture_model import build_output

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    case = json.loads((ROOT / "examples" / "supplier-rating-case.json").read_text("utf-8"))
    facts = build_facts(case)
    supplier_id = facts["suppliers"][0]["supplier_id"]
    steps = [
        {"action": "tool", "tool": "supplier_overview", "args": {}, "reason": "先读总览"},
        {
            "action": "tool",
            "tool": "supplier_detail",
            "args": {"supplier_id": supplier_id},
            "reason": "核对首位供应商四维得分",
        },
        {"action": "final", "output": build_output(facts), "reason": "给出复核评级与整改项解释"},
    ]

    def decide(state: dict, trace: list[dict]) -> dict:
        return steps[len(trace)]

    os.environ.setdefault("SUPPLIER_RATING_DB", "build/agent-evidence.sqlite3")
    os.environ.setdefault("SUPPLIER_RATING_AGENT_EVIDENCE", "build/agent-evidence.json")
    store = SheetStore(ROOT / "build" / "agent-evidence.sqlite3")
    record = run_agent_report(case, decide=decide, store=store)
    print(record["report_id"], record["plan_sha256"], record["final_sha256"])


if __name__ == "__main__":
    main()


