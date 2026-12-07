from pathlib import Path
import csv
from collections import defaultdict, Counter

base = Path("experiments/data_audit")

source = base / "v12_warfare_source_crosswalk.csv"

output = base / "v12_warfare_crosswalk_duplicate_audit.csv"
report = base / "v12_warfare_crosswalk_duplicate_audit.md"

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if not rows:
    raise ValueError("来源交叉核验文件为空")

# 按审查记录编号统计
by_review = defaultdict(list)

for row in rows:
    by_review[row["审查记录序号"]].append(row)

# 按三元组统计
by_triple = defaultdict(list)

for row in rows:
    key = (
        row["主体"],
        row["关系"],
        row["客体"]
    )
    by_triple[key].append(row)

result = []

for triple, items in by_triple.items():
    locators = defaultdict(list)

    for item in items:
        locator = (
            item["来源数据集"],
            item["来源文件"],
            item["来源行号"]
        )
        locators[locator].append(item)

    for locator, locator_items in locators.items():
        datasets = sorted({
            x["来源数据集"] for x in locator_items
        })

        refs = sorted({
            x["复核编号"] for x in locator_items
        })

        result.append({
            "主体": triple[0],
            "关系": triple[1],
            "客体": triple[2],
            "来源数据集": locator[0],
            "来源文件": locator[1],
            "来源行号": locator[2],
            "对应审查记录数": len(locator_items),
            "复核编号": ";".join(refs),
            "是否跨复核编号": "是" if len(refs) > 1 else "否"
        })

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

# 统计来源定位
unique_locators = {
    (
        r["来源数据集"],
        r["来源文件"],
        r["来源行号"]
    )
    for r in rows
}

review_counts = Counter(
    len(items) for items in by_review.values()
)

cross_ref = [
    r for r in result
    if r["是否跨复核编号"] == "是"
]

lines = [
    "# V1.2战争关系来源定位二次审计",
    "",
    f"- 交叉核验原始输出：{len(rows)}行",
    f"- 独立审查记录：{len(by_review)}条",
    f"- 去重来源定位：{len(unique_locators)}个",
    f"- 三元组数量：{len(by_triple)}组",
    "",
    "## 一、每条审查记录的匹配数量",
    ""
]

for number, items in sorted(
    by_review.items(),
    key=lambda x: int(x[0])
):
    first = items[0]
    lines.append(
        f"- {first['复核编号']} | "
        f"{first['主体']}—{first['关系']}—{first['客体']} | "
        f"{len(items)}个来源候选"
    )

lines += [
    "",
    "## 二、跨复核编号共享来源",
    ""
]

for r in cross_ref:
    lines.append(
        f"- {r['主体']}—{r['关系']}—{r['客体']} | "
        f"{r['来源文件']}:{r['来源行号']} | "
        f"{r['复核编号']}"
    )

lines += [
    "",
    "## 三、审计边界",
    "",
    "- 相同文件和行号表示共享来源定位候选。",
    "- 不同文件和行号不自动代表不同历史事件。",
    "- 来源定位尚需与原始JSON核对。",
    "- 不自动删除重复关系。",
    "- 不修改V1.1。",
    "- 不修改正式知识图谱。",
    "- 不修改训练数据。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 65)
print("来源定位二次审计")
print("=" * 65)
print("交叉核验输出:", len(rows))
print("独立审查记录:", len(by_review))
print("三元组组合:", len(by_triple))
print("独立来源定位:", len(unique_locators))

print("\n每条审查记录的匹配数量:")
for count, number in sorted(review_counts.items()):
    print(f"{count}个来源候选: {number}条审查记录")

print("\n跨复核编号共享来源:")
for r in cross_ref:
    print(
        r["主体"], r["关系"], r["客体"],
        "|", r["来源文件"],
        "|", r["来源行号"],
        "|", r["复核编号"]
    )

print("\n输出:")
print(output)
print(report)

print("\n原始数据未修改")
print("V1.1未修改")
print("二次审计完成")
