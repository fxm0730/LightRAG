from pathlib import Path
import csv

base = Path("datasets/C-CLUE-main/data_ner")
out = Path("experiments/data_audit")

source = (base / "source.txt").read_text(
    encoding="utf-8"
).splitlines()

target = (base / "target.txt").read_text(
    encoding="utf-8"
).splitlines()

errors_file = out / "v13_cclue_bio_errors.csv"

with errors_file.open(
    encoding="utf-8-sig", newline=""
) as f:
    errors = list(csv.DictReader(f))

# 根据连续异常归并，而不是把12条记录当成12个实体
groups = {}

for error in errors:
    line = int(error["行号"])
    pos = int(error["位置"])

    groups.setdefault(line, []).append(pos)

result = []

for line, positions in sorted(groups.items()):
    positions.sort()

    spans = []
    current = [positions[0]]

    for pos in positions[1:]:
        if pos == current[-1] + 1:
            current.append(pos)
        else:
            spans.append(current)
            current = [pos]

    spans.append(current)

    tokens = source[line - 1].split()
    tags = target[line - 1].split()

    for span in spans:
        start = span[0]
        end = span[-1]

        result.append({
            "文本行号": line,
            "起始位置": start,
            "结束位置": end,
            "Token数量": len(span),
            "候选实体文本": "".join(tokens[start:end+1]),
            "原始标签": " ".join(tags[start:end+1]),
            "候选修正标签": " ".join(
                ["B-JOB"] +
                ["I-JOB"] * (len(span)-1)
            ),
            "前一Token": tokens[start-1] if start > 0 else "",
            "前一标签": tags[start-1] if start > 0 else "",
            "人工审核结论": "待确认",
            "是否批准修复": "否",
            "审核依据": ""
        })

output = out / "v13_bio_boundary_adjudication.csv"

with output.open(
    "w", encoding="utf-8-sig", newline=""
) as f:
    writer = csv.DictWriter(
        f, fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

assert len(result) == 5

print("=" * 65)
print("BIO边界异常归并审核")
print("=" * 65)

for row in result:
    print(
        row["文本行号"],
        row["候选实体文本"],
        "|",
        row["原始标签"],
        "=>",
        row["候选修正标签"]
    )

print("\n连续异常片段:", len(result))
print("原始BIO异常:", len(errors))
print("输出:", output)
print("原始数据未修改")
print("自动修复: 0")
