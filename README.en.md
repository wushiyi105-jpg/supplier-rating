# 供应商评级

Four-dimension supplier evidence scorecard. This repository is an independent task tool for the
"manufacturing / supply chain" domain, not a generic chat wrapper.

## Stage

Stage B: weighted four-dimension scoring, a veto rule, runtime model selection, and 20 gates are
implemented. Code computes qualification (30), delivery (30), quality (25) and price (15) scores,
the total, the grade and any veto conclusion, and turns every loss into a candidate improvement
item. The runtime model picks the items to follow up this round and writes the attribution, action
and boundary note.

## Core model task

> 结合资质交付证据组织供应商复核评级及改进项

Formal artifact: 供应商证据评分卡 (supplier evidence scorecard)

The model performs selection, reasoning and wording. Weights, scores, ratios, grades, veto results
and loss amounts are computed by code first and cannot be rewritten by the model. Missing model
configuration, timeouts, invalid output, unknown item ids, or failed gates keep an explicit failure
state; they never fabricate success.

## Quick start

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
export SUPPLIER_RATING_MODEL_BASE_URL=http://127.0.0.1:8000/v1
export SUPPLIER_RATING_MODEL_API_KEY=synthetic-key
export SUPPLIER_RATING_MODEL_NAME=synthetic-model
supplier_rating run --input examples/supplier-rating-case.json
uvicorn supplier_rating.iface.web:app --reload
```

CLI: `intake`, `run`, `show`, `export`, `revise`, `confirm`, `history`, `doctor`.
Web: `/`, `/intake`, `POST /reports`, `GET /reports`, `/reports/{id}`, `/reports/{id}/page`,
`/reports/{id}/sheet`, `/reports/{id}/edits`, `/reports/{id}/confirm`, `/sample`, `/healthz`.

## Scoring

- Weights: qualification 30, delivery 30 (on-time rate and batch pass rate evenly), quality 25
  (defect-rate deduction plus 5 points per critical defect, floor 0), price 15 (0.5 point per 1%
  above benchmark, floor 0).
- Grades: A ≥97, B ≥85, C ≥70, D <70. A missing or expired required certificate is a veto and
  forces grade D regardless of the total.
- Thresholds: on-time 80% / 92%, pass rate 94% / 98%, defect rate 3% / 1.2%, price index 110% / 105%
  (blocking / watch), one critical defect blocks.

## Sample

`examples/supplier-rating-case.json` is synthetic: five suppliers, average 89.78, grades 2 A / 1 B /
0 C / 2 D, two vetoes, twelve improvement candidates (five blocking), total loss 50.15 points.

## Author

Genevieve Archer · GitHub @wushiyi105-jpg · JohnAbuhl@outlook.com
