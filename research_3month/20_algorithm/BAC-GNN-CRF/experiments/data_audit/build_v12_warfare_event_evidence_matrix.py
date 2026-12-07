from pathlib import Path
import csv
from collections import defaultdict, Counter

base = Path("experiments/data_audit")

source = base / "warfare_relation_review_18.csv"
output = base / "v12_warfare_event_evidence_matrix.csv"
report = base / "v12_warfare_event_evidence_matrix.md"

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if len(rows) != 18:
    raise ValueError(f"预期18条，实际{len(rows)}条")

# 按原文和主体、关系、客体组合分组
groups = defaultdict(list)

for row in rows:
    key = (
        str(row["原文"]).strip(),
        str(row["原始主体"]).strip(),
        str(row["原始关系"]).strip(),
        str(row["原始客体"]).strip()
    )
    groups[key].append(row)

# 同一原文中的无向主体对，检查是否双向标注
pair_groups = defaultdict(list)

for row in rows:
    a = str(row["原始主体"]).strip()
    b = str(row["原始客体"]).strip()

    pair_groups[tuple(sorted([a, b]))].append(row)

result = []

for index, (key, items) in enumerate(
    sorted(groups.items(), key=lambda x: x[0][1:]),
    1
):
    text, subject, predicate, obj = key

    reverse_key = (text, obj, predicate, subject)
    reverse_exists = reverse_key in groups

    refs = sorted({
        r["复核编号"] for r in items
    })

    result.append({
        "事件候选编号": f"WE{index:03d}",
        "原文": text,
        "主体": subject,
        "原始关系": predicate,
        "客体": obj,
        "重复记录数": len(items),
        "复核编号": ";".join(refs),
        "是否存在反向关系": "是" if reverse_exists else "否",
        "主体类型": "待核验",
        "客体类型": "待核验",
        "候选事件类型": "战争/军事冲突",
        "候选参与角色": "待依据原文判断",
        "证据充分性": "待核验",
        "人工最终结论": "待确认",
        "是否纳入V1.2": "待定"
    })

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f, fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

reverse_count = sum(
    1 for r in result
    if r["是否存在反向关系"] == "是"
)

duplicate_count = sum(
    1 for r in result
    if r["重复记录数"] > 1
)

lines = [
    "# V1.2战争事件证据核验矩阵",
    "",
    f"- 原始审查记录：{len(rows)}条",
    f"- 去重后候选关系：{len(result)}条",
    f"- 存在反向关系：{reverse_count}条",
    f"- 存在重复记录：{duplicate_count}条",
    "",
    "## 一、事件候选关系",
    ""
]

for r in result:
    lines += [
        f'### {r["事件候选编号"]}',
        f'- 主体：{r["主体"]}',
        f'- 关系：{r["原始关系"]}',
        f'- 客体：{r["客体"]}',
        f'- 复核编号：{r["复核编号"]}',
        f'- 重复记录数：{r["重复记录数"]}',
        f'- 存在反向关系：{r["是否存在反向关系"]}',
        "",
        f'原文：{r["原文"]}',
        ""
    ]

lines += [
    "## 二、核验要求",
    "",
    "1. 同一原文是否描述同一历史事件。",
    "2. 核实战争主体和客体的实体类型。",
    "3. 核实关系方向是否符合原文。",
    "4. 区分攻击方、被攻击方及其他参与方。",
    "5. 区分同一事件重复记录和不同事件。",
    "6. 不自动将作战关系转换为参与关系。",
    "7. 不自动删除重复记录。",
    "",
    "## 三、审计边界",
    "",
    "- 仅对18条历史审查记录进行分析。",
    "- 不修改V1.1。",
    "- 不修改正式知识图谱。",
    "- 不修改训练数据。",
    "- 所有最终结论等待人工核验。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 65)
print("战争事件证据核验矩阵")
print("=" * 65)
print("原始记录:", len(rows))
print("去重后候选关系:", len(result))
print("存在反向关系:", reverse_count)
print("存在重复记录:", duplicate_count)

for r in result:
    print(
        r["事件候选编号"],
        "|",
        r["主体"],
        "|",
        r["原始关系"],
        "|",
        r["客体"],
        "| 重复:",
        r["重复记录数"]
    )

print("\n输出文件:")
print(output)
print(report)

print("\n原始数据未修改")
print("V1.1未修改")
print("审计完成")
