from pathlib import Path
from collections import Counter
from openpyxl import load_workbook
import csv
import re
import ast

project = Path.cwd()
audit = project / "experiments/data_audit"

schema_dir = Path(
    "/mnt/d/xiangmu/东北民族古代方志知识图谱/"
    "5.Schema设计"
)

main_file = (
    schema_dir / "V1.1修订版" /
    "东北多民族古代方志知识图谱_Schema设计_V1.1.xlsx"
)

entity_file = (
    schema_dir / "V1.1修订版" /
    "实体类型定义表_V1.1.xlsx"
)

relation_file = (
    schema_dir / "V1.1修订版" /
    "关系类型定义表_V1.1.xlsx"
)

review_file = (
    audit / "manual_review_highrisk_assistant_review.csv"
)

output_csv = audit / "schema_v11_relation_compliance.csv"
output_report = audit / "schema_v11_consistency_report.md"

for path in [main_file, entity_file, relation_file, review_file]:
    if not path.exists():
        raise FileNotFoundError(path)

def read_sheet(path, sheet_name):
    wb = load_workbook(
        path, read_only=True, data_only=True
    )
    ws = wb[sheet_name]
    values = list(ws.iter_rows(values_only=True))
    wb.close()

    if not values:
        return []

    headers = [
        str(x).strip() if x is not None else ""
        for x in values[0]
    ]

    return [
        dict(zip(headers, row))
        for row in values[1:]
        if any(x is not None for x in row)
    ]

# 1. 读取主Schema
main_entities = read_sheet(main_file, "实体类型")
main_relations = read_sheet(main_file, "关系类型")
main_attributes = read_sheet(main_file, "属性定义")

# 2. 读取独立辅助表
standalone_entities = read_sheet(entity_file, "Sheet1")
standalone_relations = read_sheet(relation_file, "Sheet1")

main_entity_names = {
    str(r.get("实体类型中文名", "")).strip()
    for r in main_entities
    if r.get("实体类型中文名")
}

standalone_entity_names = {
    str(r.get("实体类型", "")).strip()
    for r in standalone_entities
    if r.get("实体类型")
}

main_predicates = {
    str(r.get("关系名称中文", "")).strip():
    r for r in main_relations
    if r.get("关系名称中文")
}

main_predicates_en = {
    str(r.get("英文标识", "")).strip():
    r for r in main_relations
    if r.get("英文标识")
}

standalone_predicates = {
    str(r.get("关系名称", "")).strip()
    for r in standalone_relations
    if r.get("关系名称")
}

# 3. 读取19组高风险记录
with review_file.open(
    encoding="utf-8-sig", newline=""
) as f:
    review_rows = list(csv.DictReader(f))

if len(review_rows) != 19:
    raise ValueError(
        f"预期19组，实际{len(review_rows)}组"
    )

def extract_triples(value):
    result = []

    pattern = re.compile(
        r'R\d{3}:\s*(\[[\s\S]*?\])(?=\s*\|\||$)'
    )

    for match in pattern.finditer(value or ""):
        try:
            triples = ast.literal_eval(match.group(1))
        except (ValueError, SyntaxError) as exc:
            raise ValueError(
                f"三元组解析失败: {match.group(0)}"
            ) from exc

        if not isinstance(triples, list):
            raise ValueError("三元组结构不是列表")

        for triple in triples:
            if not isinstance(triple, tuple) or len(triple) != 3:
                raise ValueError(f"异常三元组: {triple}")

            result.append(triple)

    return result

audit_rows = []

for group in review_rows:
    group_id = group["审查组编号"]
    ids = group["复核编号组"]

    for side in ["A集合三元组", "B集合三元组"]:
        triples = extract_triples(group.get(side, ""))

        for subject, predicate, obj in triples:
            predicate = str(predicate).strip()

            if predicate in main_predicates:
                definition = main_predicates[predicate]
                status = "主Schema已定义"
                domain = definition.get("主体类型/定义域", "")
                range_type = definition.get("客体类型/值域", "")
                restriction = definition.get("使用限制", "")

            elif predicate in main_predicates_en:
                definition = main_predicates_en[predicate]
                status = "主Schema已定义"
                domain = definition.get("主体类型/定义域", "")
                range_type = definition.get("客体类型/值域", "")
                restriction = definition.get("使用限制", "")

            else:
                status = "主Schema未定义"
                domain = ""
                range_type = ""
                restriction = ""

            audit_rows.append({
                "审查组": group_id,
                "复核编号组": ids,
                "数据集合": side,
                "主体": subject,
                "关系": predicate,
                "客体": obj,
                "Schema谓词状态": status,
                "允许主体类型": domain,
                "允许客体类型": range_type,
                "Schema使用限制": restriction,
                "主体客体类型核验": "待实体类型登记表核验"
            })

if not audit_rows:
    raise ValueError("未提取到任何三元组")

# 4. 统计
predicate_counts = Counter(
    r["关系"] for r in audit_rows
)

undefined_counts = Counter(
    r["关系"]
    for r in audit_rows
    if r["Schema谓词状态"] == "主Schema未定义"
)

defined_counts = Counter(
    r["关系"]
    for r in audit_rows
    if r["Schema谓词状态"] == "主Schema已定义"
)

# 5. 输出逐条核验表
fields = list(audit_rows[0].keys())

with output_csv.open(
    "w", encoding="utf-8-sig", newline=""
) as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(audit_rows)

# 6. 输出版本差异报告
lines = [
    "# Schema V1.1一致性及高风险关系审计",
    "",
    "## 一、审计范围",
    "",
    f"- 主Schema实体类型：{len(main_entity_names)}类",
    f"- 主Schema属性定义：{len(main_attributes)}项",
    f"- 主Schema关系定义：{len(main_predicates)}类",
    f"- 独立实体类型表：{len(standalone_entity_names)}类",
    f"- 独立关系类型表：{len(standalone_predicates)}类",
    f"- 高风险审查组：{len(review_rows)}组",
    f"- 本次提取三元组：{len(audit_rows)}条",
    "",
    "## 二、实体类型版本差异",
    "",
    "主文件有、独立表没有：",
]

for name in sorted(main_entity_names - standalone_entity_names):
    lines.append(f"- {name}")

lines += [
    "",
    "独立表有、主文件没有："
]

for name in sorted(standalone_entity_names - main_entity_names):
    lines.append(f"- {name}")

lines += [
    "",
    "## 三、关系定义版本差异",
    "",
    "主文件有、独立表没有："
]

for name in sorted(set(main_predicates) - standalone_predicates):
    lines.append(f"- {name}")

lines += [
    "",
    "独立表有、主文件没有："
]

for name in sorted(standalone_predicates - set(main_predicates)):
    lines.append(f"- {name}")

lines += [
    "",
    "## 四、高风险三元组关系核验",
    "",
    f"- 已定义关系出现次数：{sum(defined_counts.values())}",
    f"- 未定义关系出现次数：{sum(undefined_counts.values())}",
    "",
    "### 已定义关系"
]

for name, count in defined_counts.most_common():
    lines.append(f"- {name}：{count}次")

lines += [
    "",
    "### 主Schema未定义关系"
]

for name, count in undefined_counts.most_common():
    lines.append(f"- {name}：{count}次")

lines += [
    "",
    "## 五、质量限制",
    "",
    "- 谓词存在不代表三元组语义正确。",
    "- 主体、客体类型仍需结合实体登记表核验。",
    "- 未定义关系暂不自动映射到其他关系。",
    "- 不自动修复或删除任何三元组。",
    "- 本次审计不修改训练数据和Schema原文件。",
    "",
    "## 六、输出文件",
    "",
    f"- {output_csv.name}",
    f"- {output_report.name}"
]

output_report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("===== Schema V1.1一致性审计 =====")
print("主Schema实体类型:", len(main_entity_names))
print("主Schema关系类型:", len(main_predicates))
print("主Schema属性定义:", len(main_attributes))
print("高风险审查组:", len(review_rows))
print("提取三元组:", len(audit_rows))

print("\n已定义关系:")
for k, v in defined_counts.most_common():
    print(k, v)

print("\n未定义关系:")
for k, v in undefined_counts.most_common():
    print(k, v)

print("\n输出文件:")
print(output_csv)
print(output_report)

print("\n原始文件未修改")
print("训练数据未修改")
print("Schema未修改")
print("审计完成")
