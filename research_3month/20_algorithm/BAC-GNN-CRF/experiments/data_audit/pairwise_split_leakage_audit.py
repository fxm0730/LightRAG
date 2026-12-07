from pathlib import Path
from collections import defaultdict, Counter
import json
import csv

root = Path("datasets/C-CLUE-main/raw_data_guwen")
out = Path("experiments/data_audit")

groups = defaultdict(list)

for file in sorted(root.glob("*.json")):
    split = file.stem.replace("_data", "")

    with file.open(encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if not line.strip():
                continue

            item = json.loads(line)
            spo = item.get("spo_list", {})

            triple = (
                spo.get("subject", ""),
                spo.get("predicate", ""),
                spo.get("object", "")
            )

            groups[item.get("text", "")].append({
                "集合": split,
                "文件": file.name,
                "行号": line_no,
                "主体": triple[0],
                "关系": triple[1],
                "客体": triple[2]
            })

pairs = [
    ("train", "dev"),
    ("train", "test"),
    ("dev", "test")
]

summary = Counter()
details = []

for text, records in groups.items():

    by_split = defaultdict(list)

    for r in records:
        by_split[r["集合"]].append(r)

    for a, b in pairs:

        if not by_split[a] or not by_split[b]:
            continue

        triples_a = {
            (r["主体"], r["关系"], r["客体"])
            for r in by_split[a]
        }

        triples_b = {
            (r["主体"], r["关系"], r["客体"])
            for r in by_split[b]
        }

        common = triples_a & triples_b

        if not common:
            category = "仅文本重复"
        elif triples_a == triples_b:
            category = "两集合三元组集合完全相同"
        else:
            category = "存在部分相同三元组"

        summary[f"{a}-{b}_{category}"] += 1

        for r in by_split[a] + by_split[b]:
            details.append({
                "集合对": f"{a}-{b}",
                "分类": category,
                "共同三元组数量": len(common),
                "主体": r["主体"],
                "关系": r["关系"],
                "客体": r["客体"],
                "集合": r["集合"],
                "文件": r["文件"],
                "原始行号": r["行号"],
                "原文": text
            })

output = out / "pairwise_split_leakage_details.csv"

with output.open(
    "w", encoding="utf-8-sig", newline=""
) as f:

    fields = list(details[0].keys())

    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(details)

print("===== 两两数据集泄漏审计 =====")

for key, value in sorted(summary.items()):
    print(key, ":", value)

print("\n两两审计记录数:", len(details))
print("审计文件:", output)
print("原始数据未修改")
