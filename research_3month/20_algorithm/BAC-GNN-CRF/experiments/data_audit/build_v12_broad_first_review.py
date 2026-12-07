from pathlib import Path
import csv
from collections import Counter

base = Path("experiments/data_audit")

source = base / "v12_broad_domain_manual_decisions.csv"
output = base / "v12_broad_domain_first_review.csv"

decisions = {
    "文献": (
        "条件通过",
        "文献作为主体时，需要区分被其他文献记载与文献引用关系"
    ),
    "文献版本": (
        "条件通过",
        "需要明确是版本被著录还是文献内容被记载"
    )
}

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if len(rows) != 17:
    raise ValueError(f"预期17项，实际{len(rows)}项")

for row in rows:
    name = row["规范类型"]

    judgment, reason = decisions.get(
        name,
        (
            "建议通过",
            "符合知识实体被文献记载的基本语义，仍须有来源证据"
        )
    )

    row["第一轮审核建议"] = judgment
    row["建议依据"] = reason
    row["人工最终结论"] = "待确认"
    row["是否纳入V1.2"] = "待定"

fields = list(rows[0].keys())

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)

counts = Counter(
    row["第一轮审核建议"] for row in rows
)

print("===== 记载于关系第一轮审核 =====")
print("审核总数:", len(rows))

for key, value in counts.items():
    print(key, value)

print("\n审核明细:")

for row in rows:
    print(
        row["规范类型"],
        "|",
        row["第一轮审核建议"],
        "|",
        row["建议依据"]
    )

print("\n输出:", output)
print("原始审核表未修改")
print("V1.1未修改")
print("知识图谱未修改")
print("训练数据未修改")
print("最终结论待确认")
