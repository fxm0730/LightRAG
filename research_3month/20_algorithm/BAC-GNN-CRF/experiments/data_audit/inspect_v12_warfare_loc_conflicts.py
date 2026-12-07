from pathlib import Path
import csv

source = Path(
    "experiments/data_audit/"
    "v12_warfare_entity_global_type_evidence.csv"
)

output = Path(
    "experiments/data_audit/"
    "v12_warfare_loc_context_review.csv"
)

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

targets = {"魏", "赵", "中山"}

conflicts = [
    r for r in rows
    if r["实体名称"] in targets
    and r["实体类型"] == "LOC"
]

print("=" * 70)
print("V1.2战争候选实体LOC类型冲突审查")
print("=" * 70)

print("LOC记录数量:", len(conflicts))

fields = [
    "实体名称",
    "出现位置",
    "实体类型",
    "关系",
    "主体",
    "客体",
    "数据集",
    "文件",
    "行号",
    "原文"
]

for i, row in enumerate(conflicts, 1):
    print(f"\n记录 {i}")
    for field in fields:
        print(f"{field}: {row[field]}")

    row["人工语义判断"] = "待核验"
    row["建议Schema类型"] = "待核验"
    row["是否与政治实体同一实体"] = "待核验"
    row["最终结论"] = "待确认"

if conflicts:
    output_fields = list(conflicts[0].keys())

    with output.open(
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as f:
        writer = csv.DictWriter(
            f,
            fieldnames=output_fields
        )
        writer.writeheader()
        writer.writerows(conflicts)

print("\n输出文件:", output)
print("\n原始数据未修改")
print("V1.1未修改")
print("知识图谱未修改")
print("检查完成")
