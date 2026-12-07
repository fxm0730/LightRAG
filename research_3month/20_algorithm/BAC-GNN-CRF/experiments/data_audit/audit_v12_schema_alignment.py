from pathlib import Path
from openpyxl import load_workbook
import csv

schema = Path(
    "/mnt/d/xiangmu/东北民族古代方志知识图谱/"
    "5.Schema设计/V1.1修订版/"
    "东北多民族古代方志知识图谱_Schema设计_V1.1.xlsx"
)

out = Path("experiments/data_audit")
report = out / "v12_schema_alignment_report.md"
csv_file = out / "v12_schema_alignment.csv"

if not schema.exists():
    raise FileNotFoundError(schema)

wb = load_workbook(
    schema,
    read_only=True,
    data_only=True
)

def read_records(name):
    ws = wb[name]
    rows = list(ws.iter_rows(values_only=True))

    if not rows:
        raise ValueError(f"{name}工作表为空")

    headers = [
        str(v).strip() if v is not None else ""
        for v in rows[0]
    ]

    return [
        dict(zip(headers, row))
        for row in rows[1:]
        if any(v is not None for v in row)
    ]

def read_template_headers(name):
    ws = wb[name]

    for row in ws.iter_rows(values_only=True):
        fields = [
            str(v).strip()
            for v in row
            if v is not None and str(v).strip()
        ]

        if fields:
            return fields

    raise ValueError(f"{name}没有找到模板字段")

try:
    entities = read_records("实体类型")
    relations = read_records("关系类型")

    # 模板只有字段表头，不要求存在数据行
    template_fields = read_template_headers("关系事实模板")

    entity_map = {
        str(r.get("英文标识", "")).strip():
        str(r.get("实体类型中文名", "")).strip()
        for r in entities
    }

    relation = [
        r for r in relations
        if str(r.get("英文标识", "")).strip()
        == "PARTICIPATED_IN"
    ]

    if len(relation) != 1:
        raise ValueError(
            f"参与关系定义数量异常：{len(relation)}"
        )

    relation = relation[0]

finally:
    wb.close()

proposed_subjects = {
    "Person",
    "EthnicGroup",
    "PoliticalEntity",
    "Organization"
}

results = []

for entity_type in sorted(proposed_subjects):
    exists = entity_type in entity_map

    results.append({
        "检查项目": "参与主体实体类型",
        "检查对象": entity_type,
        "V1.1实际状态": "存在" if exists else "不存在",
        "V1.2设计状态": "候选允许",
        "审计结论": "通过" if exists else "需修订"
    })

exists = "HistoricalEvent" in entity_map

results.append({
    "检查项目": "参与关系客体",
    "检查对象": "HistoricalEvent",
    "V1.1实际状态": "存在" if exists else "不存在",
    "V1.2设计状态": "历史事件",
    "审计结论": "通过" if exists else "需修订"
})

results.append({
    "检查项目": "参与关系定义域",
    "检查对象": relation.get("主体类型/定义域", ""),
    "V1.1实际状态": relation.get("主体类型/定义域", ""),
    "V1.2设计状态": "四类参与主体",
    "审计结论": "需要版本扩展"
})

results.append({
    "检查项目": "事件角色字段",
    "检查对象": "event_participant_role",
    "V1.1实际状态":
        "存在" if "event_participant_role" in template_fields
        else "不存在",
    "V1.2设计状态": "建议新增",
    "审计结论": "已存在" if
        "event_participant_role" in template_fields
        else "需要版本扩展"
})

with csv_file.open(
    "w", encoding="utf-8-sig", newline=""
) as f:
    writer = csv.DictWriter(
        f,
        fieldnames=list(results[0].keys())
    )
    writer.writeheader()
    writer.writerows(results)

lines = [
    "# V1.2真实Schema兼容性审计",
    "",
    f"- V1.1实体类型：{len(entities)}类",
    f"- V1.1关系类型：{len(relations)}类",
    f"- V1.1关系事实模板字段：{len(template_fields)}项",
    "",
    "## 一、参与主体核验",
    ""
]

for r in results:
    lines.append(
        f'- {r["检查项目"]} | {r["检查对象"]} | '
        f'{r["V1.1实际状态"]} | {r["审计结论"]}'
    )

lines += [
    "",
    "## 二、V1.1参与关系原始定义",
    "",
    f'- 主体：{relation.get("主体类型/定义域")}',
    f'- 客体：{relation.get("客体类型/值域")}',
    f'- 语义：{relation.get("语义定义")}',
    f'- 使用限制：{relation.get("使用限制")}',
    "",
    "## 三、V1.1关系事实模板字段",
    ""
]

for i, field in enumerate(template_fields, 1):
    lines.append(f"{i}. {field}")

lines += [
    "",
    "## 四、审计结论",
    "",
    "- 实体类型与关系类型读取实际数据行。",
    "- 关系事实模板直接读取字段表头。",
    "- 不将空数据模板误判为缺失工作表。",
    "- V1.1原文件未修改。",
    "- 训练数据未修改。",
    "- 知识图谱未修改。",
    "- V1.2仍为候选设计。",
    "",
    f"- 明细文件：{csv_file.name}"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 65)
print("V1.2真实Schema兼容性审计")
print("=" * 65)

print("实体类型:", len(entities))
print("关系类型:", len(relations))
print("关系事实模板字段:", len(template_fields))

print("\n参与主体核验:")

for r in results:
    print(
        r["检查对象"],
        "|",
        r["V1.1实际状态"],
        "|",
        r["审计结论"]
    )

print("\n参与关系定义域:", relation.get("主体类型/定义域"))
print("参与关系值域:", relation.get("客体类型/值域"))

print("\n模板字段:")
for field in template_fields:
    print("-", field)

print("\n输出文件:")
print(report)
print(csv_file)

print("\nV1.1未修改")
print("训练数据未修改")
print("知识图谱未修改")
print("审计完成")
