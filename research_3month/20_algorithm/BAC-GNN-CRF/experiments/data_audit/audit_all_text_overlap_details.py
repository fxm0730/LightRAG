from pathlib import Path
from collections import defaultdict, Counter
import json
import csv
import hashlib

root = Path("datasets/C-CLUE-main/raw_data_guwen")
out = Path("experiments/data_audit")
out.mkdir(parents=True, exist_ok=True)

groups = defaultdict(list)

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

            groups[text].append({
                "集合": split,
                "文件": file.name,
                "原始行号": line_no,
                "主体": triple[0],
                "关系": triple[1],
                "客体": triple[2],
                "原文": text
            })

detail_rows = []
summary_rows = []
stats = Counter()

for text, records in groups.items():

    splits = sorted({r["集合"] for r in records})

    if len(splits) < 2:
        continue

    triples_by_split = defaultdict(set)

    for r in records:
        triples_by_split[r["集合"]].add(
            (r["主体"], r["关系"], r["客体"])
        )

    shared = set.intersection(
        *(triples_by_split[s] for s in splits)
    )

    all_triples = set.union(
        *(triples_by_split[s] for s in splits)
    )

    if shared and len(all_triples) == 1:
        category = "完全相同文本和三元组"
    elif shared:
        category = "部分三元组重复"
    else:
        category = "相同文本但三元组不同"

    group_id = hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest()[:12]

    stats[category] += 1

    summary_rows.append({
        "文本组ID": group_id,
        "涉及集合": ";".join(splits),
        "记录数量": len(records),
        "三元组种类数": len(all_triples),
        "跨集合相同三元组数": len(shared),
        "分类": category,
        "原文": text
    })

    for r in records:
        detail_rows.append({
            "文本组ID": group_id,
            **r,
            "分类": category
        })

def save(name, rows):
    path = out / name

    if rows:
        with path.open(
            "w", encoding="utf-8-sig", newline=""
        ) as f:
            writer = csv.DictWriter(
                f, fieldnames=rows[0].keys()
            )
            writer.writeheader()
            writer.writerows(rows)

    print("输出:", path)

save("all_text_overlap_summary.csv", summary_rows)
save("all_text_overlap_details.csv", detail_rows)

print("\n===== 全部文本重叠分类 =====")

for category, count in stats.items():
    print(category, ":", count)

print("\n跨集合文本组总数:", len(summary_rows))
print("对应原始记录数:", len(detail_rows))
print("原始数据未修改")
