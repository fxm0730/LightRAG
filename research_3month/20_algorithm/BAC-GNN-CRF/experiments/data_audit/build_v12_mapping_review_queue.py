from pathlib import Path
import csv
from collections import Counter

base = Path("experiments/data_audit")

source = base / "v12_relation_type_mapping_detail.csv"

alias_file = base / "v12_alias_mapping_review.csv"
broad_file = base / "v12_broad_domain_review.csv"
report = base / "v12_mapping_review_queue_report.md"

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if not rows:
    raise ValueError("映射明细为空")

aliases = [
    r for r in rows
    if r["映射方式"] == "别名映射"
]

broad = [
    r for r in rows
    if r["映射方式"] == "全实体类型展开"
]

def save(path, data):
    if not data:
        return

    with path.open(
        "w", encoding="utf-8-sig", newline=""
    ) as f:
        writer = csv.DictWriter(
            f, fieldnames=list(data[0].keys())
        )
        writer.writeheader()
        writer.writerows(data)

save(alias_file, aliases)
save(broad_file, broad)

alias_counts = Counter(
    (r["原始类型"], r["规范类型"])
    for r in aliases
)

relation_counts = Counter(
    r["关系名称"] for r in broad
)

lines = [
    "# V1.2类型映射人工复核清单",
    "",
    "## 一、审计规模",
    "",
    f"- 映射明细：{len(rows)}项",
    f"- 别名映射：{len(aliases)}项",
    f"- 宽泛类型展开：{len(broad)}项",
    "",
    "## 二、别名映射",
    ""
]

for (old, new), count in alias_counts.items():
    lines.append(
        f"- {old} → {new}：{count}项，待人工确认"
    )

lines += [
    "",
    "## 三、宽泛定义域",
    ""
]

for relation, count in relation_counts.items():
    lines.append(
        f"- {relation}：{count}项，需核验适用范围"
    )

lines += [
    "",
    "## 四、审核原则",
    "",
    "- 不自动确认别名映射。",
    "- 不将宽泛定义域直接认定为全部合法类型。",
    "- 不修改V1.1。",
    "- 不修改训练数据。",
    "- 不修改正式知识图谱。",
    "- 最终结论必须结合关系语义判断。",
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("===== 人工复核清单生成 =====")
print("别名映射:", len(aliases))
print("宽泛类型展开:", len(broad))

print("\n别名类型:")
for key, count in alias_counts.items():
    print(key, count)

print("\n宽泛定义域涉及关系:")
for key, count in relation_counts.items():
    print(key, count)

print("\n输出:")
print(alias_file)
print(broad_file)
print(report)

print("\nV1.1未修改")
print("训练数据未修改")
print("知识图谱未修改")
print("完成")
