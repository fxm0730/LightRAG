from pathlib import Path
from collections import Counter
from transformers import BertTokenizer
import csv
import json

base = Path(
    "datasets/derived/cclue_ner_manual_v1_1"
)

vocab = Path(
    "pretrained_model/chinese_L-12-H-768-A-12/vocab.txt"
)

source = (base / "source.txt").read_text(
    encoding="utf-8"
).splitlines()

target = (base / "target.txt").read_text(
    encoding="utf-8"
).splitlines()

tokenizer = BertTokenizer(
    vocab_file=str(vocab),
    do_lower_case=True
)

label_list = [
    "PAD", "B-LOC", "I-LOC",
    "B-ORG", "I-ORG",
    "B-PER", "I-PER",
    "B-JOB", "I-JOB",
    "O", "[CLS]", "[SEP]"
]

label_map = {
    label: i
    for i, label in enumerate(label_list)
}

stats = Counter()
unknown_labels = Counter()
empty_rows = []
multi_piece = []
long_sequences = []
alignment_errors = []

for line_no, (text, label) in enumerate(
    zip(source, target), 1
):
    text_tokens = text.split(" ")
    labels = label.split(" ")

    if len(text_tokens) != len(labels):
        alignment_errors.append(line_no)
        continue

    stats["样本数"] += 1
    stats["原始字段数"] += len(text_tokens)

    valid_tokens = 0
    model_tokens = 0

    for pos, (token, tag) in enumerate(
        zip(text_tokens, labels)
    ):
        if token == "":
            stats["空字段数"] += 1
            continue

        valid_tokens += 1

        pieces = tokenizer.tokenize(token)

        if not pieces:
            stats["无有效子词Token"] += 1
            continue

        model_tokens += 1
        stats["模型输入Token数"] += 1

        if len(pieces) > 1:
            stats["多子词Token数"] += 1

            if len(multi_piece) < 100:
                multi_piece.append({
                    "行号": line_no,
                    "位置": pos,
                    "原始Token": token,
                    "子词": " ".join(pieces),
                    "原始标签": tag
                })

        if tag not in label_map:
            unknown_labels[tag] += 1

    if len(text_tokens) != valid_tokens:
        empty_rows.append({
            "行号": line_no,
            "空字段数量": len(text_tokens) - valid_tokens
        })

    if model_tokens + 2 > 128:
        long_sequences.append({
            "行号": line_no,
            "有效Token数": model_tokens,
            "超过限制": model_tokens + 2 - 128
        })

output = Path("experiments/data_audit")

output.mkdir(parents=True, exist_ok=True)

def save_csv(name, rows):
    if not rows:
        return

    with (output / name).open(
        "w", encoding="utf-8-sig", newline=""
    ) as f:
        writer = csv.DictWriter(
            f, fieldnames=list(rows[0].keys())
        )
        writer.writeheader()
        writer.writerows(rows)

save_csv("v13_empty_field_samples.csv", empty_rows)
save_csv("v13_multi_wordpiece_samples.csv", multi_piece)
save_csv("v13_long_sequence_samples.csv", long_sequences)

report = {
    "样本总数": len(source),
    "标签行数": len(target),
    "Token字段与标签对齐异常": len(alignment_errors),
    "统计指标": dict(stats),
    "未知标签": dict(unknown_labels),
    "空字段样本数": len(empty_rows),
    "多子词样本记录数": len(multi_piece),
    "超过128长度样本数": len(long_sequences),
    "注意事项": [
        "Tokenizer使用Hugging Face实现",
        "尚未等同验证Google官方FullTokenizer",
        "未修改原始数据",
        "未修改修订数据",
        "未执行模型训练"
    ]
}

path = output / "v13_model_conversion_audit.json"

path.write_text(
    json.dumps(
        report,
        ensure_ascii=False,
        indent=2
    ),
    encoding="utf-8"
)

print("=" * 65)
print("V1.3模型输入转换专项审计")
print("=" * 65)

print(json.dumps(
    report,
    ensure_ascii=False,
    indent=2
))

print("\n审计报告:", path)
print("原始数据未修改")
print("修订数据未修改")
print("没有执行训练")
