from pathlib import Path
import csv
import re
from collections import defaultdict, Counter

base = Path("experiments/data_audit")

source = base / "v12_warfare_entity_disambiguation_review.csv"

output = base / "v12_warfare_context_adjudication.csv"
report = base / "v12_warfare_context_adjudication.md"

def normalize(text):
    return re.sub(r"\s+", "", str(text or ""))

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if len(rows) != 75:
    raise ValueError(f"预期75条记录，实际{len(rows)}条")

groups = defaultdict(list)

for row in rows:
    key = (
        row["实体名称"],
        normalize(row["原文"])
    )
    groups[key].append(row)

result = []

for index, ((name, text), items) in enumerate(
    sorted(groups.items()), 1
):
    types = sorted({
        r["原始实体类型"] for r in items
    })

    relations = sorted({
        r["原始关系"] for r in items
    })

    datasets = sorted({
        r["数据集"] for r in items
    })

    triples = sorted({
        f'{r["原始主体"]}—{r["原始关系"]}—{r["原始客体"]}'
        for r in items
    })

    locators = sorted({
        f'{r["来源文件"]}:{r["来源行号"]}'
        for r in items
    })

    if types == ["LOC"]:
        priority = "优先审核：地理指称"
    elif types == ["ORG"]:
        priority = "优先审核：政治实体与组织区分"
    else:
        priority = "重点审核：类型冲突"

    result.append({
        "语境审核编号": f"CA{index:03d}",
        "实体名称": name,
        "原始类型": ";".join(types),
        "原始记录数量": len(items),
        "涉及数据集": ";".join(datasets),
        "原始关系": ";".join(relations),
        "原始三元组": "；".join(triples),
        "来源定位": ";".join(locators),
        "审核优先级": priority,
        "实际历史指称": "待人工判断",
        "候选Schema类型": "待人工判断",
        "是否独立实体": "待人工判断",
        "是否与其他同名实体合并": "待人工判断",
        "实体消歧依据": "",
        "最终审核结论": "待确认"
    })

if len(result) != 57:
    raise ValueError(
        f"预期57组语境，实际{len(result)}组"
    )

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f, fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

counts = Counter(r["实体名称"] for r in result)
type_counts = Counter(r["原始类型"] for r in result)
priority_counts = Counter(r["审核优先级"] for r in result)

lines = [
    "# V1.2战争候选实体语境级人工审核报告",
    "",
    f"- 原始记录：{len(rows)}条",
    f"- 独立语境审核单元：{len(result)}组",
    "",
    "## 一、实体语境数量",
    ""
]

for name in ["魏", "赵", "中山"]:
    lines.append(f"- {name}：{counts[name]}组")

lines += [
    "",
    "## 二、类型分布",
    ""
]

for name, count in type_counts.items():
    lines.append(f"- {name}：{count}组")

lines += [
    "",
    "## 三、人工审核清单",
    ""
]

for r in result:
    lines += [
        f'### {r["语境审核编号"]}：{r["实体名称"]}',
        f'- 原始类型：{r["原始类型"]}',
        f'- 原始记录数量：{r["原始记录数量"]}',
        f'- 原始关系：{r["原始关系"]}',
        f'- 三元组：{r["原始三元组"]}',
        f'- 来源：{r["来源定位"]}',
        f'- 审核优先级：{r["审核优先级"]}',
        f'- 原文：{r["原始三元组"]}',
        '- 最终结论：待确认',
        ""
    ]

lines += [
    "## 四、审核规则",
    "",
    "1. 判断具体名称在原文中的指称。",
    "2. 区分国家、王朝、政权与历史地域。",
    "3. 区分政治实体与组织机构。",
    "4. 不以ORG标签直接认定PoliticalEntity。",
    "5. 不以LOC标签直接认定Place。",
    "6. 同名不等于同一实体。",
    "7. 不同历史时期可能存在名称指称变化。",
    "8. 重复语境不作为独立证据重复计数。",
    "",
    "## 五、数据保护",
    "",
    "- 原始75条审核记录保留。",
    "- 原始JSON不修改。",
    "- V1.1不修改。",
    "- 正式知识图谱不修改。",
    "- 训练数据不修改。",
    "- 最终人工审核结论全部待确认。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 65)
print("V1.2语境级实体消歧审核")
print("=" * 65)
print("原始记录:", len(rows))
print("语境审核单元:", len(result))

for name in ["魏", "赵", "中山"]:
    print(name, counts[name], "组")

print("\n类型分布:")
for name, count in type_counts.items():
    print(name, count)

print("\n审核优先级:")
for name, count in priority_counts.items():
    print(name, count)

print("\n输出文件:")
print(output)
print(report)

print("\n原始数据未修改")
print("V1.1未修改")
print("知识图谱未修改")
print("训练数据未修改")
