from pathlib import Path
import csv

base = Path("experiments/data_audit")

tasks = [
    (
        "v12_alias_mapping_review.csv",
        "v12_alias_manual_decisions.csv"
    ),
    (
        "v12_broad_domain_review.csv",
        "v12_broad_domain_manual_decisions.csv"
    )
]

for source_name, output_name in tasks:
    source = base / source_name
    output = base / output_name

    with source.open(
        encoding="utf-8-sig", newline=""
    ) as f:
        rows = list(csv.DictReader(f))
        fields = list(rows[0].keys()) if rows else []

    if not rows:
        raise ValueError(f"文件没有记录：{source}")

    new_fields = fields + [
        "人工核验结论",
        "核验理由",
        "最终规范类型",
        "是否纳入V1.2"
    ]

    for row in rows:
        row["人工核验结论"] = "待人工确认"
        row["核验理由"] = ""
        row["最终规范类型"] = ""
        row["是否纳入V1.2"] = "待定"

    with output.open(
        "w", encoding="utf-8-sig", newline=""
    ) as f:
        writer = csv.DictWriter(
            f, fieldnames=new_fields
        )
        writer.writeheader()
        writer.writerows(rows)

    print(f"\n{output_name}")
    print("记录数:", len(rows))
    print("原始字段:", fields)

    for i, row in enumerate(rows, 1):
        print(f"\n{i}.")
        for key in fields:
            print(f"  {key}: {row[key]}")

print("\n===== 人工复核工作表生成完成 =====")
print("原始映射文件未修改")
print("V1.1未修改")
print("知识图谱未修改")
print("训练数据未修改")
