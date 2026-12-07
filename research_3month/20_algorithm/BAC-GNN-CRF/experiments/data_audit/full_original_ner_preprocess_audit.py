from pathlib import Path
from collections import Counter
from transformers import BertTokenizer
import csv

root = Path("datasets/C-CLUE-main/data_ner")
model_dir = Path("pretrained_model/chinese_L-12-H-768-A-12")

tokenizer = BertTokenizer(
    vocab_file=str(model_dir / "vocab.txt")
)

datasets = {
    "train": ("source.txt", "target.txt"),
    "dev": ("dev.txt", "dev-label.txt"),
    "test": ("test1.txt", "test_tgt.txt"),
}

records = []

for split, (text_file, label_file) in datasets.items():

    texts = (root / text_file).read_text(
        encoding="utf-8"
    ).splitlines()

    labels = (root / label_file).read_text(
        encoding="utf-8"
    ).splitlines()

    print(f"\n===== {split} =====")

    if len(texts) != len(labels):
        print("行数不一致:", len(texts), len(labels))

    stats = Counter()

    for i in range(min(len(texts), len(labels))):

        exa = texts[i].split(" ")
        la = labels[i].split(" ")

        if len(exa) != len(la):
            stats["原始字段不一致"] += 1
            continue

        tokens_a = []
        labellist = []

        for j, token in enumerate(exa):

            tt = tokenizer.tokenize(token)

            if len(tt) >= 1:
                tokens_a.append(tt[0])
                labellist.append(la[j])
            else:
                stats["空字段同步跳过"] += 1

        if len(tokens_a) != len(labellist):
            stats["处理后不一致"] += 1

        if len(tokens_a) != len(set(range(len(labellist)))):
            pass

        stats["完成处理样本"] += 1

        if len(tokens_a) != len(la) - stats["空字段同步跳过"]:
            pass

        if len(tokens_a) > 510:
            stats["超过BERT单句长度"] += 1

    print("文本行数:", len(texts))
    print("标签行数:", len(labels))
    print("审计统计:", dict(stats))

    records.append({
        "数据集": split,
        "文本行数": len(texts),
        "标签行数": len(labels),
        "完成处理样本": stats["完成处理样本"],
        "空字段同步跳过": stats["空字段同步跳过"],
        "原始字段不一致": stats["原始字段不一致"],
        "超过BERT单句长度": stats["超过BERT单句长度"],
    })

output = Path(
    "experiments/data_audit/full_original_ner_preprocess_summary.csv"
)

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=records[0].keys()
    )
    writer.writeheader()
    writer.writerows(records)

print("\n审计报告:", output)
print("原始数据未修改")
