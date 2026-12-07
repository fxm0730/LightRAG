from pathlib import Path
from transformers import BertTokenizer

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

print("===== 原论文预处理复现 =====")

for line_no in [146, 1441]:

    exa = texts[line_no - 1].split(" ")
    la = labels[line_no - 1].split(" ")

    tokens_a = []
    labellist = []

    for i, token in enumerate(exa):

        tt = tokenizer.tokenize(token)

        if len(tt) == 1:
            tokens_a.append(tt[0])
            labellist.append(la[i])

        elif len(tt) > 1:
            tokens_a.append(tt[0])
            labellist.append(la[i])

    print("\n原始行号:", line_no)
    print("原始文本字段数:", len(exa))
    print("原始标签字段数:", len(la))
    print("处理后文本Token数:", len(tokens_a))
    print("处理后标签数:", len(labellist))
    print("文本与标签数量一致:", len(tokens_a) == len(labellist))

    print("空字段数量:", sum(x == "" for x in exa))

    print("标签数量统计:")
    from collections import Counter
    print(Counter(labellist))

    assert len(tokens_a) == len(labellist)

print("\n===== 测试结束 =====")
