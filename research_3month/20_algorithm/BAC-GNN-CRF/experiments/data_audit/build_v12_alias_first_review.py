from pathlib import Path
import csv

base = Path("experiments/data_audit")

source = base / "v12_alias_manual_decisions.csv"
output = base / "v12_alias_first_review.csv"

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

decisions = {
    ("群体", "起源于"): ("条件通过", "仅限明确指民族性群体"),
    ("群体", "迁徙至"): ("条件通过", "仅限明确指民族性群体"),
    ("群体", "迁出自"): ("条件通过", "仅限明确指民族性群体"),
    ("地名", "提及"): ("建议通过", "符合地理实体定义"),
    ("地名", "设立"): ("建议通过", "作为设立对象的地点"),
    ("地名", "沿革为"): ("建议通过", "符合历史地名沿革语义"),
    ("地名", "包含"): ("建议通过", "符合地理包含关系"),
    ("事件", "提及"): ("建议通过", "仅限历史事件"),
    ("概念", "提及"): ("建议通过", "映射到Concept"),
    ("组织", "使用文字"): ("建议通过", "主体确为组织机构"),
    ("组织", "管辖"): ("建议通过", "主体确为组织机构"),
    ("组织", "设立"): ("建议通过", "主体确为组织机构"),
    ("组织", "沿革为"): ("建议通过", "主体确为组织机构"),
    ("组织", "位于"): ("建议通过", "主体确为组织机构"),
    ("组织", "包含"): ("建议通过", "主体确为组织机构"),
    ("政权", "管辖"): ("建议通过", "符合政治实体定义"),
    ("政权", "设立"): ("建议通过", "符合政治实体定义"),
    ("制度", "设立"): ("建议通过", "客体确为历史制度"),
    ("制度", "沿革为"): ("建议通过", "确属制度沿革"),
    ("遗址", "位于"): ("建议通过", "符合遗址定义"),
    ("遗址", "包含"): ("建议通过", "确属历史遗址"),
    ("建筑", "位于"): ("条件通过", "仅限历史建筑或遗址"),
    ("行政区", "包含"): ("建议通过", "仅限行政区划实体")
}

# 同一关系可能同时出现在主体和客体位置
def lookup(row):
    key = (row["原始类型"], row["关系名称"])
    return decisions.get(key, ("待复核", "需检查具体关系位置"))

for row in rows:
    judgment, reason = lookup(row)
    row["第一轮审核建议"] = judgment
    row["建议依据"] = reason
    row["人工最终结论"] = "待确认"
    row["是否纳入V1.2"] = "待定"

fields = list(rows[0].keys())

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)

from collections import Counter

counts = Counter(r["第一轮审核建议"] for r in rows)

print("===== 第一轮审核建议表 =====")
print("总记录:", len(rows))

for key, value in counts.items():
    print(key, value)

print("\n输出:", output)
print("原始审核表未修改")
print("V1.1未修改")
print("知识图谱未修改")
print("训练数据未修改")
print("最终结论仍待人工确认")
