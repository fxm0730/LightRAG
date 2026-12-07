from pathlib import Path
from collections import Counter
import csv

root = Path("datasets/C-CLUE-main/data_ner")

texts = (root / "source.txt").read_text(
    encoding="utf-8"
).splitlines()

labels = (root / "target.txt").read_text(
    encoding="utf-8"
).splitlines()

targets = {
    0xE3AB, 0xE863, 0xE400,
    0xE513, 0xE844, 0xE837
}

records = []

for line_no, (text, label) in enumerate(
    zip(texts, labels), 1
):
    tokens = text.split(" ")
    tags = label.split(" ")

    if len(tokens) != len(tags):
        continue

    for i, token in enumerate(tokens):
        if any(ord(c) in targets for c in token):

            records.append({
                "行号": line_no,
                "Token位置": i,
                "原始字符": repr(token),
                "Unicode": " ".join(
                    f"U+{ord(c):04X}" for c in token
                ),
                "NER标签": tags[i],
                "前文": " ".join(tokens[max(0,i-5):i]),
                "后文": " ".join(tokens[i+1:i+6])
            })

output = Path(
    "experiments/data_audit/pua_evidence.csv"
)

with output.open(
    "w", encoding="utf-8-sig", newline=""
) as f:
    writer = csv.DictWriter(
        f, fieldnames=records[0].keys()
    )
    writer.writeheader()
    writer.writerows(records)

print("证据记录总数:", len(records))
print("字符分布:", Counter(
    r["Unicode"] for r in records
))
print("报告:", output)
print("原始数据未修改")
