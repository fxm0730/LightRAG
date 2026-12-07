from pathlib import Path
from collections import Counter
import csv

root = Path(
    "datasets/C-CLUE-main/sequence_labeling_data_guwen"
)

output = Path(
    "experiments/data_audit"
)

records = []

for split in ["train", "valid", "test"]:

    folder = root / split

    texts = (
        folder / "token_in.txt"
    ).read_text(encoding="utf-8").splitlines()

    labels = (
        folder / "token_label_and_one_prdicate_out.txt"
    ).read_text(encoding="utf-8").splitlines()

    assert len(texts) == len(labels)

    stats = Counter()

    for line_no, (text, label) in enumerate(
        zip(texts, labels), 1
    ):

        text_part, predicate = text.rsplit("\t", 1)
        label_part, label_predicate = label.rsplit("\t", 1)

        text_token = text_part.split(" ")
        token_label = label_part.split(" ")

        assert len(text_token) == len(token_label)
        assert predicate == label_predicate

        original_length = len(text_token)

        tokens_b = [predicate] * len(text_token)

        # 严格模拟原论文截断函数
        while True:
            total = len(text_token) + len(tokens_b)

            if total <= 125:
                break

            if len(text_token) > len(tokens_b):
                text_token.pop()
            else:
                tokens_b.pop()

        retained_text = len(text_token)
        retained_predicate = len(tokens_b)

        # 模拟原代码 zip 的标签处理
        retained_labels = token_label[:retained_text]

        # CLS + 文本 + SEP + 关系 + SEP
        actual_length = (
            retained_text + retained_predicate + 3
        )

        stats["样本数"] += 1
        stats["截断样本"] += (
            original_length > retained_text
        )

        stats["丢弃文本Token"] += (
            original_length - retained_text
        )

        stats["实际输入长度"] += actual_length

        assert len(retained_labels) == retained_text
        assert actual_length <= 128

        records.append({
            "数据集": split,
            "原始行号": line_no,
            "关系类型": predicate,
            "原始Token数": original_length,
            "保留文本Token数": retained_text,
            "保留关系Token数": retained_predicate,
            "丢弃文本Token数": original_length-retained_text,
            "模型输入长度": actual_length,
            "标签保留数量": len(retained_labels)
        })

    print(f"\n===== {split} =====")

    for key, value in stats.items():
        print(f"{key}: {value}")

csv_path = output / "original_truncation_simulation.csv"

with csv_path.open(
    "w", encoding="utf-8-sig", newline=""
) as f:

    writer = csv.DictWriter(
        f,
        fieldnames=records[0].keys()
    )

    writer.writeheader()
    writer.writerows(records)

print("\n模拟完成")
print("总记录:", len(records))
print("结果:", csv_path)
