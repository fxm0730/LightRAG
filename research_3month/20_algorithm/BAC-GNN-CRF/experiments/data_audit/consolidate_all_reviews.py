from pathlib import Path
from collections import Counter
import csv

base = Path("experiments/data_audit")

output_csv = base / "manual_review_all_92_preliminary.csv"
output_report = base / "manual_review_92_quality_report.md"

all_rows = []
errors = []

for batch_no in range(1, 11):

    if batch_no == 1:
        filename = "manual_review_batch_01_reviewed.csv"
    else:
        filename = (
            f"manual_review_batch_{batch_no:02d}_analysis.csv"
        )

    path = base / filename

    if not path.exists():
        errors.append(f"文件不存在: {filename}")
        continue

    with path.open(
        encoding="utf-8-sig",
        newline=""
    ) as f:
        rows = list(csv.DictReader(f))

    expected_count = 2 if batch_no == 10 else 10

    if len(rows) != expected_count:
        errors.append(
            f"{filename}: 预期{expected_count}条，实际{len(rows)}条"
        )
        continue

    for row in rows:

        # 统一第一批与后续批次的数据字段
        if batch_no == 1:
            suggestion = row["人工核验结论"]
            evidence = row["核验依据"]

            final_result = row["人工核验结论"]
            final_note = row.get("备注", "")

        else:
            suggestion = row["初审建议"]
            evidence = row["初审依据"]

            final_result = row["最终人工核验结论"]
            final_note = row.get("最终核验备注", "")

        normalized = dict(row)

        normalized["初审建议"] = suggestion
        normalized["初审依据"] = evidence
        normalized["最终人工核验结论"] = final_result
        normalized["最终核验备注"] = final_note
        normalized["来源批次"] = f"第{batch_no}批"

        all_rows.append(normalized)

if errors:
    print("===== 文件检查失败 =====")
    for error in errors:
        print(error)
    raise SystemExit(1)

ids = [r["复核编号"] for r in all_rows]

expected_ids = [
    f"R{i:03d}" for i in range(1, 93)
]

if len(ids) != len(set(ids)):
    raise ValueError("存在重复编号")

if sorted(ids) != expected_ids:
    raise ValueError("编号不完整")

for row in all_rows:
    for field in [
        "初审建议",
        "初审依据",
        "最终人工核验结论"
    ]:
        if not row.get(field, "").strip():
            raise ValueError(
                f"{row['复核编号']}字段为空: {field}"
            )

all_rows.sort(key=lambda r: r["复核编号"])

suggestions = Counter(
    r["初审建议"] for r in all_rows
)

categories = Counter(
    r["差异类型"] for r in all_rows
)

final_results = Counter(
    r["最终人工核验结论"] for r in all_rows
)

pending = final_results["待人工确认"]

# 统一输出字段
fieldnames = list(dict.fromkeys(
    key
    for row in all_rows
    for key in row
))

with output_csv.open(
    "w",
    encoding="utf-8-sig",
    newline=""
) as f:
    writer = csv.DictWriter(
        f,
        fieldnames=fieldnames,
        extrasaction="ignore"
    )
    writer.writeheader()
    writer.writerows(all_rows)

report = [
    "# 92条随机抽样数据质量审计报告",
    "",
    "## 一、基础检查",
    "",
    f"- 总记录数：{len(all_rows)}",
    "- 编号完整性：通过",
    "- 重复编号：0",
    f"- 已完成人工核验：{92-pending}",
    f"- 待最终人工核验：{pending}",
    "",
    "## 二、初审建议统计",
    ""
]

for key, value in sorted(suggestions.items()):
    report.append(f"- {key}：{value}")

report += [
    "",
    "## 三、差异类型统计",
    ""
]

for key, value in sorted(categories.items()):
    report.append(f"- {key}：{value}")

report += [
    "",
    "## 四、最终核验状态",
    ""
]

for key, value in sorted(final_results.items()):
    report.append(f"- {key}：{value}")

report += [
    "",
    "## 五、质量说明",
    "",
    "- 第一批沿用已经完成人工复核的结果。",
    "- 第二至第十批保留初审建议和待确认状态。",
    "- 原始抽样文件未修改。",
    "- 各批次原始任务文件未修改。",
    "- 本报告不代表全部数据已完成最终人工核验。",
    "",
    "## 六、输出文件",
    "",
    f"- {output_csv.name}",
    f"- {output_report.name}"
]

output_report.write_text(
    "\n".join(report) + "\n",
    encoding="utf-8"
)

print("===== 92条统一汇总完成 =====")
print("总记录数:", len(all_rows))
print("编号完整:", len(ids) == 92)
print("重复编号:", len(ids) - len(set(ids)))

print("\n初审建议统计:")
print(suggestions)

print("\n最终核验状态:")
print(final_results)

print("\n待最终人工核验:", pending)

print("\n输出文件:")
print(output_csv)
print(output_report)

print("\n统一汇总验收: 通过")
