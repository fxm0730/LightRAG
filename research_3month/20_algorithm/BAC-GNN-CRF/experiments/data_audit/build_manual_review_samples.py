from pathlib import Path
from collections import defaultdict
import csv

source = Path(
    "experiments/data_audit/"
    "annotation_difference_classification.csv"
)

output = Path(
    "experiments/data_audit/"
    "manual_review_samples.csv"
)

groups = defaultdict(list)

with source.open(
    encoding="utf-8-sig",
    newline=""
) as f:
    reader = csv.DictReader(f)

    for row in reader:
        key = (row["集合对"], row["分类"])
        groups[key].append(row)

results = []

for key, records in sorted(groups.items()):

    selected = records[:5]

    for index, row in enumerate(selected, 1):
        results.append({
            "集合对": row["集合对"],
            "分类": row["分类"],
            "样本序号": index,
            "共同主体数": row["共同主体数"],
            "共同客体数": row["共同客体数"],
            "共同实体数": row["共同实体数"],
            "共同关系类型数": row["共同关系类型数"],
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

print("===== 人工复核样本生成 =====")
print("分类组合数:", len(groups))
print("抽样记录数:", len(results))
print("输出文件:", output)
print("原始数据未修改")
