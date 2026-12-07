#!/usr/bin/env python3
"""为完整关系CSV增加中文显示标签，不改写原始关系编码或方向。
用法：
python scripts/prepare_jilin_v74_relation_labels.py input.csv output.csv
"""
import csv, sys
from pathlib import Path

LABELS = {
    "PARTICIPATES_IN":"参与",
    "RECORDED_IN":"记载于",
    "LOCATED_IN":"位于",
    "HOLDS_OFFICE":"担任职务",
    "OCCURS_DURING":"发生于（时期）",
    "AFFILIATED_WITH":"关联于（待细分）",
    "DISTRIBUTED_IN":"分布于",
    "OCCURS_AT":"发生于（地点）",
    "ADMINISTRATIVELY_WITHIN":"行政隶属于",
    "USES_OBJECT":"使用物品",
    "FROM_DOCUMENT":"出自文献",
    "FOLLOWS_INSTITUTION":"遵循制度",
    "HAS_ETHNIC_AFFILIATION":"族属为",
    "APPLIES_DURING":"适用于时期",
    "INVOLVES_WORK":"涉及作品",
    "CUSTOM_PRACTICED_IN":"习俗实行于",
    "HAS_PARENT":"父母为",
    "HAS_APPLICABLE_PLACE":"适用地域为",
    "HAS_COMPONENT_ACTIVITY":"包含活动",
    "CONCERNS_GROUP":"涉及人群",
    "CREATES_WORK":"创作",
    "HAS_APPLICABLE_TIME":"适用时间为",
    "ETHNIC_ORIGIN_CLAIM":"族源说为（观点）",
    "EXCERPTED_IN":"摘录关系（方向待核）",
    "PRACTICES_CUSTOM":"实行习俗",
    "HAS_NATIVE_PLACE":"籍贯为",
    "EDITION_OF":"版本/卷次关系",
    "ASSOCIATED_WITH_CALENDAR":"关联历日",
    "MADE_OF":"由……制成",
    "HAS_SPOUSE":"配偶为",
    "HAS_SOURCE_REGION":"来源地域为",
    "APPLIES_TO":"适用于",
    "DIFFERENT_FROM":"不同于",
    "DESCRIBES":"描述",
    "CITES":"引用",
    "PRODUCES":"出产",
    "WORSHIPS":"祭祀",
}

def main():
    if len(sys.argv) != 3:
        raise SystemExit("用法：python script.py input.csv output.csv")
    src, dst = map(Path, sys.argv[1:])
    with src.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        fields = list(reader.fieldnames or [])
    if "keywords" not in fields:
        raise SystemExit("缺少 keywords 字段")
    if "relation_label_zh" not in fields:
        fields.append("relation_label_zh")
    for row in rows:
        import re
        tags = [x.strip() for x in (row.get("keywords") or "").split(",")
                if re.fullmatch(r"[A-Z][A-Z_]*", x.strip())]
        row["relation_label_zh"] = "；".join(LABELS.get(x, x) for x in tags)
    dst.parent.mkdir(parents=True, exist_ok=True)
    with dst.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print("输出：", dst, "记录数：", len(rows))
    print("注意：只增加显示字段，不修改原始关系标签、方向或数据。")

if __name__ == "__main__":
    main()
