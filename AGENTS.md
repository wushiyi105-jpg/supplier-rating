# AGENTS.md

本仓属于 `next40-20261210`，任务 ID `next40-30-supplier-rating-20261210`。

## 必读

1. `docs/PRODUCT_STANDARD.md`：立项与商用交付标准。
2. `docs/AI_CAPABILITIES.md`：本仓模型任务、规则边界与当前阶段。
3. `docs/BUILD_STATUS.md`：当前构建事实，不得把骨架写成完成。

## 工程入口

- CLI：`python -m supplier_rating run --input examples/supplier-rating-case.json`
- Web：`uvicorn supplier_rating.iface.web:app`
- 测试：`pytest -q`
- 静态检查：`ruff check .`
- 合成证据：`SUPPLIER_RATING_SYNTHETIC_EVIDENCE=build/synthetic-http-evidence.json python scripts/synthetic_evidence.py`

## 硬约束

- 模型必须参与正式核心结果；规则只能完成可复算硬事实，不能假装模型成功。
- 权重、得分、比率、等级、一票否决与失分金额不能被模型改写；门禁 20 项必须全过。
- 无 Key、超时、非法输出、未知条目、门禁不通过时保留失败状态和输入草稿。
- 不使用真实 Key 提交或截图；合成端点与真实模型效果分开记录。
- 不 fork、不导入第三方仓库历史、不复制成品改标。
