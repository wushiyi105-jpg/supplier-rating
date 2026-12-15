"""End-to-end flows: generation, storage, edits, confirmation, CLI and HTTP."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from supplier_rating.domain import engine
from supplier_rating.domain.engine import (
    ConfirmedVersionError,
    EditsRejected,
    GateFailure,
    ReportNotFound,
    TamperError,
)
from supplier_rating.domain.model import ModelConfig
from supplier_rating.domain.store import SheetStore
from supplier_rating.iface.cli import app
from tests import fixture_model

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples" / "supplier-rating-case.json"
EDITED_RISKS = [
    "资质补齐与复评存在时间差，暂停新单期间可能影响交付节奏（复评后更新）。",
    "价格类提醒依赖同规格基准价，基准价更新后需重新比对一次。",
]


@pytest.fixture()
def cli_env(
    served: fixture_model.StubModel, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Path]:
    db = Path(tempfile.mkdtemp(prefix="sr-cli-")) / "cli.sqlite3"
    monkeypatch.setenv("SUPPLIER_RATING_DB", str(db))
    monkeypatch.setenv("SUPPLIER_RATING_MODEL_BASE_URL", served.base_url)
    monkeypatch.setenv("SUPPLIER_RATING_MODEL_API_KEY", "synthetic-key")
    monkeypatch.setenv("SUPPLIER_RATING_MODEL_NAME", "synthetic-model")
    monkeypatch.setenv("SUPPLIER_RATING_MODEL_TIMEOUT", "10")
    for key in ("LLM_BASE_URL", "LLM_MODEL", "LLM_API_KEY", "LLM_TIMEOUT_SECONDS"):
        monkeypatch.setenv(key, "")
    monkeypatch.delenv("SUPPLIER_RATING_SYNTHETIC_EVIDENCE", raising=False)
    yield db


def test_run_report_stores_a_validated_scorecard(report: dict[str, Any]) -> None:
    assert report["status"] == "model_validated"
    assert report["marks"]["passed"] is True
    assert len(report["markdown"].encode("utf-8")) > 6000
    assert report["proof"] == hashlib.sha256(report["markdown"].encode("utf-8")).hexdigest()
    for heading in (
        "## 1. 复核结论",
        "## 2. 供应商与口径",
        "## 3. 四维评分明细",
        "## 4. 等级判定与一票否决",
        "## 5. 整改清单",
        "## 6. 复核意见（模型）",
        "## 7. 风险提示与门禁",
        "## 8. 来源与摘要",
    ):
        assert heading in report["markdown"]
    assert "SR-" in report["report_id"]
    assert report["item_count"] == 12
    assert report["blocking"] == 5


def test_gate_failure_is_stored_and_raised(
    case: dict[str, Any], facts: dict[str, Any], store: SheetStore
) -> None:
    broken = fixture_model.build_output(facts)
    broken["summary"] = "本轮复核完成。"
    with fixture_model.StubModel(broken) as stub:
        config = ModelConfig(stub.base_url, "synthetic-key", "synthetic-model", 10.0)
        with pytest.raises(GateFailure):
            engine.run_report(case, config=config, store=store)
    rows = store.list()
    assert rows and rows[0]["status"] == "gate_failed"
    assert rows[0]["marks"]["failed"]


def test_evidence_file_matches_selection(
    case: dict[str, Any], facts: dict[str, Any], store: SheetStore, tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = tmp_path / "evidence" / "synthetic-http-evidence.json"
    monkeypatch.setenv("SUPPLIER_RATING_SYNTHETIC_EVIDENCE", str(target))
    with fixture_model.StubModel(fixture_model.build_output(facts)) as stub:
        config = ModelConfig(stub.base_url, "synthetic-key", "synthetic-model", 10.0)
        record, _ = engine.run_report(case, config=config, store=store)
    payload = json.loads(target.read_text(encoding="utf-8"))
    assert payload["synthetic"] is True
    assert payload["http_requests"] == 1
    assert payload["gate_passed"] is True
    assert payload["gate_checks"] == 20
    assert payload["counts"]["items"] == 12
    assert payload["blocking_ids"] == facts["blocking_ids"]
    assert payload["selected_ids"] == [item["item_id"] for item in record["payload"]["findings"]]
    assert payload["totals"]["suppliers"] == 5
    assert payload["grades"]["SYN-SUP-02"] == "D"
    assert payload["report_id"] == record["report_id"]
    assert payload["sheet_bytes"] == len(record["markdown"].encode("utf-8"))


def test_edits_create_a_new_version(report: dict[str, Any], store: SheetStore) -> None:
    record = engine.apply_edits(
        report["report_id"],
        {"risks": EDITED_RISKS},
        store=store,
    )
    assert record["version"] == 2
    assert record["status"] == "edited"
    assert record["report_id"] != report["report_id"]
    assert record["marks"]["passed"] is True
    assert record["edits"][0]["keys"] == ["risks"]
    assert store.get(record["report_id"]) is not None


def test_edit_rejections(report: dict[str, Any], store: SheetStore) -> None:
    with pytest.raises(EditsRejected, match="unknown keys"):
        engine.apply_edits(report["report_id"], {"verdict": "x"}, store=store)
    with pytest.raises(EditsRejected, match="fails gates"):
        engine.apply_edits(report["report_id"], {"summary": "太短"}, store=store)
    with pytest.raises(ReportNotFound):
        engine.apply_edits("SR-MISSING", {"risks": []}, store=store)


def test_confirmed_sheet_is_locked(report: dict[str, Any], store: SheetStore) -> None:
    locked = engine.confirm_report(report["report_id"], store=store)
    assert locked["status"] == "confirmed"
    assert engine.confirm_report(report["report_id"], store=store)["status"] == "confirmed"
    with pytest.raises(ConfirmedVersionError):
        engine.apply_edits(report["report_id"], {"risks": []}, store=store)


def test_tampering_with_markdown_is_detected(report: dict[str, Any], store: SheetStore) -> None:
    with sqlite3.connect(store.path) as conn:
        conn.execute(
            "UPDATE supplier_sheets SET markdown = ? WHERE report_id = ?",
            (report["markdown"] + "补充", report["report_id"]),
        )
        conn.commit()
    with pytest.raises(TamperError):
        engine.confirm_report(report["report_id"], store=store)


def test_cli_end_to_end(cli_env: Path, tmp_path: Path) -> None:
    runner = CliRunner()
    draft_path = tmp_path / "draft.json"
    result = runner.invoke(app, ["intake", "--input", str(SAMPLE), "--out", str(draft_path)])
    assert result.exit_code == 0, result.output
    assert json.loads(draft_path.read_text(encoding="utf-8"))["status"] == "model_pending"

    result = runner.invoke(app, ["run", "--input", str(SAMPLE)])
    assert result.exit_code == 0, result.output
    assert "门禁 20 项" in result.output

    db = str(cli_env)
    store = SheetStore(db)
    rows = store.list()
    store.close()
    assert len(rows) == 1
    report_id = rows[0]["report_id"]

    result = runner.invoke(app, ["show", "--report-id", report_id])
    assert result.exit_code == 0
    assert "供应商证据评分卡" in result.output

    out = tmp_path / "sheet.md"
    result = runner.invoke(app, ["export", "--report-id", report_id, "--out", str(out)])
    assert result.exit_code == 0
    assert out.read_text(encoding="utf-8").startswith("# 供应商证据评分卡")

    patch = tmp_path / "patch.json"
    patch.write_text(json.dumps({"risks": EDITED_RISKS}), encoding="utf-8")
    result = runner.invoke(app, ["revise", "--report-id", report_id, "--patch", str(patch)])
    assert result.exit_code == 0, result.output
    assert "v2" in result.output

    result = runner.invoke(app, ["confirm", "--report-id", report_id])
    assert result.exit_code == 0, result.output

    result = runner.invoke(app, ["history"])
    assert result.exit_code == 0
    assert report_id in result.output

    result = runner.invoke(app, ["doctor"])
    assert result.exit_code == 0
    assert "version=0.3.3" in result.output


def test_cli_reports_missing_report(cli_env: Path) -> None:
    runner = CliRunner()
    result = runner.invoke(app, ["show", "--report-id", "SR-NOPE"])
    assert result.exit_code == 7


def test_cli_fails_without_model_config(cli_env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SUPPLIER_RATING_MODEL_BASE_URL")
    runner = CliRunner()
    result = runner.invoke(app, ["run", "--input", str(SAMPLE)])
    assert result.exit_code == 3
    assert "must be set" in result.output


def test_web_flow(client: Any) -> None:
    assert client.get("/healthz").json()["status"] == "ok"
    assert client.get("/sample").json()["case_id"] == "supplier-rating-synthetic-001"
    case = json.loads(SAMPLE.read_text(encoding="utf-8"))
    intake = client.post("/intake", json=case)
    assert intake.status_code == 200
    assert intake.json()["status"] == "model_pending"

    broken = json.loads(SAMPLE.read_text(encoding="utf-8"))
    broken["sources"] = []
    assert client.post("/intake", json=broken).status_code == 422

    created = client.post("/reports", json=case)
    assert created.status_code == 200, created.text
    report_id = created.json()["report_id"]
    assert created.json()["gate"] is True

    listing = client.get("/reports").json()
    assert listing["summary"]["sheets"] == 1
    assert listing["reports"][0]["suppliers"] == 5

    detail = client.get(f"/reports/{report_id}").json()
    assert detail["counts"]["items"] == 12
    assert detail["gate"]["passed"] is True

    page = client.get(f"/reports/{report_id}/page")
    assert page.status_code == 200
    assert "供应商证据评分卡" in page.text

    sheet = client.get(f"/reports/{report_id}/sheet")
    assert sheet.status_code == 200
    assert sheet.text.startswith("# 供应商证据评分卡")

    edited = client.post(
        f"/reports/{report_id}/edits",
        json={"risks": EDITED_RISKS},
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["version"] == 2

    confirmed = client.post(f"/reports/{report_id}/confirm")
    assert confirmed.status_code == 200
    assert confirmed.json()["status"] == "confirmed"

    assert client.get("/reports/SR-NOPE").status_code == 404
    assert client.post("/reports/SR-NOPE/confirm").status_code == 404
