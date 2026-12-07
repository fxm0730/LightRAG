from pathlib import Path
import json
import csv
from collections import defaultdict

root = Path("datasets/C-CLUE-main/raw_data_guwen")

targets = {
    0xE3AB, 0xE863, 0xE400,
    0xE513, 0xE844, 0xE837
}

mapping = defaultdict(list)

for file in sorted(root.glob("*.json")):
    with file.open(encoding="utf-8") as f:

        for line_no, line in enumerate(f, 1):
            if not line.strip():
                continue

            item = json.loads(line)
            spo = item.get("spo_list", {})

            for field in ["subject", "object"]:
                entity = spo.get(field, "")

                if not isinstance(entity, str):
                    continue

                for char in entity:
                    if ord(char) in targets:
                        code = f"U+{ord(char):04X}"

                        mapping[code].append({
                            "文件": file.name,
                            "记录行号": line_no,
                            "实体字段": field,
                            "原始实体": entity,
                            "关系": spo.get("predicate", ""),
                            "实体类型": spo.get(
                                field + "_type", ""
                            ),
                            "原文": item.get("text", "")
                        })

output = Path(
    "experiments/data_audit/pua_entity_mapping.csv"
)

records = []

for code, items in sorted(mapping.items()):
    print("\n", code, "实体记录数:", len(items))

    for item in items:
        print(
            item["文件"],
            item["记录行号"],
            item["实体字段"],
            item["原始实体"],
            item["关系"],
            item["实体类型"]
        )

        records.append({
            "Unicode": code,
            **item
        })

with output.open(
    "w", encoding="utf-8-sig", newline=""
) as f:

    fields = [
        "Unicode", "文件", "记录行号",
        "实体字段", "原始实体",
        "关系", "实体类型", "原文"
    ]

    writer = csv.DictWriter(
        f, fieldnames=fields
    )

    writer.writeheader()
    writer.writerows(records)

print("\n===== 最终统计 =====")
print("实体字段命中总数:", len(records))
print("涉及字符种类:", len(mapping))
print("输出文件:", output)
print("原始数据未修改")
