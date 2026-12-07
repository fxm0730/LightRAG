from pathlib import Path
from collections import defaultdict, Counter
import csv
import ast
import re

base = Path("experiments/data_audit")

source = base / "manual_review_highrisk_assistant_review.csv"
output = base / "warfare_duplicate_source_trace.csv"
report = base / "warfare_duplicate_source_trace.md"

with source.open(encoding="utf-8-sig", newline="") as f:
    groups = list(csv.DictReader(f))

group = [r for r in groups if r["审查组编号"] == "G021"]

if len(group) != 1:
    raise ValueError("G021审查组数量异常")

pattern = re.compile(
    r'(R\d{3}):\s*(\[[\s\S]*?\])(?=\s*\|\||$)'
)

records = []

for side in ["A集合三元组", "B集合三元组"]:
    for match in pattern.finditer(group[0][side] or ""):
        rid = match.group(1)
        triples = ast.literal_eval(match.group(2))

        for subject, predicate, obj in triples:
            if predicate != "作战":
                continue

            records.append({
                "审查组": "G021",
                "复核编号": rid,
                "数据集合": side,
                "主体": subject,
                "关系": predicate,
                "客体": obj
            })

if len(records) != 18:
    raise ValueError(f"预期18条，实际{len(records)}条")

# 统计完全相同的有向三元组
exact_groups = defaultdict(list)

for i, r in enumerate(records):
    exact_groups[
        (r["主体"], r["关系"], r["客体"])
    ].append(i)

# 检查重复是否来自A/B集合
for r in records:
    key = (r["主体"], r["关系"], r["客体"])
    indices = exact_groups[key]

    r["相同三元组出现次数"] = len(indices)
    r["重复来源"] = "；".join(
        f'{records[i]["复核编号"]}/{records[i]["数据集合"]}'
        for i in indices
    )

    sides = {records[i]["数据集合"] for i in indices}

    if len(indices) > 1 and len(sides) > 1:
        r["重复类型"] = "跨A/B集合重复"
    elif len(indices) > 1:
        r["重复类型"] = "同集合重复"
    else:
        r["重复类型"] = "未发现重复"

# 检查反向关系
pair_set = {
    (r["主体"], r["客体"])
    for r in records
}

for r in records:
    reverse = (r["客体"], r["主体"])

    r["是否存在反向记录"] = (
        "是" if reverse in pair_set else "否"
    )

    if r["主体"] == "秦":
        r["方向初筛"] = "秦作为主体，需核验"
    elif r["客体"] == "秦":
        r["方向初筛"] = "与攻秦方向一致"
    else:
        r["方向初筛"] = "其他，需核验"

fields = list(records[0].keys())

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(records)

counts = Counter(r["重复类型"] for r in records)
direction = Counter(r["方向初筛"] for r in records)

unique_count = len(exact_groups)
duplicate_excess = len(records) - unique_count

lines = [
    "# 作战关系重复来源追踪报告",
    "",
    f"- 原始记录：{len(records)}条",
    f"- 不同三元组：{unique_count}组",
    f"- 重复记录（超出首条）：{duplicate_excess}条",
    "",
    "## 重复类型"
]

for k, v in counts.items():
    lines.append(f"- {k}：{v}条")

lines += ["", "## 具体重复组合"]

for key, indices in exact_groups.items():
    if len(indices) > 1:
        lines.append(
            f"- {key}："
            + "；".join(
                f'{records[i]["复核编号"]}/{records[i]["数据集合"]}'
                for i in indices
            )
        )

lines += ["", "## 方向冲突"]

for r in records:
    if r["是否存在反向记录"] == "是":
        lines.append(
            f'- {r["主体"]}→{r["客体"]}，'
            f'编号{r["复核编号"]}，'
            f'{r["数据集合"]}'
        )

lines += [
    "",
    "## 审计限制",
    "- 重复记录不自动删除。",
    "- 反向关系不自动修正。",
    "- A/B集合来源差异需要结合原始标注记录核验。",
    "- 不修改原始数据、Schema和训练数据。",
    "",
    f"- 输出文件：{output.name}"
]

report.write_text("\n".join(lines) + "\n", encoding="utf-8")

assert len(records) == 18
assert unique_count == 12
assert duplicate_excess == 6

print("===== 作战关系来源追踪验收 =====")
print("原始记录:", len(records))
print("不同三元组:", unique_count)
print("重复记录:", duplicate_excess)

print("\n重复类型:")
for k, v in counts.items():
    print(k, v)

print("\n方向统计:")
for k, v in direction.items():
    print(k, v)

print("\n输出:")
print(output)
print(report)

print("\n原始数据未修改")
print("Schema未修改")
print("训练数据未修改")
print("验收: 通过")
