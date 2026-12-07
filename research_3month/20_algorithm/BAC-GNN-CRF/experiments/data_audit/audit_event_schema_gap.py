from pathlib import Path
from openpyxl import load_workbook
import csv

base = Path(
    "/mnt/d/xiangmu/东北民族古代方志知识图谱/"
    "5.Schema设计/V1.1修订版"
)

schema = base / "东北多民族古代方志知识图谱_Schema设计_V1.1.xlsx"

out = Path("experiments/data_audit")
csv_file = out / "event_schema_gap_inventory.csv"
report = out / "event_schema_gap_report.md"

if not schema.exists():
    raise FileNotFoundError(schema)

wb = load_workbook(
    schema,
    read_only=True,
    data_only=True
)

def read_sheet(name):
    ws = wb[name]
    rows = list(ws.iter_rows(values_only=True))
    headers = [
        str(v).strip() if v is not None else ""
        for v in rows[0]
    ]
    return [
        dict(zip(headers, row))
        for row in rows[1:]
        if any(v is not None for v in row)
    ]

entities = read_sheet("实体类型")
relations = read_sheet("关系类型")
rules = read_sheet("校验规则")

wb.close()

entity_names = {
    str(r.get("实体类型中文名", "")).strip()
    for r in entities
}

relation_map = {
    str(r.get("关系名称中文", "")).strip(): r
    for r in relations
}

# 重点检查事件、国家、政权及组织类型
keywords = [
    "历史事件", "战争", "军事", "国家",
    "政权", "组织", "机构", "民族",
    "地名", "地理实体"
]

selected = []

for row in entities:
    name = str(row.get("实体类型中文名", "")).strip()
    definition = str(row.get("定义", "") or "")

    if any(k in name + definition for k in keywords):
        selected.append({
            "检查对象": name,
            "定义": definition,
            "使用边界": row.get("使用边界", ""),
            "检查结果": "待人工判断"
        })

# 检查事件相关关系
relation_selected = []

for name, row in relation_map.items():
    if name in ["参与", "发生于", "记载于", "管辖", "设立"]:
        relation_selected.append(row)

fields = list(selected[0].keys())

with csv_file.open(
    "w", encoding="utf-8-sig", newline=""
) as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(selected)

lines = [
    "# Schema V1.1事件建模缺口审计",
    "",
    "## 一、Schema实体类型总数",
    "",
    f"- 实体类型：{len(entities)}类",
    f"- 关系类型：{len(relations)}类",
    "",
    "## 二、相关实体类型"
]

for row in selected:
    lines += [
        "",
        f'### {row["检查对象"]}',
        f'- 定义：{row["定义"]}',
        f'- 使用边界：{row["使用边界"]}'
    ]

lines += [
    "",
    "## 三、相关关系定义"
]

for row in relation_selected:
    lines += [
        "",
        f'### {row.get("关系名称中文")}',
        f'- 英文标识：{row.get("英文标识")}',
        f'- 定义域：{row.get("主体类型/定义域")}',
        f'- 值域：{row.get("客体类型/值域")}',
        f'- 语义：{row.get("语义定义")}',
        f'- 使用限制：{row.get("使用限制")}'
    ]

lines += [
    "",
    "## 四、校验规则",
    ""
]

for row in rules:
    lines.append(
        f'- {row.get("规则编号")} '
        f'{row.get("规则名称")}：{row.get("规则内容")}'
    )

lines += [
    "",
    "## 五、待研究问题",
    "",
    "1. 是否已有国家或政权实体类型？",
    "2. 是否已有历史事件实体类型？",
    "3. 参与关系是否支持国家或政权作为主体？",
    "4. 是否支持多方参与同一战争事件？",
    "5. 是否需要区分进攻方、被攻击方和参战方？",
    "6. 战争时间、地点及文献证据如何关联？",
    "",
    "本次仅做结构审计，不新增实体类型或关系类型。",
    "Schema原文件、训练数据和原始知识图谱均未修改。",
    "",
    "## 六、输出文件",
    "",
    f"- {csv_file.name}",
    f"- {report.name}"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("===== 事件Schema缺口审计 =====")
print("实体类型:", len(entities))
print("关系类型:", len(relations))
print("重点实体:", len(selected))
print("重点关系:", len(relation_selected))

print("\n相关实体类型:")
for r in selected:
    print(r["检查对象"], r["定义"])

print("\n输出文件:")
print(csv_file)
print(report)

print("\nSchema未修改")
print("训练数据未修改")
print("原始数据未修改")
print("审计完成")
