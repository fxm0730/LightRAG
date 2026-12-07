from pathlib import Path
from collections import Counter
from itertools import zip_longest
import csv

base = Path("datasets/C-CLUE-main/data_ner")
out = Path("experiments/data_audit")

source = (base / "source.txt").read_text(
    encoding="utf-8"
).splitlines()

target = (base / "target.txt").read_text(
    encoding="utf-8"
).splitlines()

assert len(source) == len(target) == 1902

alignment_errors = []
bio_errors = []
entity_counts = Counter()
label_counts = Counter()

for line_no, (text, labels) in enumerate(
    zip(source, target), 1
):
    tokens = text.split()
    tags = labels.split()

    if len(tokens) != len(tags):
        alignment_errors.append({
            "行号": line_no,
            "文本Token数": len(tokens),
            "标签Token数": len(tags),
            "差异": len(tags) - len(tokens)
        })

    previous_type = None
    previous_valid = False

    for pos, tag in enumerate(tags):
        label_counts[tag] += 1

        if tag == "O":
            previous_type = None
            previous_valid = False
            continue

        if "-" not in tag:
            bio_errors.append({
                "行号": line_no,
                "位置": pos,
                "标签": tag,
                "问题": "标签格式异常"
            })
            previous_type = None
            previous_valid = False
            continue

        prefix, entity_type = tag.split("-", 1)

        if prefix not in ("B", "I") or not entity_type:
            bio_errors.append({
                "行号": line_no,
                "位置": pos,
                "标签": tag,
                "问题": "未知BIO标签"
            })
            previous_type = None
            previous_valid = False
            continue

        if prefix == "B":
            entity_counts[entity_type] += 1
            previous_type = entity_type
            previous_valid = True

        elif prefix == "I":
            if (
                not previous_valid
                or previous_type != entity_type
            ):
                bio_errors.append({
                    "行号": line_no,
                    "位置": pos,
                    "标签": tag,
                    "问题": "孤立I标签或实体类型不一致"
                })

                previous_type = None
                previous_valid = False

            else:
                previous_valid = True

# 保存Token对齐异常
alignment_file = out / "v13_cclue_alignment_errors.csv"

with alignment_file.open(
    "w", encoding="utf-8-sig", newline=""
) as f:
    writer = csv.DictWriter(
        f,
        fieldnames=[
            "行号", "文本Token数", "标签Token数", "差异"
        ]
    )
    writer.writeheader()
    writer.writerows(alignment_errors)

# 保存BIO异常
bio_file = out / "v13_cclue_bio_errors.csv"

with bio_file.open(
    "w", encoding="utf-8-sig", newline=""
) as f:
    writer = csv.DictWriter(
        f,
        fieldnames=["行号", "位置", "标签", "问题"]
    )
    writer.writeheader()
    writer.writerows(bio_errors)

# 保存两个异常行的逐Token对照
detail_file = out / "v13_cclue_alignment_details.csv"

details = []

for line_no in (146, 1441):
    tokens = source[line_no - 1].split()
    tags = target[line_no - 1].split()

    for pos, pair in enumerate(
        zip_longest(tokens, tags, fillvalue="<缺失>")
    ):
        token, tag = pair

        details.append({
            "行号": line_no,
            "Token位置": pos,
            "文本Token": token,
            "对应标签": tag,
            "是否存在缺失": (
                "是" if "<缺失>" in (token, tag) else "否"
            )
        })

with detail_file.open(
    "w", encoding="utf-8-sig", newline=""
) as f:
    writer = csv.DictWriter(
        f,
        fieldnames=list(details[0].keys())
    )
    writer.writeheader()
    writer.writerows(details)

# 汇总报告
lines = [
    "# V1.3 C-CLUE BIO与Token对齐审计",
    "",
    f"- 文本记录：{len(source)}",
    f"- 标签记录：{len(target)}",
    f"- Token长度不一致：{len(alignment_errors)}",
    f"- BIO异常数量：{len(bio_errors)}",
    "",
    "## 一、Token对齐异常",
    ""
]

for item in alignment_errors:
    lines.append(
        f'- 第{item["行号"]}行：'
        f'{item["文本Token数"]} / '
        f'{item["标签Token数"]}'
    )

lines += ["", "## 二、BIO异常", ""]

for item in bio_errors[:200]:
    lines.append(
        f'- 第{item["行号"]}行，位置{item["位置"]}，'
        f'{item["标签"]}：{item["问题"]}'
    )

lines += [
    "",
    "## 三、实体数量（按B标签统计）",
    ""
]

for name, count in sorted(entity_counts.items()):
    lines.append(f"- {name}：{count}")

lines += [
    "",
    "## 四、标签频次",
    ""
]

for name, count in sorted(label_counts.items()):
    lines.append(f"- {name}：{count}")

lines += [
    "",
    "## 五、数据保护",
    "",
    "- 未修改source.txt。",
    "- 未修改target.txt。",
    "- 未删除任何样本。",
    "- 未自动修复BIO标签。",
    "- 未修改训练数据。"
]

report = out / "v13_cclue_bio_alignment_audit.md"

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 65)
print("V1.3 C-CLUE全量BIO审计")
print("=" * 65)

print("样本:", len(source))
print("Token长度异常:", len(alignment_errors))
print("BIO异常:", len(bio_errors))

print("\n实体数量:")
for name, count in sorted(entity_counts.items()):
    print(name, count)

print("\n输出文件:")
print(alignment_file)
print(bio_file)
print(detail_file)
print(report)

print("\n原始数据未修改")
print("没有自动修复")
