from pathlib import Path
import csv

base = Path("datasets/C-CLUE-main/data_ner")
audit = Path("experiments/data_audit")

source = (base / "source.txt").read_text(
    encoding="utf-8"
).splitlines()

target = (base / "target.txt").read_text(
    encoding="utf-8"
).splitlines()

# 五处BIO边界异常
boundary_cases = [
    {
        "编号": "BIO001",
        "line": 1457,
        "start": 3,
        "end": 4,
        "type": "JOB",
        "问题": "官职实体起始标签错误",
        "依据": "合州刺史，合州与刺史为不同实体"
    },
    {
        "编号": "BIO002",
        "line": 1477,
        "start": 54,
        "end": 57,
        "type": "JOB",
        "问题": "官职实体起始标签错误",
        "依据": "荆州开府长史，荆州与开府长史边界明确"
    },
    {
        "编号": "BIO003",
        "line": 1528,
        "start": 56,
        "end": 59,
        "type": "JOB",
        "问题": "实体边界与类型疑似同时错误",
        "依据": "平西将军为完整官职名称，需整体复核"
    },
    {
        "编号": "BIO004",
        "line": 1612,
        "start": 81,
        "end": 82,
        "type": "JOB",
        "问题": "官职实体起始标签错误",
        "依据": "定州长史，定州与长史边界明确"
    },
    {
        "编号": "BIO005",
        "line": 1704,
        "start": 53,
        "end": 54,
        "type": "JOB",
        "问题": "官职实体起始标签错误",
        "依据": "东徐州刺史，东徐州与刺史边界明确"
    }
]

# 额外发现的实体类型疑点
type_cases = [
    {
        "编号": "TYPE001",
        "line": 1477,
        "start": 49,
        "end": 51,
        "问题": "人物实体类型疑似错误",
        "建议类型": "PER",
        "依据": "原文为贺拔胜荆州开府长史，贺拔胜在此处指人物"
    }
]

result = []

def add_record(case, category):
    line = case["line"]
    tokens = source[line - 1].split()
    tags = target[line - 1].split()

    start = case["start"]
    end = case["end"]

    if len(tokens) != len(tags):
        raise ValueError(f"第{line}行Token与标签不对齐")

    original_tokens = tokens[start:end + 1]
    original_tags = tags[start:end + 1]

    if category == "BIO边界审核":
        entity_type = case["type"]

        proposed = (
            ["B-" + entity_type]
            + ["I-" + entity_type] * (end - start)
        )

        proposed_text = " ".join(proposed)

    else:
        entity_type = case["建议类型"]

        proposed = (
            ["B-" + entity_type]
            + ["I-" + entity_type] * (end - start)
        )

        proposed_text = " ".join(proposed)

    result.append({
        "审核编号": case["编号"],
        "审核类别": category,
        "文本行号": line,
        "起始Token位置": start,
        "结束Token位置": end,
        "候选实体文本": "".join(original_tokens),
        "原始标签": " ".join(original_tags),
        "候选修正标签": proposed_text,
        "审核问题": case["问题"],
        "审核依据": case["依据"],
        "人工审核结论": "待确认",
        "是否批准修复": "否",
        "是否修改原始数据": "否",
        "备注": ""
    })

for case in boundary_cases:
    add_record(case, "BIO边界审核")

for case in type_cases:
    add_record(case, "实体类型审核")

output = audit / "v13_bio_boundary_final_adjudication.csv"
report = audit / "v13_bio_boundary_final_adjudication.md"

fields = list(result[0].keys())

with output.open(
    "w", encoding="utf-8-sig", newline=""
) as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(result)

lines = [
    "# V1.3 BIO及实体类型人工裁决表",
    "",
    f"- 审核记录：{len(result)}条",
    "- BIO边界审核：5条",
    "- 实体类型审核：1条",
    "- 全部修正仍为候选方案",
    "- 原始数据修改：0",
    "",
    "## 审核记录",
    ""
]

for r in result:
    lines += [
        f'### {r["审核编号"]}',
        f'- 类别：{r["审核类别"]}',
        f'- 行号：{r["文本行号"]}',
        f'- 候选实体：{r["候选实体文本"]}',
        f'- 原始标签：{r["原始标签"]}',
        f'- 候选标签：{r["候选修正标签"]}',
        f'- 问题：{r["审核问题"]}',
        f'- 依据：{r["审核依据"]}',
        '- 审核状态：待确认',
        '- 批准修复：否',
        ""
    ]

lines += [
    "## 数据保护",
    "",
    "1. 不修改原始source.txt。",
    "2. 不修改原始target.txt。",
    "3. 不删除训练样本。",
    "4. 不修改正式知识图谱。",
    "5. 不修改V1.1 Schema。",
    "6. 不将候选修正直接用于模型训练。",
    ""
]

report.write_text(
    "\n".join(lines),
    encoding="utf-8"
)

print("=" * 65)
print("V1.3正式人工裁决表")
print("=" * 65)

for r in result:
    print(
        r["审核编号"],
        "|",
        r["候选实体文本"],
        "|",
        r["原始标签"],
        "=>",
        r["候选修正标签"]
    )

print("\n审核记录:", len(result))
print("BIO边界审核:", len(boundary_cases))
print("实体类型审核:", len(type_cases))
print("批准修复: 0")
print("原始数据修改: 0")
print("\n输出:")
print(output)
print(report)
