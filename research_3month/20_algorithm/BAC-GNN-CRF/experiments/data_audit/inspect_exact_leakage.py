from pathlib import Path
from collections import defaultdict
import json
import csv

root = Path("datasets/C-CLUE-main/raw_data_guwen")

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

            groups[(text, triple)].append({
                "集合": split,
                "文件": file.name,
                "原始行号": line_no,
                "主体": triple[0],
                "关系": triple[1],
                "客体": triple[2],
                "原文": text
            })

results = []

for (text, triple), records in groups.items():
    splits = {r["集合"] for r in records}

    if len(splits) < 2:
        continue

    print("\n" + "=" * 80)
    print("主体:", triple[0])
    print("关系:", triple[1])
    print("客体:", triple[2])
    print("涉及集合:", sorted(splits))
    print("原文:", text)

    for r in records:
        print(
            r["文件"],
            "第", r["原始行号"], "行",
            "|", r["集合"]
        )
        results.append(r)

output = Path(
    "experiments/data_audit/exact_leakage_details.csv"
)

with output.open(
    "w", encoding="utf-8-sig", newline=""
) as f:
    fields = [
        "集合", "文件", "原始行号",
        "主体", "关系", "客体", "原文"
    ]
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(results)

print("\n===== 精确重复定位完成 =====")
print("跨集合相同三元组记录数:", len(results))
print("输出:", output)
print("原始数据未修改")
