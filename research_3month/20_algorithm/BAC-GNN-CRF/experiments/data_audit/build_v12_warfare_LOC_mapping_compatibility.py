from pathlib import Path
import csv

base = Path("experiments/data_audit")

source = base / "v12_warfare_LOC_relation_proposals.csv"

output = base / "v12_warfare_LOC_mapping_compatibility.csv"
report = base / "v12_warfare_LOC_mapping_compatibility.md"

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if len(rows) != 9:
    raise ValueError(f"预期9条记录，实际{len(rows)}条")

def classify(row):
    cid = row["语境审核编号"]
    predicate = row["原始关系"]

    if predicate == "属于":
        return (
            "候选映射：包含",
            "反转主体和客体",
            "Place/行政区 → Place",
            "需要核验历史行政隶属语义及时间范围"
        )

    if cid == "CA003":
        return (
            "候选新增关系：逃往",
            "尚 → 中山",
            "Person → Place",
            "奔表示逃亡方向，不能直接等同迁徙"
        )

    if cid == "CA032":
        return (
            "候选新增关系：居住于",
            "造父 → 赵",
            "Person → Place",
            "别居赵需要核实居住语义"
        )

    if cid == "CA047":
        return (
            "候选新增关系：死亡于",
            "潘六奚 → 魏",
            "Person → Place",
            "没於魏表示死亡所在，不代表安葬地点"
        )

    if cid == "CA051":
        return (
            "候选扩展：位于",
            "庄宗 → 魏",
            "Person → Place",
            "需要评估是否扩展现有位于关系定义域"
        )

    raise ValueError(f"未配置审核规则：{cid}")

result = []

for row in rows:
    mapping, direction, domain, reason = classify(row)

    item = dict(row)
    item["候选关系处理方案"] = mapping
    item["候选方向"] = direction
    item["候选定义域和值域"] = domain
    item["兼容性判断依据"] = reason
    item["V1.1兼容性结论"] = "待审核"
    item["是否批准映射"] = "否"
    item["人工最终结论"] = "待确认"

    result.append(item)

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

lines = [
    "# V1.2战争LOC关系映射兼容性审核",
    "",
    f"- 审核记录：{len(result)}条",
    "",
    "## 一、逐条映射建议",
    ""
]

for row in result:
    lines += [
        f'### {row["语境审核编号"]}',
        f'- 原始关系：{row["主体"]}—{row["原始关系"]}—{row["客体"]}',
        f'- 候选方案：{row["候选关系处理方案"]}',
        f'- 候选方向：{row["候选方向"]}',
        f'- 定义域和值域：{row["候选定义域和值域"]}',
        f'- 判断依据：{row["兼容性判断依据"]}',
        '- 最终结论：待确认',
        ""
    ]

lines += [
    "## 二、重点审核问题",
    "",
    "1. 包含关系是否适用于历史政权和行政地域。",
    "2. 逃往关系是否需要单独定义。",
    "3. 居住于关系是否需要单独定义。",
    "4. 死亡于关系是否需要单独定义。",
    "5. 位于关系是否应扩展至人物。",
    "",
    "## 三、数据保护",
    "",
    "- 不修改V1.1。",
    "- 不修改原始JSON。",
    "- 不修改正式知识图谱。",
    "- 不修改BAC-GNN-GRF训练数据。",
    "- 所有关系映射均未获批准。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 65)
print("V1.2关系映射兼容性审核")
print("=" * 65)
print("审核记录:", len(result))

for row in result:
    print(
        row["语境审核编号"],
        "|",
        row["候选关系处理方案"],
        "|",
        row["候选方向"]
    )

print("\n输出文件:")
print(output)
print(report)

print("\nV1.1未修改")
print("正式知识图谱未修改")
print("训练数据未修改")
print("全部映射保留待审核")
