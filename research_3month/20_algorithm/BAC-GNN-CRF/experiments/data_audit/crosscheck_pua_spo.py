from pathlib import Path
import json
import csv

root = Path("datasets/C-CLUE-main/raw_data_guwen")

targets = {
    0xE3AB, 0xE863, 0xE400,
    0xE513, 0xE844, 0xE837
}

records = []

for file in sorted(root.glob("*.json")):

    with file.open(encoding="utf-8") as f:

        for line_no, line in enumerate(f, 1):

            if not line.strip():
                continue

            item = json.loads(line)

            text = item.get("text", "")
            spo = item.get("spo_list", {})

            subject = spo.get("subject", "")
            obj = spo.get("object", "")

            found = {
                f"U+{ord(c):04X}"
                for value in [text, subject, obj]
                for c in value
                if ord(c) in targets
            }

            if not found:
                continue

            record = {
                "文件": file.name,
                "原始记录行号": line_no,
                "Unicode": ";".join(sorted(found)),
                "原始文本": text,
                "主体": subject,
                "关系": spo.get("predicate", ""),
                "客体": obj,
                "主体类型": spo.get("subject_type", ""),
                "客体类型": spo.get("object_type", "")
            }

            records.append(record)

            print("\n" + "=" * 70)
            for key, value in record.items():
                print(f"{key}: {value}")

output = Path(
    "experiments/data_audit/pua_spo_crosscheck.csv"
)

with output.open(
    "w", encoding="utf-8-sig", newline=""
) as f:

    if records:
        writer = csv.DictWriter(
            f, fieldnames=records[0].keys()
        )
        writer.writeheader()
        writer.writerows(records)

print("\n===== 交叉核验结束 =====")
print("命中记录:", len(records))
print("输出文件:", output)
print("原始JSON未修改")
