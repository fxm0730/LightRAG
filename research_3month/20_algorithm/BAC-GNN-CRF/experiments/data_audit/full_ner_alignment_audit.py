from pathlib import Path
import csv

root = Path("datasets/C-CLUE-main/data_ner")

datasets = {
    "train": ("source.txt", "target.txt"),
    "dev": ("dev.txt", "dev-label.txt"),
    "test": ("test1.txt", "test_tgt.txt"),
}

output = Path(
    "experiments/data_audit/full_ner_alignment_audit.csv"
)

records = []

for split, (text_file, label_file) in datasets.items():

    texts = (root / text_file).read_text(
        encoding="utf-8"
    ).splitlines()

    labels = (root / label_file).read_text(
        encoding="utf-8"
    ).splitlines()

    print(f"\n===== {split} =====")
    print("文本行数:", len(texts))
    print("标签行数:", len(labels))

    if len(texts) != len(labels):
        print("警告：文本和标签行数不一致")

    for i in range(max(len(texts), len(labels))):

        if i >= len(texts):
            text_tokens = []
        else:
            text_tokens = texts[i].split()

        if i >= len(labels):
            label_tokens = []
        else:
            label_tokens = labels[i].split()

        if len(text_tokens) != len(label_tokens):

            records.append({
                "数据集": split,
                "原始行号": i + 1,
                "文本Token数": len(text_tokens),
                "标签Token数": len(label_tokens),
                "差异": len(label_tokens) - len(text_tokens),
                "文本": " ".join(text_tokens),
                "标签": " ".join(label_tokens)
            })

    print(
        "长度不一致记录:",
        sum(r["数据集"] == split for r in records)
    )

with output.open(
    "w",
    encoding="utf-8-sig",
    newline=""
) as f:

    if records:
        writer = csv.DictWriter(
            f,
            fieldnames=records[0].keys()
        )
        writer.writeheader()
        writer.writerows(records)

    else:
        f.write("全部记录Token数量一致\n")

print("\n===== 全量扫描结果 =====")
print("异常记录总数:", len(records))
print("审计文件:", output)
print("原始数据未修改")
