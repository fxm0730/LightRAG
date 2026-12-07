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

            groups[item.get("text", "")].append({
                "集合": split,
                "文件": file.name,
                "行号": line_no,
                "主体": spo.get("subject", ""),
                "关系": spo.get("predicate", ""),
                "客体": spo.get("object", ""),
                "主体类型": spo.get("subject_type", ""),
                "客体类型": spo.get("object_type", "")
            })

pairs = [
    ("train", "dev"),
    ("train", "test"),
    ("dev", "test")
]

stats = Counter()
results = []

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

        if triples_a & triples_b:
            continue

        stats[f"{a}-{b}_仅文本重复"] += 1

        entities_a = {
            r["主体"] for r in by_split[a]
        } | {
            r["客体"] for r in by_split[a]
        }

        entities_b = {
            r["主体"] for r in by_split[b]
        } | {
            r["客体"] for r in by_split[b]
        }

        relations_a = {
            r["关系"] for r in by_split[a]
        }

        relations_b = {
            r["关系"] for r in by_split[b]
        }

        results.append({
            "集合对": f"{a}-{b}",
            "文本": text,
            "A集合三元组数": len(triples_a),
            "B集合三元组数": len(triples_b),
            "主体客体实体交集数": len(entities_a & entities_b),
            "关系类型交集数": len(relations_a & relations_b),
            "A集合三元组": repr(sorted(triples_a)),
            "B集合三元组": repr(sorted(triples_b)),
            "A集合记录": repr(by_split[a]),
            "B集合记录": repr(by_split[b])
        })

output = out / "overlap_relation_conflict_details.csv"

with output.open(
    "w", encoding="utf-8-sig", newline=""
) as f:
    writer = csv.DictWriter(
        f, fieldnames=results[0].keys()
    )
    writer.writeheader()
    writer.writerows(results)

print("===== 重复文本关系分析 =====")

for key, value in sorted(stats.items()):
    print(key, ":", value)

print("\n仅文本重复组总数:", len(results))
print("输出:", output)
print("原始数据未修改")
