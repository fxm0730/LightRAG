from pathlib import Path
from collections import defaultdict, Counter
import csv

base = Path("experiments/data_audit")

source = base / "warfare_duplicate_source_trace.csv"
output = base / "warfare_unique_fact_candidates_12.csv"
report = base / "warfare_unique_fact_candidates_report.md"

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if len(rows) != 18:
    raise ValueError("来源记录必须为18条")

attackers = {"齐", "韩", "魏", "赵", "宋", "中山"}

groups = defaultdict(list)

for row in rows:
    key = (
        row["主体"],
        row["关系"],
        row["客体"]
    )
    groups[key].append(row)

result = []

for (subject, predicate, obj), items in groups.items():

    if subject in attackers and obj == "秦":
        direction = "符合原文方向"
        judgment = "候选保留"

    elif subject == "秦" and obj in attackers:
        direction = "疑似方向错误"
        judgment = "候选反向修正，待人工确认"

    else:
        direction = "无法判断"
        judgment = "待核验"

    references = [
        f'{r["复核编号"]}/{r["数据集合"]}'
        for r in items
    ]

    result.append({
        "规范主体候选": subject,
        "原始关系": predicate,
        "规范客体候选": obj,
        "来源记录数量": len(items),
        "来源复核编号": ";".join(
            sorted(set(r["复核编号"] for r in items))
        ),
        "来源明细": ";".join(references),
        "方向核验": direction,
        "初步处理建议": judgment,
        "最终人工结论": "待人工确认",
        "是否修改原始数据": "否"
    })

result.sort(
    key=lambda r: (
        r["方向核验"],
        r["规范主体候选"],
        r["规范客体候选"]
    )
)

if len(result) != 12:
    raise ValueError("唯一事实数量不等于12")

if sum(r["来源记录数量"] for r in result) != 18:
    raise ValueError("来源记录无法完整对应")

counts = Counter(r["方向核验"] for r in result)
duplicates = sum(
    r["来源记录数量"] - 1 for r in result
)

assert counts["符合原文方向"] == 6
assert counts["疑似方向错误"] == 6
assert duplicates == 6

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

lines = [
    "# 作战关系12条唯一事实候选报告",
    "",
    "## 一、数据统计",
    "",
    "- 原始来源记录：18条",
    "- 唯一事实候选：12条",
    "- 重复来源记录：6条",
    "",
    "## 二、方向统计",
    ""
]

for key, value in counts.items():
    lines.append(f"- {key}：{value}条")

lines += [
    "",
    "## 三、审计原则",
    "",
    "- 唯一事实候选不等于已经确认的历史事实。",
    "- 原始来源记录全部保留。",
    "- 每条候选事实保留来源编号。",
    "- 不自动反转作战关系。",
    "- 不删除重复来源。",
    "- 不修改Schema和训练数据。",
    "",
    "## 四、验收",
    "",
    "- 12条唯一候选。",
    "- 18条来源记录完整映射。",
    "- 6条重复记录。",
    "- 最终人工确认状态全部待确认。",
    "",
    f"输出文件：{output.name}"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("===== 唯一事实候选验收 =====")
print("唯一事实:", len(result))
print("来源记录:", sum(r["来源记录数量"] for r in result))
print("重复记录:", duplicates)

print("\n方向统计:")
for key, value in counts.items():
    print(key, value)

print("\n输出:")
print(output)
print(report)

print("\n原始数据未修改")
print("Schema未修改")
print("训练数据未修改")
print("验收: 通过")
