# 页面清单（阶段 C）

| 路径 | 用途 | 截图 |
| --- | --- | --- |
| `/` | 落地页：四维评分说明、统计、最近评分卡与接口入口 | `01-home.png` |
| `/workbench` | 工作台：评分卡总数、阻断项、平均候选与本批口径 | `02-workbench.png` |
| `/intake` | 录入页：粘贴案例 JSON 并生成草稿 | `03-intake.png` |
| `/reports-page` | 报告列表：全部评分卡与状态 | `04-reports.png` |
| `/agent` | Agent 执行页：运行 tool-or-final 计划并显示轨迹 | `05-agent.png` |
| `/reports/{id}/page` | 详情页：供应商评分、工具轨迹、计划/成稿 SHA、门禁与成稿 | `05-detail.png` |
| `/settings` | BYOK 设置：base_url、模型名、Key 末四位与探活 | `06-settings.png` |
| `/about` | 边界与可靠性：工具协议、失败语义、重放与篡改判定 | `07-about.png` |

移动端（390×844）：`08-home-mobile.png`、`09-agent-mobile.png`。

静态文件：`static/app.css`、`static/workbench.js`、`static/agent.js`、`static/settings.js`。

模板共 9 个（含 `base.html`）；Web 共 24 个 `@app` 路由 + `/static`。
