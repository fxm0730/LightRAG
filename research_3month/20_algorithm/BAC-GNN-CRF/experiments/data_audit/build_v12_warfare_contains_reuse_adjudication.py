from pathlib import Path
import csv

base = Path("experiments/data_audit")

source = base / "v12_warfare_LOC_relation_schema_audit.csv"

output = base / "v12_warfare_contains_reuse_adjudication.csv"
report = base / "v12_warfare_contains_reuse_adjudication.md"

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

selected = [
    r for r in rows
    if r["原始关系"] == "属于"
]

if len(selected) != 5:
    raise ValueError(
        f"预期5条属于关系，实际{len(selected)}条"
    )

proposals = {
    "CA001": (
        "冀州",
        "中山",
        "历史行政区域包含关系",
        "核验冀州与中山的历史行政层级及时期"
    ),
    "CA004": (
        "中山",
        "无极",
        "历史地域层级关系",
        "核验中山无极人所表达的历史地理指称"
    ),
    "CA014": (
        "赵",
        "邯郸",
        "历史地域包含关系",
        "先确认赵的实体指称及历史时期"
    )
}

result = []

for row in selected:
    cid = row["语境审核编号"]

    if cid == "CA014":
        original_object = row["客体"]
        original_subject = row["主体"]

        if original_object != "赵":
            raise ValueError("CA014实体异常")

        candidate = (
            "赵",
            original_subject,
            "历史地域包含关系",
            "先确认赵的实体指称及历史时期"
        )
    else:
        candidate = proposals[cid]

    parent, child, meaning, evidence = candidate

    item = dict(row)

    item["候选关系名称"] = "包含"
    item["候选主体"] = parent
    item["候选客体"] = child
    item["候选方向"] = f"{parent}→包含→{child}"
    item["候选语义"] = meaning
    item["必须核验事项"] = evidence

    item["定义域兼容性"] = "候选兼容，待审核"
    item["值域兼容性"] = "候选兼容，待审核"
    item["历史层级审核"] = "待人工审核"
    item["历史时期审核"] = "待人工审核"
    item["实体消歧审核"] = "待人工审核"
    item["证据独立性审核"] = "待人工审核"

    item["是否批准复用"] = "否"
    item["是否修改原始关系"] = "否"
    item["最终结论"] = "待确认"

    result.append(item)

with output.open(
    "w",
    encoding="utf-8-sig",
    newline=""
) as f:
    writer = csv.DictWriter(
        f,
        fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

lines = [
    "# V1.2战争LOC关系包含复用裁决表",
    "",
    f"- 审核记录：{len(result)}条",
    "- 候选复用关系：包含",
    "- 最终批准数量：0",
    "",
    "## 一、逐条候选关系",
    ""
]

for r in result:
    lines += [
        f'### {r["语境审核编号"]}',
        f'- 原始关系：{r["主体"]}→属于→{r["客体"]}',
        f'- 候选关系：{r["候选方向"]}',
        f'- 候选语义：{r["候选语义"]}',
        f'- 核验要求：{r["必须核验事项"]}',
        '- 最终结论：待确认',
        ""
    ]

lines += [
    "## 二、统一审核标准",
    "",
    "1. 必须核实历史行政层级。",
    "2. 必须核实实体的实际历史指称。",
    "3. 必须核实关系方向。",
    "4. 必须核实历史时期。",
    "5. 必须检查包含关系的定义域和值域。",
    "6. 必须区分空间包含与政治管辖。",
    "7. 相同原文不能重复计算为独立证据。",
    "",
    "## 三、数据保护",
    "",
    "- 不修改原始JSON。",
    "- 不修改V1.1。",
    "- 不修改正式知识图谱。",
    "- 不修改训练数据。",
    "- 不批准自动关系映射。",
    "- 全部结论保留待人工确认。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 65)
print("V1.2包含关系复用裁决表")
print("=" * 65)
print("审核记录:", len(result))

for r in result:
    print(r["语境审核编号"], r["候选方向"])

print("\n输出文件:")
print(output)
print(report)

print("\nV1.1未修改")
print("知识图谱未修改")
print("训练数据未修改")
print("最终批准复用: 0")
