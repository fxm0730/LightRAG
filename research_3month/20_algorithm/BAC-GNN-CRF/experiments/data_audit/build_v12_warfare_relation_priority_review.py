from pathlib import Path
import csv

base = Path("experiments/data_audit")

source = base / "v12_warfare_relation_semantic_overlap_matrix.csv"

output = base / "v12_warfare_relation_priority_review.csv"
report = base / "v12_warfare_relation_priority_review.md"

priority = {
    "包含": ["包含", "管辖", "位于", "沿革为"],
    "逃往": ["迁徙至", "迁出自", "位于", "参与", "分布于"],
    "居住于": ["分布于", "位于", "迁徙至", "迁出自"],
    "死亡于": ["发生于", "参与", "记载于", "位于"],
    "位于（人物主体扩展）": ["位于", "发生于", "参与", "分布于"]
}

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if len(rows) != 110:
    raise ValueError("原始110条矩阵记录数量异常")

result = []

for candidate, related in priority.items():
    for relation in related:
        matches = [
            r for r in rows
            if r["候选关系"] == candidate
            and r["V1.1关系名称"] == relation
        ]

        if len(matches) != 1:
            raise ValueError(
                f"对照记录异常：{candidate} / {relation}"
            )

        item = dict(matches[0])
        item["重点审核序号"] = len(result) + 1
        item["审核重点"] = "优先语义比较"
        item["人工判断"] = "待审核"
        item["裁决依据"] = ""
        result.append(item)

if len(result) != 21:
    raise ValueError(f"预期21条，实际{len(result)}条")

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f, fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

lines = [
    "# V1.2战争候选关系重点语义审核",
    "",
    "- 完整对照矩阵：110条",
    f"- 重点审核记录：{len(result)}条",
    "",
    "## 一、重点审核分组",
    ""
]

for candidate, related in priority.items():
    lines.append(f"### {candidate}")
    for relation in related:
        lines.append(f"- {relation}")
    lines.append("")

lines += [
    "## 二、审核要求",
    "",
    "1. 比较关系语义是否实质重叠。",
    "2. 比较定义域和值域。",
    "3. 比较关系方向。",
    "4. 比较时间、行为及事件限制。",
    "5. 判断是否可以复用现有关系。",
    "6. 判断是否有必要扩展现有定义。",
    "7. 只有现有关系无法准确表达时才考虑新增。",
    "8. 所有最终裁决由人工完成。",
    "",
    "## 三、数据保护",
    "",
    "- 不修改V1.1。",
    "- 不修改原始JSON。",
    "- 不修改正式知识图谱。",
    "- 不修改BAC-GNN-GRF训练数据。",
    "- 所有裁决保持待审核。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 65)
print("重点关系语义审核表")
print("=" * 65)
print("完整矩阵:", len(rows))
print("重点审核:", len(result))

for candidate, related in priority.items():
    print(candidate, ":", len(related), "条")

print("\n输出:")
print(output)
print(report)

print("\n原始矩阵未修改")
print("V1.1未修改")
print("知识图谱未修改")
