from pathlib import Path
import csv
from collections import Counter

base = Path("experiments/data_audit")

source = base / "v12_warfare_LOC_manual_adjudication.csv"
output = base / "v12_warfare_relation_expansion_assessment.csv"
report = base / "v12_warfare_relation_expansion_assessment.md"

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if len(rows) != 9:
    raise ValueError(f"预期9条记录，实际{len(rows)}条")

rules = {
    "CA001": (
        "包含",
        "现有关系候选复用",
        "冀州→包含→中山",
        "定义域和值域可能兼容，但必须核实历史行政层级"
    ),
    "CA003": (
        "迁徙至",
        "新增关系必要性评估",
        "尚→逃往→中山",
        "逃亡与一般迁徙存在语义区别"
    ),
    "CA004": (
        "包含",
        "现有关系候选复用",
        "中山→包含→无极",
        "需要核实中山与无极的历史行政区划关系"
    ),
    "CA014": (
        "包含",
        "暂缓映射",
        "待实体消歧",
        "赵可能指政治实体或历史地域，现有包含关系定义域不明确支持PoliticalEntity"
    ),
    "CA032": (
        "迁徙至、分布于",
        "新增关系必要性评估",
        "造父→居住于→赵",
        "需要核实别居的具体语义，不能直接等同迁徙或民族分布"
    ),
    "CA047": (
        "发生于",
        "新增关系必要性评估",
        "潘六奚→死亡于→魏",
        "发生于的主体是历史事件，不能直接用于人物死亡地点"
    ),
    "CA051": (
        "位于",
        "现有关系定义域扩展评估",
        "庄宗→位于→魏",
        "现有位于关系定义域未明确包含人物"
    )
}

result = []

for row in rows:
    cid = row["语境审核编号"]

    if cid not in rules:
        raise ValueError(f"缺少审核规则：{cid}")

    existing, category, direction, reason = rules[cid]

    item = dict(row)
    item["相关现有关系"] = existing
    item["扩展必要性分类"] = category
    item["候选语义表达"] = direction
    item["重叠与冲突分析"] = reason
    item["是否存在直接兼容关系"] = "待审核"
    item["是否建议新增关系"] = "待审核"
    item["是否批准修改Schema"] = "否"
    item["最终结论"] = "待确认"

    result.append(item)

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f, fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

counts = Counter(
    r["扩展必要性分类"] for r in result
)

lines = [
    "# V1.2战争关系扩展必要性审查",
    "",
    f"- 审核记录：{len(result)}条",
    "- 对照基础：V1.1关系类型22种",
    "",
    "## 一、逐条审查",
    ""
]

for r in result:
    lines += [
        f'### {r["语境审核编号"]}',
        f'- 原始关系：{r["主体"]}—{r["原始关系"]}—{r["客体"]}',
        f'- 相关现有关系：{r["相关现有关系"]}',
        f'- 审查类别：{r["扩展必要性分类"]}',
        f'- 候选表达：{r["候选语义表达"]}',
        f'- 分析：{r["重叠与冲突分析"]}',
        '- 最终结论：待确认',
        ""
    ]

lines += [
    "## 二、重点Schema兼容性问题",
    "",
    "1. 包含：定义域为地名/行政区/组织，值域为地名/组织/遗址。",
    "   PoliticalEntity尚未被明确纳入定义域。",
    "2. 迁徙至：不能自动替代逃亡行为。",
    "3. 分布于：定义域为民族，不能直接用于人物居住关系。",
    "4. 发生于：定义域为历史事件，不能直接用于人物死亡地点。",
    "5. 位于：现有定义域为组织/遗址/建筑，需要评估人物扩展。",
    "",
    "## 三、扩展必要性统计",
    ""
]

for name, count in counts.items():
    lines.append(f"- {name}：{count}条")

lines += [
    "",
    "## 四、数据保护",
    "",
    "- 不修改V1.1。",
    "- 不修改原始JSON。",
    "- 不修改正式知识图谱。",
    "- 不修改BAC-GNN-GRF训练数据。",
    "- 不自动批准任何新增关系。",
    "- 所有结论等待人工审核。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 65)
print("V1.2关系扩展必要性审查")
print("=" * 65)
print("审核记录:", len(result))

for r in result:
    print(
        r["语境审核编号"],
        "|",
        r["扩展必要性分类"],
        "|",
        r["候选语义表达"]
    )

print("\n分类统计:")
for name, count in counts.items():
    print(name, count)

print("\n输出文件:")
print(output)
print(report)

print("\nV1.1未修改")
print("正式知识图谱未修改")
print("训练数据未修改")
print("所有结论待确认")
