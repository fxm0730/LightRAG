from pathlib import Path
import csv

source = Path(
    "experiments/data_audit/"
    "v12_warfare_entity_global_type_evidence.csv"
)

output = Path(
    "experiments/data_audit/"
    "v12_warfare_org_context_review.csv"
)

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

targets = {"魏", "赵", "中山"}

selected = [
    r for r in rows
    if r["实体名称"] in targets
    and r["实体类型"] == "ORG"
]

print("=" * 70)
print("V1.2战争候选实体ORG语境审查")
print("=" * 70)

print("ORG记录数量:", len(selected))

for i, row in enumerate(selected, 1):
    print(f"\n记录 {i}")
    for field in [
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
    ]:
        print(f"{field}: {row[field]}")

    row["语义判断"] = "待人工核验"
    row["候选Schema类型"] = "待核验"
    row["是否独立于同名地理实体"] = "待核验"
    row["最终结论"] = "待确认"

if selected:
    with output.open(
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as f:
        writer = csv.DictWriter(
            f,
            fieldnames=list(selected[0].keys())
        )
        writer.writeheader()
        writer.writerows(selected)

print("\n输出文件:", output)
print("原始数据未修改")
print("V1.1未修改")
print("知识图谱未修改")
print("检查完成")
