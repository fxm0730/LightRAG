from pathlib import Path
from collections import Counter
from transformers import BertTokenizer
import csv
import json

base = Path("datasets/derived/cclue_ner_manual_v1_1")
audit = Path("experiments/data_audit")

source = (base / "source.txt").read_text(
    encoding="utf-8"
).splitlines()

target = (base / "target.txt").read_text(
    encoding="utf-8"
).splitlines()

tokenizer = BertTokenizer(
    vocab_file="pretrained_model/chinese_L-12-H-768-A-12/vocab.txt",
    do_lower_case=True
)

unknown = []
no_piece = []
truncation = []
boundary = []

for line_no, (text, label) in enumerate(
    zip(source, target), 1
):
    tokens = text.split(" ")
    tags = label.split(" ")

    if len(tokens) != len(tags):
        raise ValueError(f"第{line_no}行原始对齐异常")

    valid = []

    for pos, (token, tag) in enumerate(zip(tokens, tags)):
        if not token:
            continue

        pieces = tokenizer.tokenize(token)

        if not pieces:
            no_piece.append({
                "行号": line_no,
                "位置": pos,
                "Token": token,
                "标签": tag
            })
            continue

        valid.append({
            "位置": pos,
            "Token": token,
            "标签": tag
        })

        if tag not in {
            "PAD", "B-LOC", "I-LOC",
            "B-ORG", "I-ORG",
            "B-PER", "I-PER",
            "B-JOB", "I-JOB", "O",
            "[CLS]", "[SEP]"
        }:
            unknown.append({
                "行号": line_no,
                "位置": pos,
                "Token": token,
                "未知标签": tag
            })

    if len(valid) > 126:
        kept = valid[:126]
        dropped = valid[126:]

        first_dropped = dropped[0]
        last_kept = kept[-1]

        # 判断截断位置是否处于同一个BIO实体内部
        last_tag = last_kept["标签"]
        next_tag = first_dropped["标签"]

        cuts_entity = (
            last_tag.startswith(("B-", "I-"))
            and next_tag.startswith("I-")
            and last_tag.split("-", 1)[-1]
                == next_tag.split("-", 1)[-1]
        )

        record = {
            "行号": line_no,
            "有效Token数": len(valid),
            "保留Token数": 126,
            "丢弃Token数": len(dropped),
            "最后保留Token": last_kept["Token"],
            "最后保留标签": last_tag,
            "首个丢弃Token": first_dropped["Token"],
            "首个丢弃标签": next_tag,
            "是否截断实体内部": "是" if cuts_entity else "否"
        }

        truncation.append(record)

        if cuts_entity:
            boundary.append(record)

def save(name, rows):
    if not rows:
        return

    with (audit / name).open(
        "w", encoding="utf-8-sig", newline=""
    ) as f:
        writer = csv.DictWriter(
            f, fieldnames=list(rows[0].keys())
        )
        writer.writeheader()
        writer.writerows(rows)

save("v13_unknown_label_positions.csv", unknown)
save("v13_no_piece_positions.csv", no_piece)
save("v13_truncation_details.csv", truncation)
save("v13_truncation_entity_boundaries.csv", boundary)

report = {
    "未知标签位置数": len(unknown),
    "无有效子词位置数": len(no_piece),
    "超过126个文本Token的样本数": len(truncation),
    "截断疑似位于实体内部的样本数": len(boundary),
    "未知标签分布": dict(Counter(
        x["未知标签"] for x in unknown
    )),
    "数据修改": 0,
    "训练执行": False
}

(audit / "v13_conversion_risk_summary.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print("=" * 65)
print("V1.3模型转换风险专项审计")
print("=" * 65)
print(json.dumps(report, ensure_ascii=False, indent=2))

print("\n输出目录:", audit)
print("原始数据未修改")
print("修订数据未修改")
print("没有执行训练")
