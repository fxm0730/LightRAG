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

records = []

for line_no, (text, label) in enumerate(
    zip(texts, labels), 1
):

    text_fields = text.split(" ")
    label_fields = label.split(" ")

    if len(text_fields) != len(label_fields):
        continue

    for position, token in enumerate(text_fields):

        if token == "":
            records.append({
                "原始行号": line_no,
                "字段位置": position,
                "对应标签": label_fields[position],
                "前一个文本字段": (
                    text_fields[position-1]
                    if position > 0 else ""
                ),
                "后一个文本字段": (
                    text_fields[position+1]
                    if position+1 < len(text_fields)
                    else ""
                )
            })

print("===== 空字段标签审计 =====")

counter = Counter(
    item["对应标签"] for item in records
)

print("空字段总数:", len(records))
print("\n对应标签分布:")

for label, count in counter.most_common():
    print(label, count)

print("\n===== 逐条记录 =====")

for item in records:
    print(item)

output = Path(
    "experiments/data_audit/empty_field_label_audit.csv"
)

with output.open(
    "w",
    encoding="utf-8-sig",
    newline=""
) as f:

    writer = csv.DictWriter(
        f,
        fieldnames=records[0].keys()
        if records else [
            "原始行号", "字段位置", "对应标签",
            "前一个文本字段", "后一个文本字段"
        ]
    )

    writer.writeheader()
    writer.writerows(records)

print("\n审计报告:", output)
print("原始数据未修改")
