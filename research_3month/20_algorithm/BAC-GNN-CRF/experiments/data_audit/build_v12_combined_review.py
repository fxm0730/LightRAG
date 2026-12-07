from pathlib import Path
import csv
from collections import Counter

base = Path("experiments/data_audit")

sources = [
    base / "v12_alias_first_review.csv",
    base / "v12_broad_domain_first_review.csv"
]

output = base / "v12_combined_review.csv"
report = base / "v12_combined_review_report.md"

all_rows = []

for source in sources:
    with source.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    for row in rows:
        row["审核来源文件"] = source.name
        all_rows.append(row)

if len(all_rows) != 46:
    raise ValueError(
        f"预期46项审核记录，实际{len(all_rows)}项"
    )

fields = list(all_rows[0].keys())

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(all_rows)

counts = Counter(
    r["第一轮审核建议"] for r in all_rows
)

lines = [
    "# Schema V1.2统一类型映射审核台账",
    "",
    f"- 审核项目总数：{len(all_rows)}",
    f"- 建议通过：{counts['建议通过']}",
    f"- 条件通过：{counts['条件通过']}",
    "",
    "## 一、按审核来源统计",
    ""
]

for source in sources:
    count = sum(
        r["审核来源文件"] == source.name
        for r in all_rows
    )
    lines.append(f"- {source.name}：{count}项")

lines += [
    "",
    "## 二、条件通过项目",
    ""
]

for row in all_rows:
    if row["第一轮审核建议"] == "条件通过":
        lines.append(
            f"- {row['关系名称']} | "
            f"{row['原始类型']} → {row['规范类型']} | "
            f"{row['建议依据']}"
        )

lines += [
    "",
    "## 三、人工审核状态",
    "",
    "- 第一轮建议不等于最终批准。",
    "- 人工最终结论仍为待确认。",
    "- 不自动修改关系定义域和值域。",
    "- 不修改V1.1。",
    "- 不修改知识图谱。",
    "- 不修改训练数据。",
    "",
    "## 四、下一阶段",
    "",
    "1. 逐项核验46项映射。",
    "2. 检查22类关系语义。",
    "3. 确认V04规则调整范围。",
    "4. 完成V1.2正式设计。",
    "5. 进行完整兼容性测试。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("===== V1.2统一审核台账 =====")
print("审核总数:", len(all_rows))
print("建议通过:", counts["建议通过"])
print("条件通过:", counts["条件通过"])
print("输出:", output)
print("报告:", report)
print("原始审核表未修改")
print("V1.1未修改")
print("训练数据未修改")
print("知识图谱未修改")
