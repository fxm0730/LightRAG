from pathlib import Path
from collections import Counter
from transformers import BertTokenizer
import csv

root = Path("datasets/C-CLUE-main/data_ner")

model_dir = Path(
    "pretrained_model/chinese_L-12-H-768-A-12"
)

tokenizer = BertTokenizer(
    vocab_file=str(model_dir / "vocab.txt")
)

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

    for position, (token, tag) in enumerate(
        zip(text_fields, label_fields)
    ):

        bert_tokens = tokenizer.tokenize(token)

        if len(bert_tokens) == 0:

            records.append({
                "原始行号": line_no,
                "字段位置": position,
                "原始字段": repr(token),
                "是否为空字符串": token == "",
                "对应标签": tag,
                "前一个字段": (
                    text_fields[position-1]
                    if position > 0 else ""
                ),
                "后一个字段": (
                    text_fields[position+1]
                    if position+1 < len(text_fields)
                    else ""
                )
            })

print("===== 全部Tokenizer空输出审计 =====")

print("Tokenizer返回空列表的字段总数:", len(records))

print("\n===== 类型统计 =====")

print(Counter(
    "空字符串" if x["是否为空字符串"]
    else "非空字符串"
    for x in records
))

print("\n===== 标签统计 =====")

print(Counter(
    x["对应标签"] for x in records
))

print("\n===== 异常字段详情 =====")

for item in records:
    print(item)

output = Path(
    "experiments/data_audit/"
    "all_tokenizer_empty_fields.csv"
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
            "原始行号", "字段位置", "原始字段",
            "是否为空字符串", "对应标签",
            "前一个字段", "后一个字段"
        ]
    )

    writer.writeheader()
    writer.writerows(records)

print("\n审计文件:", output)
print("原始数据未修改")
