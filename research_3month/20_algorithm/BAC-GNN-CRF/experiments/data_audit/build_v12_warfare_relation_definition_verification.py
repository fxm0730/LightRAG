from pathlib import Path
import csv

base = Path("experiments/data_audit")

source = base / "v12_warfare_relation_priority_review.csv"
output = base / "v12_warfare_relation_definition_verification.csv"
report = base / "v12_warfare_relation_definition_verification.md"

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if len(rows) != 21:
    raise ValueError(f"预期21条，实际{len(rows)}条")

required = [
    "候选关系",
    "V1.1关系名称",
    "V1.1英文标识",
    "V1.1定义域",
    "V1.1值域",
    "V1.1语义定义",
    "V1.1使用限制"
]

for field in required:
    if field not in rows[0]:
        raise ValueError(f"缺少字段：{field}")

result = []

for i, row in enumerate(rows, 1):
    item = {
        "审核编号": f"DV{i:03d}",
        "候选关系": row["候选关系"],
        "V1.1关系名称": row["V1.1关系名称"],
        "V1.1英文标识": row["V1.1英文标识"],
        "V1.1定义域": row["V1.1定义域"],
        "V1.1值域": row["V1.1值域"],
        "V1.1语义定义": row["V1.1语义定义"],
        "V1.1使用限制": row["V1.1使用限制"],
        "候选定义域": row["候选定义域"],
        "候选值域": row["候选值域"],
        "候选语义": row["候选语义"],
        "定义域兼容": "待人工核验",
        "值域兼容": "待人工核验",
        "语义重叠": "待人工核验",
        "方向兼容": "待人工核验",
        "使用限制兼容": "待人工核验",
        "最终处理建议": "待确认",
        "审核依据": ""
    }

    result.append(item)

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

lines = [
    "# V1.2战争关系定义逐项核验",
    "",
    f"- 审核记录：{len(result)}条",
    "- 核验依据：V1.1关系Schema原始字段",
    "",
    "## 一、逐项核验",
    ""
]

for row in result:
    lines += [
        f'### {row["审核编号"]}：'
        f'{row["候选关系"]} × {row["V1.1关系名称"]}',
        f'- 英文标识：{row["V1.1英文标识"]}',
        f'- 定义域：{row["V1.1定义域"]}',
        f'- 值域：{row["V1.1值域"]}',
        f'- 语义定义：{row["V1.1语义定义"]}',
        f'- 使用限制：{row["V1.1使用限制"]}',
        f'- 候选定义域：{row["候选定义域"]}',
        f'- 候选值域：{row["候选值域"]}',
        f'- 候选语义：{row["候选语义"]}',
        '- 最终结论：待确认',
        ""
    ]

lines += [
    "## 二、统一核验标准",
    "",
    "1. 定义域是否兼容。",
    "2. 值域是否兼容。",
    "3. 语义是否实质重叠。",
    "4. 关系方向是否一致。",
    "5. 使用限制是否允许该场景。",
    "6. 是否需要扩展现有关系。",
    "7. 是否确有新增关系必要。",
    "",
    "## 三、数据保护",
    "",
    "- 仅读取已有审核表。",
    "- 不修改V1.1。",
    "- 不修改原始JSON。",
    "- 不修改正式知识图谱。",
    "- 不修改训练数据。",
    "- 所有结论保留待确认。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 65)
print("V1.1关系定义逐项核验")
print("=" * 65)
print("审核记录:", len(result))
print("定义域核验: 待人工确认")
print("值域核验: 待人工确认")
print("语义核验: 待人工确认")
print("方向核验: 待人工确认")
print("\n输出:")
print(output)
print(report)
print("\nV1.1未修改")
print("正式知识图谱未修改")
print("训练数据未修改")
