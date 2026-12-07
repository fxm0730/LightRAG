from pathlib import Path
import csv

base = Path("experiments/data_audit")

source = base / "schema_v11_relation_compliance.csv"
mapping_file = base / "schema_v11_relation_mapping_review.csv"

schema_file = Path(
    "/mnt/d/xiangmu/东北民族古代方志知识图谱/"
    "5.Schema设计/V1.1修订版/"
    "东北多民族古代方志知识图谱_Schema设计_V1.1.xlsx"
)

output = base / "schema_v11_relation_mapping_detail_94.csv"
report = base / "schema_v11_relation_mapping_detail_report.md"

def load_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

rows = load_csv(source)
mappings = load_csv(mapping_file)

if len(rows) != 94:
    raise ValueError(f"审计源应为94条，实际{len(rows)}条")

mapping_map = {
    r["原始关系标签"]: r for r in mappings
}

# 读取主Schema的22类关系定义
from openpyxl import load_workbook

wb = load_workbook(
    schema_file,
    read_only=True,
    data_only=True
)

ws = wb["关系类型"]
values = list(ws.iter_rows(values_only=True))
headers = [str(x).strip() if x is not None else ""
           for x in values[0]]

schema_map = {}

for values_row in values[1:]:
    item = dict(zip(headers, values_row))
    name = str(item.get("关系名称中文") or "").strip()
    if name:
        schema_map[name] = item

wb.close()

# 逐条展开，不做自动映射
detail = []

for index, row in enumerate(rows, 1):
    predicate = row["关系"]
    mapping = mapping_map.get(predicate, {})

    candidate = mapping.get("候选Schema关系", "")
    definition = schema_map.get(candidate, {})

    if definition:
        schema_status = "候选关系已定义"
        domain = definition.get("主体类型/定义域", "")
        range_type = definition.get("客体类型/值域", "")
        meaning = definition.get("语义定义", "")
        restriction = definition.get("使用限制", "")
        level = definition.get("级别", "")
    else:
        schema_status = "无直接对应定义"
        domain = ""
        range_type = ""
        meaning = ""
        restriction = ""
        level = ""

    detail.append({
        "序号": index,
        "审查组": row["审查组"],
        "复核编号组": row["复核编号组"],
        "数据集合": row["数据集合"],
        "主体": row["主体"],
        "原始关系": predicate,
        "客体": row["客体"],
        "出现次数统计": mapping.get("出现次数", ""),
        "映射分类": mapping.get("映射分类", ""),
        "候选Schema关系": candidate,
        "Schema定义状态": schema_status,
        "Schema定义域": domain,
        "Schema值域": range_type,
        "Schema语义": meaning,
        "Schema使用限制": restriction,
        "Schema级别": level,
        "实体类型核验": "待核验",
        "语义映射结论": "待人工确认",
        "数据修正状态": "未修改"
    })

if len(detail) != 94:
    raise ValueError("逐条展开数量异常")

fields = list(detail[0].keys())

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(detail)

# 统计
from collections import Counter

predicate_counts = Counter(r["原始关系"] for r in detail)
status_counts = Counter(r["Schema定义状态"] for r in detail)

lines = [
    "# Schema V1.1关系映射逐条核验报告",
    "",
    "## 一、数据范围",
    "",
    f"- 原始三元组：{len(rows)}条",
    f"- 不同关系标签：{len(predicate_counts)}类",
    f"- 主Schema关系定义：{len(schema_map)}类",
    "",
    "## 二、关系标签频次",
    ""
]

for name, count in predicate_counts.most_common():
    lines.append(f"- {name}：{count}条")

lines += [
    "",
    "## 三、候选定义状态",
    ""
]

for name, count in status_counts.items():
    lines.append(f"- {name}：{count}条")

lines += [
    "",
    "## 四、审计边界",
    "",
    "- 本表逐条保留原始主体、关系、客体。",
    "- 候选关系不等于最终映射关系。",
    "- 必须核验主体和客体实体类型。",
    "- 必须核验关系语义、方向和原文依据。",
    "- 不将职官直接等同于组织机构。",
    "- 不将亲属关系、别名关系强行映射为其他关系。",
    "- 不自动修改训练数据或Schema。",
    "",
    "## 五、输出文件",
    "",
    f"- {output.name}",
    f"- {report.name}"
]

report.write_text("\n".join(lines) + "\n", encoding="utf-8")

print("===== 94条关系逐条展开 =====")
print("三元组总数:", len(detail))
print("关系标签种类:", len(predicate_counts))
print("Schema关系定义数:", len(schema_map))

print("\n候选定义状态:")
for name, count in status_counts.items():
    print(name, count)

print("\n输出文件:")
print(output)
print(report)

print("\n最终映射仍待人工确认")
print("原始审计文件未修改")
print("训练数据未修改")
print("Schema未修改")
print("验收:", "通过" if len(detail) == 94 else "未通过")
