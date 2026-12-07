from pathlib import Path
from collections import defaultdict, Counter
import json
import csv

root = Path("datasets/C-CLUE-main/raw_data_guwen")
out = Path("experiments/data_audit")

groups = defaultdict(lambda: defaultdict(list))

for file in sorted(root.glob("*.json")):
    split = file.stem.replace("_data", "")

    with file.open(encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if not line.strip():
                continue

            item = json.loads(line)
            spo = item.get("spo_list", {})

            groups[item.get("text", "")][split].append({
                "文件": file.name,
                "行号": line_no,
                "主体": spo.get("subject", ""),
                "关系": spo.get("predicate", ""),
                "客体": spo.get("object", "")
            })

pairs = [
    ("train", "dev"),
    ("train", "test"),
    ("dev", "test")
]

stats = Counter()
details = []

for text, by_split in groups.items():

    for a, b in pairs:

        if a not in by_split or b not in by_split:
            continue

        A = by_split[a]
        B = by_split[b]

        triples_a = {
            (r["主体"], r["关系"], r["客体"])
            for r in A
        }

        triples_b = {
            (r["主体"], r["关系"], r["客体"])
            for r in B
        }

        if triples_a & triples_b:
            continue

        subjects_a = {r["主体"] for r in A}
        subjects_b = {r["主体"] for r in B}

        objects_a = {r["客体"] for r in A}
        objects_b = {r["客体"] for r in B}

        relations_a = {r["关系"] for r in A}
        relations_b = {r["关系"] for r in B}

        entities_a = subjects_a | objects_a
        entities_b = subjects_b | objects_b

        shared_subject = subjects_a & subjects_b
        shared_object = objects_a & objects_b
        shared_entity = entities_a & entities_b
        shared_relation = relations_a & relations_b

        # 检查相同主体-客体对是否对应不同关系
        so_a = {(r["主体"], r["客体"]) for r in A}
        so_b = {(r["主体"], r["客体"]) for r in B}

        same_so = so_a & so_b

        different_predicate = any(
            (s, p1, o) in triples_a
            and (s, p2, o) in triples_b
            and p1 != p2
            for s, o in same_so
            for p1 in relations_a
            for p2 in relations_b
        )

        # 检查相同主体和关系、不同客体
        different_object = any(
            r1["主体"] == r2["主体"]
            and r1["关系"] == r2["关系"]
            and r1["客体"] != r2["客体"]
            for r1 in A for r2 in B
        )

        # 检查相同客体和关系、不同主体
        different_subject = any(
            r1["客体"] == r2["客体"]
            and r1["关系"] == r2["关系"]
            and r1["主体"] != r2["主体"]
            for r1 in A for r2 in B
        )

        if different_predicate:
            category = "相同主体客体不同关系"
        elif different_object:
            category = "相同主体关系不同客体"
        elif different_subject:
            category = "相同客体关系不同主体"
        elif shared_entity and shared_relation:
            category = "实体和关系有交集但三元组不同"
        elif shared_entity:
            category = "仅实体有交集"
        elif shared_relation:
            category = "仅关系类型有交集"
        else:
            category = "实体和关系均无交集"

        stats[f"{a}-{b}_{category}"] += 1

        details.append({
            "集合对": f"{a}-{b}",
            "分类": category,
            "共同主体数": len(shared_subject),
            "共同客体数": len(shared_object),
            "共同实体数": len(shared_entity),
            "共同关系类型数": len(shared_relation),
            "A集合三元组": repr(sorted(triples_a)),
            "B集合三元组": repr(sorted(triples_b)),
            "A集合原始记录": repr(A),
            "B集合原始记录": repr(B),
            "原文": text
        })

output = out / "annotation_difference_classification.csv"

with output.open(
    "w", encoding="utf-8-sig", newline=""
) as f:

    writer = csv.DictWriter(
        f, fieldnames=details[0].keys()
    )
    writer.writeheader()
    writer.writerows(details)

print("===== 标注差异细分类结果 =====")

for key, value in sorted(stats.items()):
    print(key, ":", value)

print("\n分析记录数:", len(details))
print("报告:", output)
print("原始数据未修改")
