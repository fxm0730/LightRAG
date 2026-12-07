from pathlib import Path
import csv

base = Path("experiments/data_audit")

source = base / "v12_warfare_LOC_relation_schema_audit.csv"
output = base / "v12_warfare_LOC_relation_proposals.csv"
report = base / "v12_warfare_LOC_relation_proposals.md"

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if len(rows) != 9:
    raise ValueError(f"预期9条记录，实际{len(rows)}条")

proposals = {
    "属于": (
        "定义域和值域不符合",
        "暂不映射",
        "需判断是否为地理隶属或行政区划关系"
    ),
    "位于": (
        "定义域不符合",
        "暂不映射",
        "需评估人物所在地点关系是否需要扩展"
    ),
    "去往": (
        "V1.1未定义",
        "暂不映射",
        "需判断是否建立人物移动目的地关系"
    ),
    "葬于": (
        "V1.1未定义且原文语义存疑",
        "暂不映射",
        "原文没於魏表达死亡所在，不能证明安葬地点"
    )
}

result = []

for row in rows:
    predicate = row["原始关系"]

    if predicate not in proposals:
        raise ValueError(f"未配置审核规则：{predicate}")

    issue, action, reason = proposals[predicate]

    item = dict(row)
    item["问题分类"] = issue
    item["建议处理方式"] = action
    item["建议依据"] = reason
    item["是否需要Schema扩展"] = "待评估"
    item["人工最终结论"] = "待确认"

    result.append(item)

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f, fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

lines = [
    "# V1.2战争LOC关系修正建议",
    "",
    f"- 原始SPO记录：{len(result)}条",
    "",
    "## 一、逐条审核建议",
    ""
]

for row in result:
    lines += [
        f'### {row["语境审核编号"]}：'
        f'{row["主体"]}—{row["原始关系"]}—{row["客体"]}',
        f'- 问题分类：{row["问题分类"]}',
        f'- 建议处理：{row["建议处理方式"]}',
        f'- 判断依据：{row["建议依据"]}',
        "- 最终结论：待确认",
        ""
    ]

lines += [
    "## 二、修订原则",
    "",
    "1. 不将同名谓词直接视为Schema合规。",
    "2. 定义域和值域必须同时满足。",
    "3. 不将死亡所在自动解释为安葬地点。",
    "4. 不将逃奔自动解释为迁徙。",
    "5. 新关系必须先完成语义定义和边界设计。",
    "6. 不修改V1.1。",
    "7. 不修改正式知识图谱。",
    "8. 不修改训练数据。",
    "",
    "## 三、最终审核状态",
    "",
    "全部9条关系仍待人工确认。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 65)
print("LOC关系修正建议表")
print("=" * 65)
print("原始SPO记录:", len(result))

for row in result:
    print(
        row["语境审核编号"],
        row["原始关系"],
        "|",
        row["问题分类"],
        "|",
        row["建议处理方式"]
    )

print("\n输出:")
print(output)
print(report)

print("\nV1.1未修改")
print("知识图谱未修改")
print("训练数据未修改")
