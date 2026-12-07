from pathlib import Path
import csv

root = Path("datasets/C-CLUE-main/data_ner")

src = (root / "source.txt").read_text(
    encoding="utf-8"
).splitlines()

tgt = (root / "target.txt").read_text(
    encoding="utf-8"
).splitlines()

output = Path(
    "experiments/data_audit/two_bad_samples.csv"
)

records = []

for line_no in [146, 1441]:

    tokens = src[line_no - 1].split()
    labels = tgt[line_no - 1].split()

    print("\n" + "=" * 70)
    print("原始行号:", line_no)
    print("文本Token:", len(tokens))
    print("标签Token:", len(labels))

    for i in range(max(len(tokens), len(labels))):

        token = tokens[i] if i < len(tokens) else "<无对应文本>"
        label = labels[i] if i < len(labels) else "<无对应标签>"

        status = (
            "正常位置"
            if i < len(tokens) and i < len(labels)
            else "超出文本范围"
            if i >= len(tokens)
            else "缺少标签"
        )

        records.append({
            "原始行号": line_no,
            "位置": i,
            "文本Token": token,
            "标签": label,
            "检查状态": status
        })

        print(
            f"{i:03d} | {token:10s} | "
            f"{label:12s} | {status}"
        )

with output.open(
    "w",
    encoding="utf-8-sig",
    newline=""
) as f:

    writer = csv.DictWriter(
        f,
        fieldnames=records[0].keys()
    )

    writer.writeheader()
    writer.writerows(records)

print("\n审计报告:", output)
print("原始文件未修改")
