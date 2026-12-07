from pathlib import Path
import csv
from collections import Counter, defaultdict

base = Path("experiments/data_audit")

source = base / "warfare_relation_review_18.csv"
output = base / "v12_warfare_source_provenance.csv"
report = base / "v12_warfare_source_provenance.md"

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if len(rows) != 18:
    raise ValueError(f"预期18条，实际{len(rows)}条")

groups = defaultdict(list)

for i, row in enumerate(rows, 1):
    key = (
        row["原文"].strip(),
        row["原始主体"].strip(),
        row["原始关系"].strip(),
        row["原始客体"].strip()
    )
    groups[key].append((i, row))

result = []

for key, items in groups.items():
    text, subject, relation, obj = key

    refs = sorted({
        item["复核编号"]
        for _, item in items
    })

    datasets = sorted({
        item["数据集合"]
        for _, item in items
    })

    result.append({
        "原文": text,
        "主体": subject,
        "关系": relation,
        "客体": obj,
        "原始行号": ";".join(
            str(i) for i, _ in items
        ),
        "记录数量": len(items),
        "复核编号": ";".join(refs),
        "数据集合": ";".join(datasets),
        "是否跨复核编号重复": (
            "是" if len(refs) > 1 else "否"
        ),
        "是否跨数据集合": (
            "是" if len(datasets) > 1 else "否"
        ),
        "最终判断": "待核验"
    })

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f, fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

ref_counts = Counter(
    r["复核编号"] for r in rows
)

dataset_counts = Counter(
    r["数据集合"] for r in rows
)

lines = [
    "# V1.2战争关系来源追踪审计",
    "",
    f"- 原始记录：{len(rows)}条",
    f"- 去重后关系组合：{len(result)}组",
    "",
    "## 一、复核编号分布",
    ""
]

for name, count in sorted(ref_counts.items()):
    lines.append(f"- {name}：{count}条")

lines += ["", "## 二、数据集合分布", ""]

for name, count in sorted(dataset_counts.items()):
    lines.append(f"- {name}：{count}条")

lines += ["", "## 三、重复来源核验", ""]

for r in result:
    lines.append(
        f"- {r['主体']}—{r['关系']}—{r['客体']}："
        f"{r['记录数量']}条；"
        f"复核编号={r['复核编号']}；"
        f"数据集合={r['数据集合']}"
    )

lines += [
    "",
    "## 四、重点核验事项",
    "",
    "1. R054与R089是否对应同一原文及同一数据记录。",
    "2. 是否存在跨数据集合的重复抽取。",
    "3. 同一关系重复是否属于独立证据。",
    "4. 原文中五国与六个名称的数量矛盾。",
    "5. 核实原始文献中的战争参与主体。",
    "",
    "## 五、审计边界",
    "",
    "- 不自动删除重复关系。",
    "- 不自动合并历史事件。",
    "- 不自动批准关系方向。",
    "- 不修改V1.1。",
    "- 不修改正式知识图谱。",
    "- 不修改训练数据。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 65)
print("战争关系来源追踪审计")
print("=" * 65)
print("原始记录:", len(rows))
print("去重组合:", len(result))

print("\n复核编号分布:")
for name, count in sorted(ref_counts.items()):
    print(name, count)

print("\n数据集合分布:")
for name, count in sorted(dataset_counts.items()):
    print(name, count)

print("\n跨复核编号重复:")
for r in result:
    if r["是否跨复核编号重复"] == "是":
        print(
            r["主体"], r["关系"], r["客体"],
            "|", r["复核编号"]
        )

print("\n输出文件:")
print(output)
print(report)

print("\n原始数据未修改")
print("V1.1未修改")
print("来源追踪审计完成")
