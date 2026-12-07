from pathlib import Path
from itertools import zip_longest
import csv

base = Path("datasets/derived/cclue_ner_manual_v1_1")
out = Path("experiments/data_audit")

source = (base / "source.txt").read_text(
    encoding="utf-8"
).splitlines()

target = (base / "target.txt").read_text(
    encoding="utf-8"
).splitlines()

details = []

for line_no in (146, 1441):
    tokens = source[line_no - 1].split()
    tags = target[line_no - 1].split()

    print("\n" + "=" * 75)
    print(f"第{line_no}行对齐异常")
    print("=" * 75)

    print("文本Token:", len(tokens))
    print("标签Token:", len(tags))
    print("差异:", len(tags) - len(tokens))

    for pos, (token, tag) in enumerate(
        zip_longest(tokens, tags, fillvalue="<缺失>")
    ):
        item = {
            "文本行号": line_no,
            "Token位置": pos,
            "文本Token": token,
            "对应标签": tag,
            "是否文本缺失": "是" if token == "<缺失>" else "否",
            "是否标签缺失": "是" if tag == "<缺失>" else "否"
        }

        details.append(item)

        print(
            f'{pos:03d} | {token:12s} | {tag}'
        )

output = out / "v13_remaining_alignment_details.csv"

with output.open(
    "w", encoding="utf-8-sig", newline=""
) as f:
    writer = csv.DictWriter(
        f,
        fieldnames=list(details[0].keys())
    )
    writer.writeheader()
    writer.writerows(details)

print("\n" + "=" * 75)
print("诊断完成")
print("=" * 75)
print("检查行数: 2")
print("输出:", output)
print("原始文本未修改")
print("修订标签未修改")
print("没有自动修复")
