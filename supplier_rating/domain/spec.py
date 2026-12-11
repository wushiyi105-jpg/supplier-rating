"""Specification constants for the supplier evidence scorecard."""
from __future__ import annotations

ARTIFACT_KIND = "供应商证据评分卡"
MODEL_TASK = "结合资质交付证据组织供应商复核评级及改进项"
DIFFERENCE = "供应商分级与整改"

KIND_QUAL = "QUAL"
KIND_DELIV = "DELIV"
KIND_QUALITY = "QUALITY"
KIND_PRICE = "PRICE"
ITEM_KINDS = (KIND_QUAL, KIND_DELIV, KIND_QUALITY, KIND_PRICE)
KIND_LABELS = {
    KIND_QUAL: "资质合规",
    KIND_DELIV: "交付履约",
    KIND_QUALITY: "质量表现",
    KIND_PRICE: "价格竞争力",
}
KIND_PREFIX = {
    KIND_QUAL: "QF",
    KIND_DELIV: "DL",
    KIND_QUALITY: "QL",
    KIND_PRICE: "PR",
}
WEIGHTS = {
    KIND_QUAL: 30.0,
    KIND_DELIV: 30.0,
    KIND_QUALITY: 25.0,
    KIND_PRICE: 15.0,
}
REASON_CODES = {
    KIND_QUAL: "REQUIRED_CERT_MISSING",
    KIND_DELIV: "ON_TIME_LOW",
    KIND_QUALITY: "DEFECT_OUT_OF_LIMIT",
    KIND_PRICE: "PRICE_ABOVE_BENCHMARK",
}
REASON_LABELS = {
    "REQUIRED_CERT_MISSING": "必备资质缺失或过期",
    "ON_TIME_LOW": "交付准时率低于约定",
    "DEFECT_OUT_OF_LIMIT": "批次不良率或重大缺陷超限",
    "PRICE_ABOVE_BENCHMARK": "报价高于同规格基准价",
}
RULE_BY_KIND = {
    KIND_QUAL: "R-QF-01",
    KIND_DELIV: "R-DL-01",
    KIND_QUALITY: "R-QL-01",
    KIND_PRICE: "R-PR-01",
}

# (blocking threshold, watch threshold) for on-time rate and pass rate (higher is better).
ON_TIME_RULE = (0.80, 0.92)
PASS_RATE_RULE = (0.94, 0.98)
DEFECT_RATE_RULE = (0.030, 0.012)
PRICE_INDEX_RULE = (1.10, 1.05)
CRITICAL_DEFECT_BLOCK = 1

GRADE_CUTS = {"A": 97.0, "B": 85.0, "C": 70.0}
GRADES = ("A", "B", "C", "D")
GRADE_TIERS = {
    "A": "战略",
    "B": "合格",
    "C": "观察",
    "D": "淘汰",
}
GRADE_VERDICTS = {
    "A": "保持战略合作，可增加份额",
    "B": "维持合作，按整改项跟进",
    "C": "限量合作，限期整改后复评",
    "D": "暂停新单，完成整改并通过复评再恢复",
}
CANDIDATE_MIN_IMPACT = 0.4
SELECT_MIN = 4
SELECT_MAX = 6
CRITICAL_PENALTY = 5.0

RULES = (
    {
        "code": "R-QF-01",
        "text": "必备资质须全部在有效期内；缺失或过期即一票否决，评级直接为 D",
        "blocking": True,
    },
    {
        "code": "R-DL-01",
        "text": "交付准时率低于 80% 阻断，低于 92% 提醒；批次合格率低于 94% 阻断，低于 98% 提醒",
        "blocking": True,
    },
    {
        "code": "R-QL-01",
        "text": "重大缺陷 1 次即阻断；批次不良率高于 3% 阻断，高于 1.2% 提醒",
        "blocking": True,
    },
    {
        "code": "R-PR-01",
        "text": "报价高于同规格基准价 10% 阻断，高于 5% 提醒",
        "blocking": True,
    },
)

CHECK_IDS = (
    "G1-1",
    "G1-2",
    "G1-3",
    "G1-4",
    "G1-5",
    "G2-1",
    "G2-2",
    "G2-3",
    "G2-4",
    "G3-1",
    "G3-2",
    "G3-3",
    "G3-4",
    "G4-1",
    "G4-2",
    "G5-1",
    "G6-1",
    "G6-2",
    "G7-1",
    "G7-2",
)
CHECK_LABELS = {
    "G1-1": "summary 长度 180-480",
    "G1-2": "findings 数量 4-6、字段集完整、item_id 唯一",
    "G1-3": "attribution 长度 25-110",
    "G1-4": "action 长度 12-140",
    "G1-5": "composition 四段、part_key 顺序、label 照抄、explanation 40-120",
    "G2-1": "选中 item_id 全部来自程序候选集",
    "G2-2": "全部阻断项必须被选中",
    "G2-3": "reason_code 与程序类别一致",
    "G2-4": "value_text 照抄程序口径值",
    "G3-1": "summary 含供应商家数与战略级家数",
    "G3-2": "summary 含一票否决家数与平均分",
    "G3-3": "summary 含整改项数、阻断条数与等级分布",
    "G3-4": "每条 attribution 含得分、失分占比与指标偏差三个锚点",
    "G4-1": "evidence 为供应商档案原文片段且可回溯、10-100 字",
    "G4-2": "note 含 item_id 且 22-110 字",
    "G5-1": "全文无合作承诺与压价话术",
    "G6-1": "action 含整改动作词与数字；checks 2-4 条、risks 2-3 条长度合规",
    "G6-2": "整改顺序先阻断后提醒，首位为失分最大的阻断项",
    "G7-1": "全文数字在白名单内（防编造）",
    "G7-2": "composition 的 part_key 与失分文本照抄程序",
}
GATE_CHECKS = len(CHECK_IDS)

OUTPUT_KEYS = ("summary", "findings", "composition", "checks", "risks")
FINDING_KEYS = (
    "item_id",
    "reason_code",
    "attribution",
    "value_text",
    "action",
    "evidence",
    "note",
)
COMPOSITION_KEYS = ("part_key", "label", "explanation", "score_text")

PART_QUAL = "QUAL_PART"
PART_DELIV = "DELIV_PART"
PART_QUALITY = "QUALITY_PART"
PART_PRICE = "PRICE_PART"
PART_ORDER = (PART_QUAL, PART_DELIV, PART_QUALITY, PART_PRICE)
PART_LABELS = {
    PART_QUAL: "资质失分",
    PART_DELIV: "交付失分",
    PART_QUALITY: "质量失分",
    PART_PRICE: "价格失分",
}
KIND_OF_PART = {
    PART_QUAL: KIND_QUAL,
    PART_DELIV: KIND_DELIV,
    PART_QUALITY: KIND_QUALITY,
    PART_PRICE: KIND_PRICE,
}
PART_OF_KIND = {kind: part for part, kind in KIND_OF_PART.items()}

ACTION_WORDS = (
    "约谈",
    "发函",
    "复核",
    "索取",
    "复评",
    "核验",
    "抽检",
    "对账",
    "整改",
    "驻厂",
    "审阅",
    "比对",
)

FORBIDDEN_PHRASES = (
    "保证中标",
    "一定续签",
    "绝对合规",
    "零风险",
    "包过审核",
    "内部关系",
    "压价到底",
    "永久合作",
    "免检放行",
    "直接淘汰",
)

LIMITS = {
    "summary": (180, 480),
    "attribution": (25, 110),
    "action": (12, 140),
    "note": (22, 110),
    "evidence": (10, 100),
    "value_text": (8, 70),
    "explanation": (40, 120),
}
COMPOSITION_LIMITS = {"parts": (4, 4), "explanation": (40, 120)}
CHECKS_LIMITS = {"count": (2, 4), "text": (15, 80)}
RISKS_LIMITS = {"count": (2, 3), "text": (20, 100)}
SCHEMA_VERSION = "0.2"
