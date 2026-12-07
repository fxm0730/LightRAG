from pathlib import Path
from collections import defaultdict, Counter
import json
import csv

root = Path("datasets/C-CLUE-main/raw_data_guwen")
output = Path("experiments/data_audit")
output.mkdir(parents=True, exist_ok=True)

groups = defaultdict(list)
exact_records = defaultdict(list)
split_counts = Counter()

for file in sorted(root.glob("*.json")):
    split = file.stem.replace("_data", "")

    with file.open(encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if not line.strip():
                continue

            item = json.loads(line)
            text = item.get("text", "")
            spo = item.get("spo_list", {})

            triple = (
                spo.get("subject", ""),
                spo.get("predicate", ""),
                spo.get("object", "")
            )

            record = {
                "split": split,
                "file": file.name,
                "line": line_no,
                "triple": triple
            }

            groups[text].append(record)
            exact_records[(text, triple)].append(record)
            split_counts[split] += 1

pairs = [
    ("dev", "train"),
    ("test", "train"),
    ("dev", "test")
]

cross_groups = []
exact_groups = []
summary = Counter()
pair_summary = Counter()

for text, records in groups.items():
    splits = {r["split"] for r in records}

    if len(splits) < 2:
        continue

    summary["跨集合文本组"] += 1

    triples_by_split = defaultdict(set)

    for r in records:
        triples_by_split[r["split"]].add(r["triple"])

    shared_triples = set()

    for a, b in pairs:
        if a in splits and b in splits:
            pair_summary[f"{a}-{b}文本重叠组"] += 1
            shared = (
                triples_by_split[a]
                & triples_by_split[b]
            )
            if shared:
                pair_summary[f"{a}-{b}相同三元组组"] += 1
                shared_triples.update(shared)

    if shared_triples:
        summary["存在跨集合相同三元组的文本组"] += 1
    else:
        summary["仅文本重复未发现相同三元组的文本组"] += 1

    cross_groups.append({
        "文本": text,
        "涉及集合": ";".join(sorted(splits)),
        "记录数量": len(records),
        "三元组种类数": len({
            r["triple"] for r in records
        }),
        "相同三元组数量": len(shared_triples)
    })

for (text, triple), records in exact_records.items():
    splits = {r["split"] for r in records}

    if len(splits) > 1:
        exact_groups.append({
            "文本": text,
            "主体": triple[0],
            "关系": triple[1],
            "客体": triple[2],
            "涉及集合": ";".join(sorted(splits)),
            "记录数量": len(records)
        })

def save_csv(name, rows):
    path = output / name

    if rows:
        with path.open(
            "w", encoding="utf-8-sig", newline=""
        ) as f:
            writer = csv.DictWriter(
                f, fieldnames=rows[0].keys()
            )
            writer.writeheader()
            writer.writerows(rows)

    print("报告:", path)

save_csv("cross_split_text_groups.csv", cross_groups)
save_csv("cross_split_exact_triples.csv", exact_groups)

print("\n===== 数据集划分深度审计 =====")
print("原始记录数:", sum(split_counts.values()))
print("各集合记录数:", dict(split_counts))

print("\n===== 文本级重复 =====")
for key, value in summary.items():
    print(key, ":", value)

print("\n===== 集合之间的重叠 =====")
for key, value in pair_summary.items():
    print(key, ":", value)

print("\n跨集合完全相同的三元组组数:", len(exact_groups))
print("\n===== 审计结束 =====")
print("原始数据未修改")
