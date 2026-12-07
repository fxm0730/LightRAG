from pathlib import Path
from openpyxl import load_workbook
import csv

schema = Path(
    "/mnt/d/xiangmu/东北民族古代方志知识图谱/"
    "5.Schema设计/V1.1修订版/"
    "东北多民族古代方志知识图谱_Schema设计_V1.1.xlsx"
)

out = Path("experiments/data_audit")
csv_file = out / "event_entity_attribute_audit.csv"
report = out / "event_entity_attribute_report.md"

if not schema.exists():
    raise FileNotFoundError(schema)

wb = load_workbook(
    schema,
    read_only=True,
    data_only=True
)

ws = wb["属性定义"]
rows = list(ws.iter_rows(values_only=True))

headers = [
    str(v).strip() if v is not None else ""
    for v in rows[0]
]

attributes = [
    dict(zip(headers, row))
    for row in rows[1:]
    if any(v is not None for v in row)
]

wb.close()

targets = ["历史事件", "政权/政治实体", "通用"]

selected = []

for item in attributes:
    applicable = str(item.get("适用对象", "") or "").strip()

    if any(target in applicable for target in targets):
        selected.append(item)

if not selected:
    raise ValueError("没有提取到目标属性")

fields = list(selected[0].keys())

with csv_file.open(
    "w", encoding="utf-8-sig", newline=""
) as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(selected)

lines = [
    "# 历史事件与政权实体属性审计",
    "",
    f"- Schema属性总数：{len(attributes)}",
    f"- 本次提取属性：{len(selected)}",
    ""
]

for target in targets:
    subset = [
        r for r in selected
        if target in str(r.get("适用对象", "") or "")
    ]

    lines += [
        f"## {target}",
        "",
        f"属性数量：{len(subset)}",
        ""
    ]

    for item in subset:
        lines += [
            f'### {item.get("属性中文名", "")}',
            f'- 英文名：{item.get("属性英文名", "")}',
            f'- 数据类型：{item.get("数据类型", "")}',
            f'- 必填性：{item.get("必填性", "")}',
            f'- 定义约束：{item.get("定义/约束", "")}',
            f'- 适用范围：{item.get("适用实体/记录", "")}',
            ""
        ]

report.write_text(
    "\n".join(lines),
    encoding="utf-8"
)

print("===== 事件实体属性审计 =====")
print("Schema属性总数:", len(attributes))
print("提取属性:", len(selected))

for target in targets:
    subset = [
        r for r in selected
        if target in str(r.get("适用对象", "") or "")
    ]

    print("\n", target, ":", len(subset), "项")

    for item in subset:
        print(
            item.get("属性中文名"),
            "|",
            item.get("数据类型"),
            "|",
            item.get("定义/约束")
        )

print("\n输出文件:")
print(csv_file)
print(report)

print("\n原始Schema未修改")
print("训练数据未修改")
print("审计完成")
