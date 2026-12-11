# 供应商评级

采购与供应商管理。本仓从「制造/供应链」场景的独立任务出发，不做通用聊天壳。

## 当前阶段

阶段 B：四维加权评分 + 一票否决 + 运行时模型取舍 + 20 项门禁已实现。
程序按「资质 30 / 交付 30 / 质量 25 / 价格 15」算出每家供应商的四维得分、总分、等级与
一票否决结论，并把每一处失分整理成候选整改条目；运行时模型负责从中挑出本轮真正要盯的
几条，写清失分归因、整改动作与判断边界。

## 核心模型任务

> 结合资质交付证据组织供应商复核评级及改进项

正式产物：供应商证据评分卡

模型负责取舍、归因与文案；权重、得分、比率、等级、一票否决、失分金额与占比全部由程序
先算，模型不得改写。无模型、超时、非法输出、未知条目或门禁不通过时显式失败并保留输入，
不伪造成功。

## 硬事实与来源

资质/交付/质量/价格 四维规则打分。样例为合成数据，只用于门禁与合成 HTTP 验证，
不代表真实供应商或实时报价；正式使用须标注评价期、评分政策版本、品类与币种。

## 快速开始

```bash
python -m venv .venv
. .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
export SUPPLIER_RATING_MODEL_BASE_URL=http://127.0.0.1:8000/v1
export SUPPLIER_RATING_MODEL_API_KEY=synthetic-key
export SUPPLIER_RATING_MODEL_NAME=synthetic-model
supplier_rating run --input examples/supplier-rating-case.json
uvicorn supplier_rating.iface.web:app --reload
```

- CLI 8 命令：`intake`、`run`、`show`、`export`、`revise`、`confirm`、`history`、`doctor`。
- Web 11 端点：`/`、`/intake`、`POST /reports`、`GET /reports`、`/reports/{id}`、
  `/reports/{id}/page`、`/reports/{id}/sheet`、`/reports/{id}/edits`、
  `/reports/{id}/confirm`、`/sample`、`/healthz`。
- 结果落 SQLite（默认 `build/supplier-rating.sqlite3`，表 `supplier_sheets`），确认后不可改稿。

## 评分口径

- 维度权重：资质 30、交付 30（准时率与批次合格率各半）、质量 25（不良率扣分 + 重大缺陷
  每次 5 分，下限 0）、价格 15（报价高于基准每 1% 扣 0.5 分，下限 0），总分 100。
- 等级：A ≥97、B ≥85、C ≥70、D <70；任一必备资质失效或过期即一票否决，直接判 D。
- 阈值：准时率 80% / 92%，批次合格率 94% / 98%，不良率 3% / 1.2%，
  价格指数 110% / 105%（前者阻断、后者提醒），重大缺陷 1 次即阻断。
- 候选条目按「供应商 × 维度」生成，`失分 = 权重 − 该维得分`，小于 0.4 分不入清单；
  排序为先阻断后提醒、失分降序、供应商编号、维度顺序。

## 输入样例

`examples/supplier-rating-case.json` 为合成样例：5 家供应商（`SYN-SUP-01` 至 `SYN-SUP-05`），
平均分 89.78 分，等级分布 2 A / 1 B / 0 C / 2 D，一票否决 2 家（缺 IATF16949、缺 ROHS），
整改候选 12 条（阻断 5 条、提醒 7 条），总失分 50.15 分。
样例刻意做成「总分不低但资质缺证」的一家（`SYN-SUP-04` 96.85 分 B 级）与
「高分被否决拖到 D」的两家，让程序必须先判否决再谈分数。

## 目录

```text
supplier_rating/
  domain/       评分、门禁、渲染、SQLite 与编排
  iface/        Typer CLI / FastAPI Web
  templates/    首页与评分卡页
examples/       合成输入
scripts/        合成 HTTP 证据脚本
docs/           商用标准、AI 能力边界、构建状态
tests/          契约、事实、模型、门禁与流程测试
```

## 开发边界

- Python 3.10+；依赖用途与运行/开发区分见 `pyproject.toml`。
- 不在仓库内提交真实 Key；`.env.example` 仅列变量名。
- 合成 OpenAI 兼容 HTTP 端点跑通真实模型路径；真实模型效果另行记录。
- 商用标准全文见 `docs/PRODUCT_STANDARD.md`，能力边界见 `docs/AI_CAPABILITIES.md`。

## 作者

罗之之 · GitHub @wushiyi105-jpg · 15071889700
