from pathlib import Path
import csv
import shutil

base = Path("datasets/C-CLUE-main/data_ner")
audit = Path("experiments/data_audit")

# 独立输出目录，不覆盖原始数据
out = Path("datasets/derived/cclue_ner_manual_v1_1")

source_file = base / "source.txt"
target_file = base / "target.txt"

if out.exists():
    raise FileExistsError(
        f"输出目录已存在，为防止覆盖，停止执行：{out}"
    )

source = source_file.read_text(
    encoding="utf-8"
).splitlines()

target = target_file.read_text(
    encoding="utf-8"
).splitlines()

if len(source) != 1902 or len(target) != 1902:
    raise ValueError("原始数据数量不符合预期")

# 六项已获批准的人工修正
cases = [
    {
        "id": "BIO001",
        "line": 1457,
        "start": 3,
        "end": 4,
        "entity": "刺史",
        "old": ["I-JOB", "I-JOB"],
        "new": ["B-JOB", "I-JOB"],
        "reason": "官职实体起始边界修正"
    },
    {
        "id": "BIO002",
        "line": 1477,
        "start": 54,
        "end": 57,
        "entity": "开府长史",
        "old": ["I-JOB"] * 4,
        "new": ["B-JOB", "I-JOB", "I-JOB", "I-JOB"],
        "reason": "官职实体起始边界修正"
    },
    {
        "id": "BIO003",
        "line": 1528,
        "start": 56,
        "end": 59,
        "entity": "平西将军",
        "old": ["B-LOC", "I-LOC", "I-JOB", "I-JOB"],
        "new": ["B-JOB", "I-JOB", "I-JOB", "I-JOB"],
        "reason": "官职实体类型及边界修正"
    },
    {
        "id": "BIO004",
        "line": 1612,
        "start": 81,
        "end": 82,
        "entity": "长史",
        "old": ["I-JOB", "I-JOB"],
        "new": ["B-JOB", "I-JOB"],
        "reason": "官职实体起始边界修正"
    },
    {
        "id": "BIO005",
        "line": 1704,
        "start": 53,
        "end": 54,
        "entity": "刺史",
        "old": ["I-JOB", "I-JOB"],
        "new": ["B-JOB", "I-JOB"],
        "reason": "官职实体起始边界修正"
    },
    {
        "id": "TYPE001",
        "line": 1477,
        "start": 49,
        "end": 51,
        "entity": "贺拔胜",
        "old": ["B-JOB", "I-JOB", "I-JOB"],
        "new": ["B-PER", "I-PER", "I-PER"],
        "reason": "人物实体类型修正"
    }
]

# 先检查所有修改条件，再执行任何修改
for c in cases:
    idx = c["line"] - 1
    tokens = source[idx].split()
    tags = target[idx].split()

    if len(tokens) != len(tags):
        raise ValueError(f'{c["id"]}所在行Token不对齐')

    start, end = c["start"], c["end"]

    actual_text = "".join(tokens[start:end + 1])
    actual_tags = tags[start:end + 1]

    if actual_text != c["entity"]:
        raise ValueError(
            f'{c["id"]}文本不匹配：{actual_text}'
        )

    if actual_tags != c["old"]:
        raise ValueError(
            f'{c["id"]}原始标签不匹配：{actual_tags}'
        )

# 在内存中创建副本
revised = [line.split() for line in target]

for c in cases:
    idx = c["line"] - 1
    start, end = c["start"], c["end"]

    revised[idx][start:end + 1] = c["new"]

# 保留原始数据中已经发现的两处未解决异常
known_mismatches = {
    146: 2,
    1441: 10
}

# 其他所有样本必须对齐
for i, (text_line, tags) in enumerate(
    zip(source, revised), 1
):
    difference = (
        len(tags) - len(text_line.split())
    )

    expected = known_mismatches.get(i, 0)

    if difference != expected:
        raise ValueError(
            f"第{i}行Token差异异常："
            f"实际{difference}，预期{expected}"
        )

# 创建独立目录
out.mkdir(parents=True)

# 原始文本原样复制
shutil.copy2(source_file, out / "source.txt")

# 仅写入修订后的标签副本
(out / "target.txt").write_text(
    "\n".join(" ".join(tags) for tags in revised) + "\n",
    encoding="utf-8"
)

# 保存修改记录
change_file = out / "manual_correction_log.csv"

with change_file.open(
    "w", encoding="utf-8-sig", newline=""
) as f:
    writer = csv.DictWriter(
        f,
        fieldnames=[
            "审核编号", "原文行号", "Token起始位置",
            "Token结束位置", "实体文本",
            "原始标签", "修订标签",
            "修订依据", "审核状态"
        ]
    )
    writer.writeheader()

    for c in cases:
        writer.writerow({
            "审核编号": c["id"],
            "原文行号": c["line"],
            "Token起始位置": c["start"],
            "Token结束位置": c["end"],
            "实体文本": c["entity"],
            "原始标签": " ".join(c["old"]),
            "修订标签": " ".join(c["new"]),
            "修订依据": c["reason"],
            "审核状态": "人工批准"
        })

# 保存修订报告
report = [
    "# C-CLUE人工标注修订报告",
    "",
    "- 版本：manual_v1.1",
    "- 原始样本：1902条",
    "- 批准修正项目：6项",
    "- 修改原始文件：否",
    "- 删除样本：0",
    "",
    "## 修订记录",
    ""
]

for c in cases:
    report += [
        f'### {c["id"]}',
        f'- 原文行号：{c["line"]}',
        f'- 实体：{c["entity"]}',
        f'- 原始标签：{" ".join(c["old"])}',
        f'- 修订标签：{" ".join(c["new"])}',
        f'- 修订依据：{c["reason"]}',
        ""
    ]

report += [
    "## 数据保护",
    "",
    "- 原始source.txt未修改。",
    "- 原始target.txt未修改。",
    "- 所有样本保留。",
    "- 修订数据独立存储。",
    "- 所有修改均保留记录。",
    "- 本版本尚待全量质量验收。"
]

(out / "修订报告.md").write_text(
    "\n".join(report) + "\n",
    encoding="utf-8"
)

print("=" * 65)
print("C-CLUE人工标注修订完成")
print("=" * 65)
print("原始样本:", len(source))
print("批准修正:", len(cases))
print("修改Token位置:", sum(
    len(c["old"]) for c in cases
))
print("原始文件修改: 0")
print("删除样本: 0")
print("\n输出目录:", out)
print("source.txt: 原样复制")
print("target.txt: 修订副本")
print("manual_correction_log.csv: 已生成")
print("修订报告.md: 已生成")
