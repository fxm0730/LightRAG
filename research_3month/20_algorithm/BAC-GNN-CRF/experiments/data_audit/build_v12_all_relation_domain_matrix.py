from pathlib import Path
from openpyxl import load_workbook
import csv

schema = Path(
    "/mnt/d/xiangmu/东北民族古代方志知识图谱/"
    "5.Schema设计/V1.1修订版/"
    "东北多民族古代方志知识图谱_Schema设计_V1.1.xlsx"
)

base = Path("experiments/data_audit")
output = base / "v12_all_22_relation_domain_matrix.csv"
report = base / "v12_all_22_relation_domain_report.md"

wb = load_workbook(
    schema,
    read_only=True,
    data_only=True
)

ws = wb["关系类型"]
rows = list(ws.iter_rows(values_only=True))

headers = [
    str(v).strip() if v is not None else ""
    for v in rows[0]
]

relations = [
    dict(zip(headers, row))
    for row in rows[1:]
    if any(v is not None for v in row)
]

wb.close()

if len(relations) != 22:
    raise ValueError(
        f"关系定义数量异常：预期22，实际{len(relations)}"
    )

result = []

for index, item in enumerate(relations, 1):
    name = item.get("关系名称中文", "")
    domain = item.get("主体类型/定义域", "")
    range_type = item.get("客体类型/值域", "")

    result.append({
        "序号": index,
        "关系名称": name,
        "英文标识": item.get("英文标识", ""),
        "V1.1定义域": domain,
        "V1.1值域": range_type,
        "语义定义": item.get("语义定义", ""),
        "使用限制": item.get("使用限制", ""),
        "V1.2是否涉及修改": (
            "是" if str(name).strip() == "参与" else "待评估"
        ),
        "V1.2修改建议": (
            "评估扩展为四类主体"
            if str(name).strip() == "参与"
            else "保持V1.1定义，完成兼容性验证"
        ),
        "最终审查状态": "待人工确认"
    })

with output.open(
    "w", encoding="utf-8-sig", newline=""
) as f:
    writer = csv.DictWriter(
        f, fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

lines = [
    "# Schema V1.2全部22类关系定义域和值域审计",
    "",
    f"- 关系总数：{len(result)}",
    "- 审计依据：V1.1关系类型工作表",
    "",
    "## 一、关系定义清单",
    ""
]

for r in result:
    lines += [
        f'### {r["序号"]}. {r["关系名称"]}',
        f'- 英文标识：{r["英文标识"]}',
        f'- 定义域：{r["V1.1定义域"]}',
        f'- 值域：{r["V1.1值域"]}',
        f'- 语义：{r["语义定义"]}',
        f'- 使用限制：{r["使用限制"]}',
        f'- V1.2建议：{r["V1.2修改建议"]}',
        ""
    ]

lines += [
    "## 二、专项检查",
    "",
    "1. 检查定义域是否包含多个实体类型。",
    "2. 检查值域是否包含多个实体类型。",
    "3. 检查定义域和值域是否存在空值。",
    "4. 检查参与关系是否需要扩展。",
    "5. 检查其他21类关系是否受到V04修改影响。",
    "",
    "## 三、审计边界",
    "",
    "- 不自动修改任何关系定义。",
    "- 不修改V1.1 Excel。",
    "- 不修改训练数据。",
    "- 不修改正式知识图谱。",
    "- 所有V1.2修改建议等待验证。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("===== V1.2全部关系定义域和值域审计 =====")
print("关系总数:", len(result))

for r in result:
    print(
        r["关系名称"],
        "| 定义域:", r["V1.1定义域"],
        "| 值域:", r["V1.1值域"]
    )

print("\n输出文件:")
print(output)
print(report)

print("\nV1.1未修改")
print("训练数据未修改")
print("知识图谱未修改")
print("审计完成")
