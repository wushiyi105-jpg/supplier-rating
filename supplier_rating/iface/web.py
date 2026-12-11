"""FastAPI entry point for supplier_rating."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.templating import Jinja2Templates

from supplier_rating import __version__
from supplier_rating.domain.engine import (
    CaseValidationError,
    ConfirmedVersionError,
    EditsRejected,
    FactsError,
    GateFailure,
    ReportNotFound,
    TamperError,
    apply_edits,
    build_draft,
    confirm_report,
    run_report,
)
from supplier_rating.domain.model import (
    ModelConfig,
    ModelConfigError,
    ModelHTTPError,
    ModelOutputError,
    ModelTimeout,
)
from supplier_rating.domain.store import SheetStore

app = FastAPI(title="供应商评级", version=__version__)
BASE = Path(__file__).resolve().parents[1]
templates = Jinja2Templates(directory=str(BASE / "templates"))
SAMPLE = BASE.parent / "examples" / "supplier-rating-case.json"


def _store() -> SheetStore:
    return SheetStore()


def _row(report_id: str) -> dict[str, Any]:
    row = _store().get(report_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"unknown report: {report_id}")
    return row


@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "title": "供应商评级",
            "difference": "供应商分级与整改",
            "model_task": "结合资质交付证据组织供应商复核评级及改进项",
            "artifact": "供应商证据评分卡",
            "stage": "B · 四维评分 + 模型取舍 + 20 项门禁",
            "summary": _store().summary(),
        },
    )


@app.post("/intake")
def intake(case: dict[str, Any]) -> dict[str, Any]:
    try:
        return build_draft(case)
    except CaseValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/reports")
def create_report(case: dict[str, Any]) -> dict[str, Any]:
    try:
        record, gate = run_report(case, config=ModelConfig.from_env(), store=_store())
    except ModelConfigError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ModelTimeout as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    except (ModelHTTPError, ModelOutputError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except FactsError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except GateFailure as exc:
        raise HTTPException(status_code=422, detail={"failed": exc.gate["failed"]}) from exc
    return {"report_id": record["report_id"], "gate": gate["passed"], "version": record["version"]}


@app.get("/reports")
def list_reports() -> dict[str, Any]:
    store = _store()
    rows = store.list()
    return {
        "summary": store.summary(),
        "reports": [
            {
                "report_id": row["report_id"],
                "version": row["version"],
                "status": row["status"],
                "suppliers": row["facts"]["counts"]["suppliers"],
                "items": row["item_count"],
                "blocking": row["blocking"],
            }
            for row in rows
        ],
    }


@app.get("/reports/{report_id}")
def get_report(report_id: str) -> dict[str, Any]:
    row = _row(report_id)
    return {
        "report_id": row["report_id"],
        "version": row["version"],
        "status": row["status"],
        "payload": row["payload"],
        "gate": row["marks"],
        "counts": row["facts"]["counts"],
        "anchors": row["facts"]["anchors"],
    }


@app.get("/reports/{report_id}/page", response_class=HTMLResponse)
def report_page(request: Request, report_id: str) -> HTMLResponse:
    row = _row(report_id)
    return templates.TemplateResponse(
        request=request,
        name="card.html",
        context={
            "title": row["title"],
            "report_id": row["report_id"],
            "version": row["version"],
            "status": row["status"],
            "markdown": row["markdown"],
            "gate_passed": row["marks"].get("passed", False),
            "counts": row["facts"]["counts"],
            "suppliers": row["facts"]["suppliers"],
        },
    )


@app.get("/reports/{report_id}/sheet", response_class=PlainTextResponse)
def report_sheet(report_id: str) -> str:
    return _row(report_id)["markdown"]


@app.post("/reports/{report_id}/edits")
def edit_report(report_id: str, patch: dict[str, Any]) -> dict[str, Any]:
    try:
        record = apply_edits(report_id, patch, store=_store())
    except ReportNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ConfirmedVersionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except EditsRejected as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"report_id": record["report_id"], "version": record["version"]}


@app.post("/reports/{report_id}/confirm")
def confirm(report_id: str) -> dict[str, Any]:
    try:
        record = confirm_report(report_id, store=_store())
    except ReportNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except TamperError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"report_id": record["report_id"], "status": record["status"]}


@app.get("/sample")
def sample() -> Any:
    if not SAMPLE.exists():
        raise HTTPException(status_code=404, detail="sample missing")
    return json.loads(SAMPLE.read_text(encoding="utf-8"))


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "version": __version__}
