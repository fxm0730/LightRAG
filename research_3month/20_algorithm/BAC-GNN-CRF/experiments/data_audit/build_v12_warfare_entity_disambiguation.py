from pathlib import Path
import csv
import re
import hashlib
from collections import Counter, defaultdict

base = Path("experiments/data_audit")

source = base / "v12_warfare_entity_global_type_evidence.csv"

output = base / "v12_warfare_entity_disambiguation_review.csv"
report = base / "v12_warfare_entity_disambiguation_review.md"

targets = {"魏", "赵", "中山"}

def normalize(text):
    return re.sub(r"\s+", "", str(text or ""))

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if not rows:
    raise ValueError("全局类型证据文件为空")

# 筛选三个目标实体的ORG和LOC记录
selected = [
    r for r in rows
    if r["实体名称"] in targets
    and r["实体类型"] in {"ORG", "LOC"}
]

if not selected:
    raise ValueError("没有找到目标实体的ORG/LOC证据")

# 保留每条原始证据，不自动删除重复记录
context_groups = defaultdict(list)
source_groups = defaultdict(list)

for row in selected:
    text_key = normalize(row["原文"])

    context_key = (
        row["实体名称"],
        text_key
    )

    source_key = (
        row["文件"],
        row["行号"]
    )

    context_groups[context_key].append(row)
    source_groups[source_key].append(row)

result = []

for row in selected:
    text_key = normalize(row["原文"])

    context_key = (
        row["实体名称"],
        text_key
    )

    source_key = (
        row["文件"],
        row["行号"]
    )

    group_id = hashlib.sha1(
        (row["实体名称"] + "|" + text_key).encode("utf-8")
    ).hexdigest()[:10]

    context_items = context_groups[context_key]

    types = sorted({
        item["实体类型"]
        for item in context_items
    })

    datasets = sorted({
        item["数据集"]
        for item in context_items
    })

    result.append({
        "审核编号": f"ED{len(result)+1:03d}",
        "实体名称": row["实体名称"],
        "原始实体类型": row["实体类型"],
        "实体出现位置": row["出现位置"],
        "原始主体": row["主体"],
        "原始关系": row["关系"],
        "原始客体": row["客体"],
        "原文": row["原文"],
        "数据集": row["数据集"],
        "来源文件": row["文件"],
        "来源行号": row["行号"],
        "语境分组编号": group_id,
        "相同实体相同语境记录数": len(context_items),
        "同语境涉及类型": ";".join(types),
        "同语境涉及数据集": ";".join(datasets),
        "是否存在跨类型语境": (
            "是" if len(types) > 1 else "否"
        ),
        "是否存在跨数据集语境": (
            "是" if len(datasets) > 1 else "否"
        ),
        "实际指称": "待人工审核",
        "候选Schema类型": "待人工审核",
        "是否与同名实体为同一对象": "待人工审核",
        "实体消歧结论": "待确认",
        "人工审核依据": "",
        "是否允许修改正式数据": "否"
    })

# 按实体和来源排序
result.sort(
    key=lambda r: (
        r["实体名称"],
        r["来源文件"],
        int(r["来源行号"]),
        r["原始实体类型"]
    )
)

# 重新生成连续审核编号
for i, row in enumerate(result, 1):
    row["审核编号"] = f"ED{i:03d}"

# 统计
entity_type_counts = Counter(
    (r["实体名称"], r["原始实体类型"])
    for r in result
)

entity_counts = Counter(
    r["实体名称"] for r in result
)

cross_type_groups = {
    key: items
    for key, items in context_groups.items()
    if len({
        x["实体类型"] for x in items
    }) > 1
}

cross_dataset_groups = {
    key: items
    for key, items in context_groups.items()
    if len({
        x["数据集"] for x in items
    }) > 1
}

# 输出CSV
with output.open(
    "w",
    encoding="utf-8-sig",
    newline=""
) as f:
    writer = csv.DictWriter(
        f,
        fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

# 输出Markdown报告
lines = [
    "# V1.2战争候选实体消歧审核报告",
    "",
    "## 一、审计范围",
    "",
    f"- 原始全局证据记录：{len(rows)}条",
    f"- 筛选目标实体：{len(targets)}个",
    f"- ORG/LOC审核记录：{len(result)}条",
    f"- 不同语境分组：{len(context_groups)}组",
    f"- 跨类型语境分组：{len(cross_type_groups)}组",
    f"- 跨数据集语境分组：{len(cross_dataset_groups)}组",
    "",
    "## 二、实体类型统计",
    ""
]

for name in sorted(targets):
    lines.append(f"### {name}")
    lines.append(
        f"- 总记录数：{entity_counts[name]}条"
    )

    for typ in ["ORG", "LOC"]:
        count = entity_type_counts[(name, typ)]
        lines.append(f"- {typ}：{count}条")

    lines.append("")

lines += [
    "## 三、跨类型语境核查",
    ""
]

for (name, text), items in cross_type_groups.items():
    types = sorted({
        x["实体类型"] for x in items
    })

    lines += [
        f"### {name}",
        f"- 涉及类型：{'、'.join(types)}",
        f"- 涉及记录：{len(items)}条",
        f"- 原文：{items[0]['原文']}",
        ""
    ]

lines += [
    "## 四、跨数据集语境核查",
    ""
]

for (name, text), items in cross_dataset_groups.items():
    datasets = sorted({
        x["数据集"] for x in items
    })

    lines += [
        f"- {name}：{'、'.join(datasets)}；",
        f"记录数={len(items)}；",
        f"原文={items[0]['原文']}",
        ""
    ]

lines += [
    "## 五、人工审核要求",
    "",
    "1. 判断名称在原文中的实际指称。",
    "2. 区分政权、政治实体、组织与地理区域。",
    "3. 判断同名ORG与LOC是否指向同一对象。",
    "4. 检查同一名称在不同时期的指称变化。",
    "5. 判断是否需要建立不同实体及关联关系。",
    "6. 所有最终结论由人工确认。",
    "",
    "## 六、数据保护",
    "",
    "- 不自动转换ORG和LOC标签。",
    "- 不自动合并同名实体。",
    "- 不自动删除重复记录。",
    "- 不修改原始JSON。",
    "- 不修改V1.1 Schema。",
    "- 不修改正式知识图谱。",
    "- 不修改BAC-GNN-GRF训练数据。",
    "- 所有审核记录保留待人工确认状态。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 70)
print("V1.2战争候选实体消歧审核")
print("=" * 70)

print("审核记录:", len(result))
print("语境分组:", len(context_groups))
print("跨类型语境:", len(cross_type_groups))
print("跨数据集语境:", len(cross_dataset_groups))

print("\n实体类型统计:")

for name in sorted(targets):
    print(
        name,
        "总数:", entity_counts[name],
        "ORG:", entity_type_counts[(name, "ORG")],
        "LOC:", entity_type_counts[(name, "LOC")]
    )

print("\n输出文件:")
print(output)
print(report)

print("\n原始数据未修改")
print("V1.1未修改")
print("知识图谱未修改")
print("训练数据未修改")
print("人工审核状态全部保留")
