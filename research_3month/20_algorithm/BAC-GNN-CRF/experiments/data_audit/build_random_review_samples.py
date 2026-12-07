from pathlib import Path
from collections import defaultdict
import csv
import random

source = Path(
    "experiments/data_audit/"
    "annotation_difference_classification.csv"
)

output = Path(
    "experiments/data_audit/"
    "manual_review_samples_random.csv"
)

rng = random.Random(20261130)

groups = defaultdict(list)

with source.open(
    encoding="utf-8-sig",
    newline=""
) as f:
    for row in csv.DictReader(f):
        key = (row["集合对"], row["分类"])
        groups[key].append(row)

results = []

for key, records in sorted(groups.items()):

    selected = rng.sample(
        records,
        min(5, len(records))
    )

    for index, row in enumerate(selected, 1):
        results.append({
            "集合对": row["集合对"],
            "分类": row["分类"],
            "样本序号": index,
            "A集合三元组": row["A集合三元组"],
            "B集合三元组": row["B集合三元组"],
            "A集合原始记录": row["A集合原始记录"],
            "B集合原始记录": row["B集合原始记录"],
            "原文": row["原文"],
            "人工核验结论": "待审核",
            "备注": ""
        })

with output.open(
    "w", encoding="utf-8-sig", newline=""
) as f:
    writer = csv.DictWriter(
        f, fieldnames=results[0].keys()
    )
    writer.writeheader()
    writer.writerows(results)

print("分类组合数:", len(groups))
print("随机抽样总数:", len(results))
print("随机种子: 20261130")
print("输出文件:", output)
print("原始数据及原抽样文件均未修改")
