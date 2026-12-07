from pathlib import Path
import csv
import ast
import re
from collections import Counter

base = Path("experiments/data_audit")

source = base / "manual_review_highrisk_assistant_review.csv"
output = base / "warfare_R054_R089_provenance.csv"

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

pattern = re.compile(
    r'(R054|R089):\s*(\[[\s\S]*?\])(?=\s*\|\||$)'
)

result = []

for group in rows:
    for side in ["A集合三元组", "B集合三元组"]:
        value = group.get(side, "") or ""

        for match in pattern.finditer(value):
            rid = match.group(1)
            triples = ast.literal_eval(match.group(2))

            for triple in triples:
                if triple[1] != "作战":
                    continue

                item = {
                    "审查组": group["审查组编号"],
                    "复核编号": rid,
                    "数据集合": side,
                    "主体": triple[0],
                    "关系": triple[1],
                    "客体": triple[2],
                    "原文": group.get("原文", "")
                }

                for field in [
                    "source_id",
                    "file_path",
                    "文献题名",
                    "页码"
                ]:
                    if field in group:
                        item[field] = group[field]

                result.append(item)

if not result:
    raise ValueError("没有找到R054/R089作战关系")

fields = list(result[0].keys())

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(result)

print("=" * 80)
print("R054 / R089 原文溯源核验")
print("=" * 80)

for rid in ["R054", "R089"]:
    subset = [r for r in result if r["复核编号"] == rid]

    print(f"\n===== {rid} =====")
    print("作战关系数量:", len(subset))

    for r in subset:
        print(
            f'{r["数据集合"]}: '
            f'{r["主体"]} → {r["客体"]}'
        )

    texts = {r["原文"] for r in subset}
    print("原文是否唯一:", len(texts) == 1)

    for text in texts:
        print("原文内容:", text)

print("\n===== 两组原文比较 =====")

texts = {
    rid: {
        r["原文"] for r in result
        if r["复核编号"] == rid
    }
    for rid in ["R054", "R089"]
}

print(
    "R054与R089原文完全相同:",
    texts["R054"] == texts["R089"]
)

print("\n来源记录统计:")
print(Counter(
    (r["复核编号"], r["数据集合"])
    for r in result
))

print("\n输出文件:", output)
print("原始复核文件未修改")
print("知识图谱数据未修改")
print("Schema未修改")
print("训练数据未修改")
print("验收: 完成原文溯源，等待语义判定")
