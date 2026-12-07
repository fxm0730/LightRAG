from pathlib import Path
import csv
from collections import defaultdict

base = Path("experiments/data_audit")

source = base / "v12_warfare_event_evidence_matrix.csv"
output = base / "v12_warfare_direction_proposals.csv"
report = base / "v12_warfare_direction_proposals.md"

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if len(rows) != 12:
    raise ValueError(f"预期12条候选关系，实际{len(rows)}条")

pairs = defaultdict(list)

for row in rows:
    a = row["主体"].strip()
    b = row["客体"].strip()

    pairs[tuple(sorted([a, b]))].append(row)

result = []

for index, (pair, items) in enumerate(sorted(pairs.items()), 1):
    if len(pair) != 2:
        continue

    a, b = pair
    texts = {r["原文"] for r in items}

    if len(texts) != 1:
        raise ValueError(f"{pair}存在不同原文，需分别审查")

    text = next(iter(texts))

    if "共攻秦" in text and "秦" in pair:
        attacker = next(x for x in pair if x != "秦")
        defender = "秦"
        direction = f"{attacker} → {defender}"
        basis = "原文包含“共攻秦”"
        confidence = "文本方向初步支持，待原文人工确认"
    else:
        attacker = ""
        defender = ""
        direction = "暂不建议修正"
        basis = "未识别到明确的攻击方向表达"
        confidence = "待核验"

    original = [
        f'{r["主体"]}—{r["原始关系"]}—{r["客体"]}'
        for r in items
    ]

    result.append({
        "候选编号": f"WD{index:03d}",
        "原文": text,
        "原始主体双方": f"{a}、{b}",
        "原始方向记录": "；".join(original),
        "重复记录合计": sum(
            int(r["重复记录数"]) for r in items
        ),
        "候选攻击方": attacker,
        "候选被攻击方": defender,
        "建议方向": direction,
        "方向判断依据": basis,
        "方向审核状态": confidence,
        "是否建立历史事件节点": "建议进一步评估",
        "人工最终结论": "待确认",
        "是否修改原始数据": "否"
    })

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f, fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

lines = [
    "# V1.2战争关系方向修正建议",
    "",
    f"- 原始候选关系：{len(rows)}条",
    f"- 主体双方组合：{len(result)}组",
    "",
    "## 一、方向修正建议",
    ""
]

for r in result:
    lines += [
        f'### {r["候选编号"]}',
        f'- 原始双方：{r["原始主体双方"]}',
        f'- 原始关系：{r["原始方向记录"]}',
        f'- 建议方向：{r["建议方向"]}',
        f'- 判断依据：{r["方向判断依据"]}',
        f'- 审核状态：{r["方向审核状态"]}',
        ""
    ]

lines += [
    "## 二、文本异常",
    "",
    "原文“齐、韩、魏、赵、宋、中山五国共攻秦”",
    "列出了六个实体名称，却使用“五国”表述。",
    "该问题必须保留，等待原始文献核验。",
    "",
    "## 三、处理原则",
    "",
    "- 方向建议不是最终修正结果。",
    "- 不自动删除反向关系。",
    "- 不自动合并不同历史事件。",
    "- 不自动确认六个政治实体均为实际参战方。",
    "- 不修改V1.1。",
    "- 不修改正式知识图谱。",
    "- 不修改训练数据。",
    "- 最终结果等待人工审核。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 65)
print("战争关系方向修正建议")
print("=" * 65)
print("原始候选关系:", len(rows))
print("主体双方组合:", len(result))

for r in result:
    print(
        r["候选编号"],
        "|",
        r["原始主体双方"],
        "|",
        r["建议方向"],
        "|",
        r["方向审核状态"]
    )

print("\n输出文件:")
print(output)
print(report)

print("\n原始数据未修改")
print("V1.1未修改")
print("知识图谱未修改")
print("训练数据未修改")
