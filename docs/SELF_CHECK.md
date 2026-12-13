# 自检报告（阶段 C）

- 项目：`supplier-rating`（供应商证据评分卡）
- 批次：`next40-20261210`
- 版本：`0.3.0`
- 同 SHA CI：Python 3.10 / 3.12 双 job 全部成功，每 job 26 步，JUnit 各 **57 个测试用例、0 失败**（run 号与实际 SHA 见 `reviews/.../supplier-rating-REPORT.md`）
- 证据：8 个 artifact（junit ×2、sheet ×2、synthetic-evidence ×2、agent-evidence ×2）
- 自评：**92 / 100**（达标线 85）

## 1. 能力与实现

| 能力 | 实现 | 可复现证据 |
| --- | --- | --- |
| 只读取证 | 7 个只读工具：`supplier_overview`、`supplier_detail`、`item_detail`、`composition_detail`、`qualification_detail`、`delivery_detail`、`source_lookup`，observation 带数据 SHA | `tests/test_agent.py`、`agent-evidence-*` artifact |
| 归因/解释 | 模型必须基于工具 observation 解释四维评分、整改项与一票否决 | `final_sha256`、评分卡正文 |
| 生成 | 生成 8 节 Markdown 评分卡，20 项门禁校验结构与数字 | `sheet-*` artifact、`scripts/synthetic_evidence.py` |
| 规划 | tool-or-final 循环，最多 5 步，成稿前至少两个不同工具，计划与轨迹可回放 | `plan_sha256`、`trace_sha256`、工具轨迹表 |
| 独立领取并执行返回 | CLI `agent-run` / `agent-confirm`；Web `/agent`、`/agent/reports`、`/agent/run`、`/agent/{id}/confirm` | 8 页 UI 与 CLI 测试 |
| BYOK | SQLite 单行设置、异或加密封存、接口仅回末四位、`probe_saved` 真实探活 | `settings show/save/test/clear`、`/settings` 页 |
| 多页 UI | 8 页：首页、工作台、录入、报告列表、Agent、设置、关于、报告详情 | `docs/PAGES.md`、`docs/screenshots/` 10 张截图 |

## 2. 本地自检结果

- `ruff check .`：通过。
- `compileall`：退出码 0。
- 合成证据：`SR-1B187B67FC9C`，`gate=True checks=20 failed=[]`，`http_requests=1`，5 家供应商、12 条整改（阻断 5）、平均 89.781、总失分 50.1497、成稿 10939 B。
- Agent 证据：3 步、2 个不同工具、20 项门禁；`plan_sha256=fceb2a76…`、`final_sha256=3e872adc…`、`trace_sha256=c27e9bd8…`、`plan_bytes=10671`。
- 页面冒烟：8 页与 `/static/app.css` 全部 HTTP 200；Edge headless 实拍 10 张截图（8 桌面 1440×1000 + 2 移动 390×844）。
- 按批次约束未在本机运行项目 pytest/E2E，测试结论以远端同 SHA CI 为准。

## 3. 评分明细（透明口径）

| 维度 | 满分 | 得分 | 说明 |
| --- | ---: | ---: | --- |
| 功能完整与业务正确性 | 25 | 24 | 四维加权、总分、等级、一票否决、整改去重均落地；样例为 5 家合成供应商 |
| 运行时模型真实参与 | 25 | 24 | 先工具取证、再归因解释、再生成评分卡；计划/轨迹/成稿三重 SHA 可回放 |
| 多页 UI 与交互 | 20 | 18 | 8 页、24 个 `@app` 路由 + `/static`、桌面与移动截图；详情页信息密度较高 |
| 可靠性设计 | 15 | 14 | 工具步数上限、未知工具/对象/参数报错、确认前回放、门禁 20 项、证据可下载 |
| 文档、证据与可复现性 | 15 | 12 | README、PAGES、AI_CAPABILITIES、CHANGELOG、10 张截图、8 artifact；真实模型效果未记录 |
| **合计** | **100** | **92** | 高于 85 分达标线 |

## 4. 已知边界与风险

- 样例与 CI 均使用 `tests/fixture_model.py` 的确定性桩模型，未接入真实供应商数据或真实模型 API。
- 截图来自本地种子运行 `SR-1B187B67FC9C`，与 CI artifact 的合成运行不是同一次进程，但走同一代码路径。
- 跨 Python 3.10 / 3.12 的 Agent `plan_sha256` / `final_sha256` 不一致（3.12 与本地复现一致，3.10 不同）；合成评分卡的成稿与证据 SHA 两版本一致，CI 只断言同版本内复现，未断言跨版本 Agent SHA 相等。
- 署名沿用批次映射「罗之之 · 15071889700」，与用户长期偏好“统一署名 shiyi”不一致；未擅自改动，留待统一审核确认。
- 40 仓统一审核仍为 hold，本仓只提交自检结果，不请求单仓 Codex 提前审核。

## 5. 复现命令

```powershell
py -3.12 -m pip install -e .[dev]
ruff check .
py -3.12 scripts/synthetic_evidence.py
py -3.12 scripts/agent_evidence.py
py -3.12 -m pytest -q
```

