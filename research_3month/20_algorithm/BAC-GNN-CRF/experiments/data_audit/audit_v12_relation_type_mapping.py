from pathlib import Path
from collections import Counter
from openpyxl import load_workbook
import csv
import re

schema = Path(
    "/mnt/d/xiangmu/东北民族古代方志知识图谱/"
    "5.Schema设计/V1.1修订版/"
    "东北多民族古代方志知识图谱_Schema设计_V1.1.xlsx"
)

base = Path("experiments/data_audit")
matrix = base / "v12_all_22_relation_domain_matrix.csv"

token_output = base / "v12_relation_type_mapping_detail.csv"
risk_output = base / "v12_relation_compatibility_risks.csv"
report = base / "v12_relation_type_mapping_report.md"

if not schema.exists():
    raise FileNotFoundError(schema)

if not matrix.exists():
    raise FileNotFoundError(matrix)

# 读取V1.1实体类型
wb = load_workbook(
    schema,
    read_only=True,
    data_only=True
)

ws = wb["实体类型"]
raw = list(ws.iter_rows(values_only=True))

headers = [
    str(v).strip() if v is not None else ""
    for v in raw[0]
]

entities = [
    dict(zip(headers, row))
    for row in raw[1:]
    if any(v is not None for v in row)
]

wb.close()

entity_map = {
    str(r["实体类型中文名"]).strip():
    str(r["英文标识"]).strip()
    for r in entities
}

if len(entity_map) != 17:
    raise ValueError(
        f"实体类型数量异常：{len(entity_map)}"
    )

# 精确类型名称
exact_map = {
    name: name
    for name in entity_map
}

# 同义名称或简写映射
# 所有非精确映射均保留人工确认标记
alias_map = {
    "民族": "民族",
    "群体": "民族",
    "人物": "人物",
    "地名": "地名/地理实体",
    "地理实体": "地名/地理实体",
    "行政区": "地名/地理实体",
    "事件": "历史事件",
    "政权": "政权/政治实体",
    "国家": "政权/政治实体",
    "组织": "组织/机构",
    "机构": "组织/机构",
    "制度": "历史制度/行政建制",
    "遗址": "遗址/历史建筑",
    "建筑": "遗址/历史建筑",
    "习俗": "文化习俗",
    "信仰": "宗教/信仰",
    "宗教": "宗教/信仰",
    "语言": "语言/文字",
    "文字": "语言/文字",
    "器物": "物质文化/器物",
    "物质文化": "物质文化/器物",
    "称谓": "民族称谓",
    "文献版本": "文献版本",
    "文献": "文献",
    "主张": "历史解释主张",
    "概念": "概念/主题",
}

# 特殊集合
all_entities = set(entity_map)


def parse_types(value):
    value = str(value or "").strip()

    if not value:
        return []

    if value == "各类知识实体":
        return [
            {
                "原始类型": value,
                "规范类型": name,
                "映射方式": "全实体类型展开",
                "英文标识": entity_map[name],
                "状态": "需确认适用范围"
            }
            for name in sorted(all_entities)
        ]

    parts = [
        p.strip()
        for p in re.split(r"[/、,，;；]+", value)
        if p.strip()
    ]

    result = []
    i = 0

    while i < len(parts):
        matched = None
        matched_end = i + 1

        # 优先匹配完整的复合实体类型
        for j in range(len(parts), i, -1):
            candidate = "/".join(parts[i:j])

            if candidate in exact_map:
                matched = candidate
                matched_end = j
                break

        if matched:
            result.append({
                "原始类型": "/".join(parts[i:matched_end]),
                "规范类型": matched,
                "映射方式": "精确匹配",
                "英文标识": entity_map[matched],
                "状态": "通过"
            })
            i = matched_end
            continue

        token = parts[i]

        if token in exact_map:
            canonical = token
            method = "精确匹配"
            status = "通过"
        elif token in alias_map:
            canonical = alias_map[token]
            method = "别名映射"
            status = "待人工确认"
        else:
            canonical = ""
            method = "未映射"
            status = "需处理"

        result.append({
            "原始类型": token,
            "规范类型": canonical,
            "映射方式": method,
            "英文标识": entity_map.get(canonical, ""),
            "状态": status
        })

        i += 1

    return result


with matrix.open(
    encoding="utf-8-sig",
    newline=""
) as f:
    relations = list(csv.DictReader(f))

if len(relations) != 22:
    raise ValueError(
        f"预期22类关系，实际{len(relations)}类"
    )

detail = []
risks = []

for relation in relations:

    name = relation["关系名称"]
    english = relation["英文标识"]

    domain = parse_types(
        relation["V1.1定义域"]
    )

    range_types = parse_types(
        relation["V1.1值域"]
    )

    if not domain or not range_types:
        raise ValueError(
            f"{name}存在空定义域或值域"
        )

    for side, items in [
        ("主体/定义域", domain),
        ("客体/值域", range_types)
    ]:
        for item in items:
            detail.append({
                "关系名称": name,
                "英文标识": english,
                "检查位置": side,
                **item
            })

    unmapped = [
        x for x in domain + range_types
        if x["映射方式"] == "未映射"
    ]

    alias_count = sum(
        x["映射方式"] == "别名映射"
        for x in domain + range_types
    )

    expansion = any(
        x["映射方式"] == "全实体类型展开"
        for x in domain + range_types
    )

    if unmapped:
        level = "高"
        conclusion = "存在未映射类型"

    elif expansion:
        level = "中"
        conclusion = "存在宽泛定义域，需要核验"

    elif alias_count:
        level = "中"
        conclusion = "存在非精确类型映射"

    else:
        level = "低"
        conclusion = "实体类型精确匹配"

    if name == "参与":
        v12 = "重点修改候选"
    else:
        v12 = "原则上保持V1.1，完成回归验证"

    risks.append({
        "关系名称": name,
        "英文标识": english,
        "原始定义域": relation["V1.1定义域"],
        "原始值域": relation["V1.1值域"],
        "定义域映射类型数": len(domain),
        "值域映射类型数": len(range_types),
        "别名映射数量": alias_count,
        "未映射数量": len(unmapped),
        "风险等级": level,
        "初步审计结论": conclusion,
        "V1.2处理建议": v12,
        "最终人工结论": "待人工确认"
    })

def save_csv(path, rows):
    if not rows:
        raise ValueError(f"输出数据为空：{path}")

    with path.open(
        "w", encoding="utf-8-sig", newline=""
    ) as f:
        writer = csv.DictWriter(
            f,
            fieldnames=list(rows[0].keys())
        )
        writer.writeheader()
        writer.writerows(rows)

save_csv(token_output, detail)
save_csv(risk_output, risks)

risk_counts = Counter(
    r["风险等级"] for r in risks
)

method_counts = Counter(
    r["映射方式"] for r in detail
)

lines = [
    "# V1.2全部22类关系实体类型映射审计报告",
    "",
    "## 一、审计规模",
    "",
    f"- 实体类型：{len(entities)}类",
    f"- 关系类型：{len(relations)}类",
    f"- 定义域和值域映射明细：{len(detail)}项",
    "",
    "## 二、风险统计",
    ""
]

for key in ["高", "中", "低"]:
    lines.append(
        f"- {key}风险：{risk_counts.get(key, 0)}类"
    )

lines += [
    "",
    "## 三、类型映射统计",
    ""
]

for key, value in method_counts.items():
    lines.append(f"- {key}：{value}项")

lines += [
    "",
    "## 四、22类关系逐项审计",
    ""
]

for r in risks:
    lines += [
        f'### {r["关系名称"]}（{r["英文标识"]}）',
        f'- 定义域：{r["原始定义域"]}',
        f'- 值域：{r["原始值域"]}',
        f'- 定义域映射类型数：{r["定义域映射类型数"]}',
        f'- 值域映射类型数：{r["值域映射类型数"]}',
        f'- 别名映射：{r["别名映射数量"]}',
        f'- 未映射：{r["未映射数量"]}',
        f'- 风险等级：{r["风险等级"]}',
        f'- 初步结论：{r["初步审计结论"]}',
        f'- V1.2建议：{r["V1.2处理建议"]}',
        ""
    ]

lines += [
    "## 五、审计边界",
    "",
    "- 别名映射不代表正式Schema修改。",
    "- 群体、行政区、建筑等映射需要人工核实语义边界。",
    "- 各类知识实体不能未经审查直接等同全部实体类型。",
    "- 不自动修改关系定义域和值域。",
    "- 不修改V1.1原始文件。",
    "- 不修改训练数据和知识图谱。",
    "",
    "## 六、输出文件",
    "",
    f"- {token_output.name}",
    f"- {risk_output.name}",
    f"- {report.name}"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 65)
print("V1.2关系实体类型映射审计")
print("=" * 65)

print("实体类型:", len(entities))
print("关系类型:", len(relations))
print("映射明细:", len(detail))

print("\n风险统计:")
for key in ["高", "中", "低"]:
    print(key, risk_counts.get(key, 0))

print("\n映射方式统计:")
for key, value in method_counts.items():
    print(key, value)

print("\n逐关系风险:")
for r in risks:
    print(
        r["关系名称"],
        "|",
        r["风险等级"],
        "|",
        r["初步审计结论"]
    )

print("\n输出文件:")
print(token_output)
print(risk_output)
print(report)

print("\nV1.1未修改")
print("知识图谱未修改")
print("训练数据未修改")
print("验收：映射审计文件生成完成，等待人工复核")
