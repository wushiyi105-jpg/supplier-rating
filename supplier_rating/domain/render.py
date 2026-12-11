"""Markdown rendering for the supplier evidence scorecard."""
from __future__ import annotations

from typing import Any

from supplier_rating.domain import spec


def _fmt(value: float) -> str:
    return f"{value:.2f}"


def _pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def _table(headers: list[str], rows: list[list[str]]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(row) + " |")
    return lines


def render_markdown(facts: dict[str, Any], output: dict[str, Any], meta: dict[str, Any]) -> str:
    buyer = facts["buyer"]
    policy = facts["policy"]
    anchors = facts["anchors"]
    counts = facts["counts"]
    totals = facts["totals"]
    items = facts["items"]
    findings = output["findings"]
    by_id = {item["item_id"]: item for item in items}

    lines: list[str] = []
    lines.append(f"# {spec.ARTIFACT_KIND} · {buyer['company']}")
    lines.append("")
    lines.append(
        f"- 报告编号：`{meta['report_id']}`　版本：v{meta['version']}　状态：{meta['status']}"
    )
    lines.append(
        f"- 采购品类：{buyer['category']}　评价期：{policy['period']}　"
        f"口径：{policy['version']}"
    )
    lines.append(
        f"- 门禁：{meta['gate_checks']} 项 / 未通过 {len(meta['gate_failed'])} 项　"
        f"模型请求：{meta['model_requests']} 次"
    )
    lines.append("")

    lines.append("## 1. 复核结论")
    lines.append("")
    lines.append(output["summary"])
    lines.append("")
    lines.append(
        f"程序结论：{anchors['verdict']}；一票否决 {anchors['veto_text']}，"
        f"平均分 {anchors['average_text']}，整改 {anchors['items_text']}"
        f"（阻断 {anchors['blocking_text']}）。"
    )
    lines.append("")

    lines.append("## 2. 供应商与口径")
    lines.append("")
    lines.append(
        "评分权重：资质 30、交付 30（准时率与批次合格率各半）、"
        "质量 25（不良率扣分 + 重大缺陷每次 5 分）、"
        "价格 15（报价高于基准每 1% 扣 0.5 分）。等级：A ≥97、B ≥85、C ≥70、D <70；"
        "任一必备资质失效或过期即一票否决，直接判 D。"
    )
    lines.append("")
    lines.extend(
        _table(
            ["供应商", "区域", "现等级", "评价期总分", "复核等级", "结论"],
            [
                [
                    f"{supplier['supplier_id']} {supplier['name']}",
                    supplier["region"],
                    supplier["tier_current"],
                    _fmt(supplier["total"]),
                    supplier["grade"],
                    supplier["verdict"],
                ]
                for supplier in facts["suppliers"]
            ],
        )
    )
    lines.append("")

    lines.append("## 3. 四维评分明细")
    lines.append("")
    rows = []
    for supplier in facts["suppliers"]:
        scores = supplier["scores"]
        rows.append(
            [
                supplier["supplier_id"],
                f"{_fmt(scores[spec.KIND_QUAL])}/30",
                f"{_fmt(scores[spec.KIND_DELIV])}/30",
                f"{_fmt(scores[spec.KIND_QUALITY])}/25",
                f"{_fmt(scores[spec.KIND_PRICE])}/15",
                _fmt(supplier["total"]),
                f"准时 {_pct(supplier['on_time_rate'])} / 合格 {_pct(supplier['pass_rate'])}",
                f"不良 {_pct(supplier['defect_rate'])} / 重大 {supplier['critical']} 次",
                f"价格指数 {supplier['price_index'] * 100:.1f}",
            ]
        )
    lines.extend(
        _table(
            ["供应商", "资质", "交付", "质量", "价格", "总分", "交付指标", "质量指标", "价格指标"],
            rows,
        )
    )
    lines.append("")

    lines.append("## 4. 等级判定与一票否决")
    lines.append("")
    for supplier in facts["suppliers"]:
        reason = "必备资质失效" if supplier["veto"] else "无否决项"
        lines.append(
            f"- **{supplier['supplier_id']} {supplier['name']}**：总分 {_fmt(supplier['total'])}，"
            f"等级 {supplier['grade']}（{supplier['tier']}），{reason}；"
            f"必备资质 {supplier['required_ok']}/{supplier['required_total']} 有效。"
        )
    if facts["suppliers"] and any(supplier["veto"] for supplier in facts["suppliers"]):
        lines.append("")
        lines.append(
            "否决说明："
            + "；".join(
                f"{supplier['supplier_id']} 缺 "
                + ("、".join(supplier["missing_required"]) or "必备资质")
                for supplier in facts["suppliers"]
                if supplier["veto"]
            )
            + "。一票否决不看总分，须先补齐资质再复评。"
        )
    lines.append("")

    lines.append("## 5. 整改清单")
    lines.append("")
    lines.extend(
        _table(
            ["条目", "供应商", "维度", "级别", "失分", "占失分比", "口径值"],
            [
                [
                    item["item_id"],
                    f"{item['supplier_id']} {item['supplier_name']}",
                    item["label"],
                    "阻断" if item["blocking"] else "提醒",
                    _fmt(item["impact"]),
                    item["share_text"],
                    item["value_text"],
                ]
                for item in items
            ],
        )
    )
    lines.append("")
    lines.append("失分构成：" + "；".join(
        f"{part['label']} {part['score_text']}（{part['share_text']}）"
        for part in facts["composition"]
    ) + "。")
    lines.append("")

    lines.append("## 6. 复核意见（模型）")
    lines.append("")
    for index, finding in enumerate(findings, start=1):
        item = by_id.get(finding["item_id"], {})
        lines.append(
            f"### 6.{index} {finding['item_id']} · {item.get('supplier_name', '')} · "
            f"{item.get('label', '')}"
        )
        lines.append("")
        lines.append(f"- 依据：{finding['attribution']}")
        lines.append(f"- 口径：{finding['value_text']}")
        lines.append(f"- 整改动作：{finding['action']}")
        lines.append(f"- 边界说明：{finding['note']}")
        lines.append(f"- 证据：`{finding['evidence']}`")
        lines.append("")
    lines.append("### 6.0 失分构成解释")
    lines.append("")
    for part in output["composition"]:
        lines.append(f"- **{part['label']}（{part['score_text']}）**：{part['explanation']}")
    lines.append("")

    lines.append("## 7. 风险提示与门禁")
    lines.append("")
    lines.append("自检：")
    for item in output["checks"]:
        lines.append(f"- {item}")
    lines.append("")
    lines.append("风险：")
    for item in output["risks"]:
        lines.append(f"- {item}")
    lines.append("")
    gate_lines = []
    for check in meta.get("checks", []):
        mark = "通过" if check["ok"] else "未通过"
        gate_lines.append(f"{check['id']} {mark}")
    lines.append("门禁：" + ("、".join(gate_lines) if gate_lines else "未记录") + "。")
    lines.append("")

    lines.append("## 8. 来源与摘要")
    lines.append("")
    lines.append(f"- 输入摘要：`{meta['input_sha256']}`")
    for source in meta["sources"]:
        version = source.get("version", "")
        lines.append(f"- 来源：{source['name']}（{version}）")
    lines.append(
        f"- 统计：供应商 {counts['suppliers']} 家 / 整改 {counts['items']} 条 / "
        f"阻断 {counts['blocking']} 条 / 一票否决 {counts['veto']} 家 / "
        f"等级分布 A {counts['grade_a']} · B {counts['grade_b']} · "
        f"C {counts['grade_c']} · D {counts['grade_d']}"
    )
    lines.append(f"- 总失分：{_fmt(totals['total_loss'])} 分")
    lines.append("")
    lines.append("> 本卡只用于采购复核与整改跟进，不构成续签、中标或索赔结论；样例数据为合成数据。")
    return "\n".join(lines) + "\n"
