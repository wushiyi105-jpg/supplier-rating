# Changelog

## 0.3.3 - 2026-12-15

- 编辑测试改为使用与首版不同的合法风险文案，验证升版与编辑日志确实变化。

## 0.3.2 - 2026-12-15

- 修正 `store.py` SQL 换行以满足 ruff E501；功能与 0.3.1 相同。

## 0.3.1 - 2026-12-15

- 确认与编辑绑定完整原始 case、draft、原稿、模型稿、完整 gate、计划与摘要；确认时重建事实并重渲染 Markdown 做逐字节比对。
- 普通 Web/CLI 确认与 Agent 确认统一走同一完整验真入口，confirmed 幂等返回；编辑保留计划/原稿/模型元信息，日志记录 before/after 与前后 SHA。
- base/Agent/Web/CLI/probe 共用逐字段 effective_config：外部非空字段优先、SQLite 次之，不写全局环境；clear 仅清 SQLite Key，空 Key 不发送 Authorization。
- 新增可信边界测试与 19 个实际 JSON/Markdown 证据文件，CI 归档 test-evidence 并复核 manifest、单字节篡改与 BYOK 六项观察。

## 0.3.0 - 2026-12-13

- 阶段 C：7 个只读工具与 tool-or-final 计划（最多 5 步、终稿前至少两个不同工具）。
- 确认阶段逐工具重放观测内容与 SHA，再重跑 20 项门禁。
- 8 页 UI + 4 个静态文件、BYOK 设置（Key 只回末四位）、10 张截图。
- CLI 10 主命令 + settings 4 子命令、Web 24 个 @app 路由 + /static。
- Agent 证据脚本、CI 双版本 57 例与 8 个 artifact。

## 0.2.0 - 2026-12-11

- 四维加权评分（资质 30 / 交付 30 / 质量 25 / 价格 15）、等级判定与一票否决。
- 候选整改条目生成：每维失分 ≥0.4 分入清单，先阻断后提醒、失分降序排序。
- 运行时模型核心路径：候选取舍、归因、整改动作与边界说明，20 项门禁校验。
- CLI 8 命令、Web 11 端点、SQLite 持久化（`supplier_sheets`）、改稿重跑门禁与确认锁定。
- 评分卡渲染 8 节，合成 HTTP 证据与双版本 CI 取证。

## 0.1.0 - 2026-12-10

- 阶段 A 原创骨架、输入样例、契约测试与基础 CI。
