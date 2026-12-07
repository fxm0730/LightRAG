from pathlib import Path
import csv

source = Path(
    "experiments/data_audit/"
    "manual_review_samples_random.csv"
)

output = Path(
    "experiments/data_audit/"
    "manual_review_batch_01.csv"
)

if not source.exists():
    raise FileNotFoundError(f"找不到抽样文件: {source}")

with source.open(
    encoding="utf-8-sig",
    newline=""
) as f:
    rows = list(csv.DictReader(f))

if len(rows) != 92:
    raise ValueError(f"预期92条记录，实际为{len(rows)}条")

batch = []

for i, row in enumerate(rows[:10], 1):
    batch.append({
        "复核编号": f"R{i:03d}",
        "集合对": row["集合对"],
        "差异类型": row["分类"],
        "原文": row["原文"],
        "A集合三元组": row["A集合三元组"],
        "B集合三元组": row["B集合三元组"],
        "人工核验结论": "待审核",
        "错误位置": "",
        "核验依据": "",
        "备注": ""
    })

with output.open(
    "w",
    encoding="utf-8-sig",
    newline=""
) as f:
    writer = csv.DictWriter(
        f,
        fieldnames=batch[0].keys()
    )
    writer.writeheader()
    writer.writerows(batch)

print("===== 第一批人工复核任务 =====")
print("任务数量:", len(batch))
print("输出文件:", output)
print("原始随机抽样文件未修改")
print("原始数据未修改")
