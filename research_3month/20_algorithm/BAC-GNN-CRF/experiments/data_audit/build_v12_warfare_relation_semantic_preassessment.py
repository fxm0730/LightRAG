from pathlib import Path
import csv
from collections import Counter

base = Path("experiments/data_audit")

source = base / "v12_warfare_relation_priority_review.csv"

output = base / "v12_warfare_relation_semantic_preassessment.csv"
report = base / "v12_warfare_relation_semantic_preassessment.md"

assessments = {
    ("包含", "包含"): (
        "高度一致",
        "定义域和值域基本兼容，语义均为组成关系",
        "复用V1.1包含关系",
        "现有定义已经能够表达地理或组织组成关系"
    ),
    ("包含", "管辖"): (
        "低重叠",
        "管辖强调管理权，包含强调组成关系",
        "不替代",
        "不得把行政管辖自动解释为空间包含"
    ),
    ("包含", "位于"): (
        "低至部分重叠",
        "包含表示组成关系，位于表示空间位置",
        "不替代",
        "二者语义方向和关系性质不同"
    ),
    ("包含", "沿革为"): (
        "无实质重叠",
        "沿革为表示历史演变",
        "不替代",
        "历史演变不等于空间组成"
    ),

    ("逃往", "迁徙至"): (
        "部分重叠",
        "均可能包含人物移动及目的地，但逃往具有逃亡行为特征",
        "暂不直接映射，评估是否扩展迁徙至",
        "核实迁徙至是否允许表达被迫迁移和逃亡"
    ),
    ("逃往", "迁出自"): (
        "低重叠",
        "迁出自表示来源地，逃往突出目的地",
        "不替代",
        "关系方向及语义重点不同"
    ),
    ("逃往", "位于"): (
        "低重叠",
        "逃往表示动态行为，位于表示空间状态",
        "不替代",
        "不能将移动行为转换成静态位置"
    ),
    ("逃往", "参与"): (
        "低重叠",
        "参与表示人物与历史事件之间的参与关系",
        "不替代",
        "如需建模逃亡事件，可考虑独立事件节点"
    ),
    ("逃往", "分布于"): (
        "无实质重叠",
        "分布于描述群体的地域分布",
        "不替代",
        "群体分布不等于个人逃亡"
    ),

    ("居住于", "分布于"): (
        "部分重叠",
        "均涉及空间，但分布于描述民族群体分布",
        "不直接映射",
        "人物居住与民族地域分布不是同一语义"
    ),
    ("居住于", "位于"): (
        "部分重叠",
        "均表达空间联系，但居住具有持续生活语义",
        "评估位于定义域扩展或新增居住于",
        "需要区分临时所在和持续居住"
    ),
    ("居住于", "迁徙至"): (
        "低重叠",
        "迁徙至描述移动目的地，居住于描述居住状态",
        "不替代",
        "迁入某地不代表在该地长期居住"
    ),
    ("居住于", "迁出自"): (
        "低重叠",
        "迁出自表示迁出地点",
        "不替代",
        "居住状态与迁出行为不同"
    ),

    ("死亡于", "发生于"): (
        "部分重叠",
        "均可能涉及地点，但发生于的主体是历史事件",
        "优先评估死亡事件建模",
        "可研究人物死亡事件与发生于关系的组合表达"
    ),
    ("死亡于", "参与"): (
        "低重叠",
        "参与表示人物参与历史事件",
        "不直接替代",
        "死亡地点不是人物参与关系"
    ),
    ("死亡于", "记载于"): (
        "无实质重叠",
        "记载于表示文献来源",
        "不替代",
        "地点事实与文献证据应分别建模"
    ),
    ("死亡于", "位于"): (
        "低重叠",
        "死亡事件与人物空间位置状态不同",
        "不替代",
        "不能把死亡地点解释为一般位置"
    ),

    ("位于（人物主体扩展）", "位于"): (
        "高度一致",
        "关系语义相同，主要差异在主体类型",
        "评估扩展定义域",
        "需要验证人物位置关系是否符合原有使用边界"
    ),
    ("位于（人物主体扩展）", "发生于"): (
        "低重叠",
        "位于描述实体位置，发生于描述事件地点",
        "不替代",
        "人物与事件不能混为同类主体"
    ),
    ("位于（人物主体扩展）", "参与"): (
        "无实质重叠",
        "位置与事件参与是不同关系",
        "不替代",
        "不能用事件参与表达人物所在地"
    ),
    ("位于（人物主体扩展）", "分布于"): (
        "低重叠",
        "分布于针对民族群体地域分布",
        "不替代",
        "个人位置不等于群体分布"
    )
}

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if len(rows) != 21:
    raise ValueError(f"预期21条，实际{len(rows)}条")

result = []

for row in rows:
    key = (
        row["候选关系"],
        row["V1.1关系名称"]
    )

    if key not in assessments:
        raise ValueError(f"缺少预分析规则：{key}")

    overlap, compatibility, proposal, reason = assessments[key]

    item = dict(row)
    item["初步语义重叠判断"] = overlap
    item["初步兼容性分析"] = compatibility
    item["初步处理建议"] = proposal
    item["判断依据"] = reason

    item["最终是否复用"] = "待人工确认"
    item["最终是否扩展"] = "待人工确认"
    item["最终是否新增"] = "待人工确认"
    item["人工最终结论"] = "待审核"

    result.append(item)

if len(result) != len(assessments):
    raise ValueError("预分析规则与实际记录数量不一致")

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

counts = Counter(
    r["初步语义重叠判断"] for r in result
)

proposal_counts = Counter(
    r["初步处理建议"] for r in result
)

lines = [
    "# V1.2战争候选关系语义预分析报告",
    "",
    f"- 重点对照记录：{len(result)}条",
    "- 审核性质：初步语义分析",
    "- 最终审批：尚未进行",
    "",
    "## 一、语义重叠分布",
    ""
]

for name, count in counts.items():
    lines.append(f"- {name}：{count}条")

lines += [
    "",
    "## 二、处理建议分布",
    ""
]

for name, count in proposal_counts.items():
    lines.append(f"- {name}：{count}条")

lines += [
    "",
    "## 三、逐条预分析",
    ""
]

for row in result:
    lines += [
        f'### {row["重点审核序号"]}. '
        f'{row["候选关系"]} × {row["V1.1关系名称"]}',
        f'- 重叠程度：{row["初步语义重叠判断"]}',
        f'- 兼容性：{row["初步兼容性分析"]}',
        f'- 建议：{row["初步处理建议"]}',
        f'- 依据：{row["判断依据"]}',
        '- 人工结论：待审核',
        ""
    ]

lines += [
    "## 四、重点研究问题",
    "",
    "1. 逃往与迁徙至的语义边界。",
    "2. 居住于与位于的语义边界。",
    "3. 死亡于与发生于的事件建模关系。",
    "4. 位于关系是否需要扩展人物定义域。",
    "5. 包含关系能否直接复用。",
    "",
    "## 五、数据保护",
    "",
    "- 原始110条矩阵不修改。",
    "- 原始21条重点审核表不修改。",
    "- V1.1不修改。",
    "- 正式知识图谱不修改。",
    "- BAC-GNN-GRF训练数据不修改。",
    "- 不自动批准任何关系。",
    "",
    "所有结论仍需人工审核。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 70)
print("关系语义预分析完成")
print("=" * 70)
print("预分析记录:", len(result))

print("\n语义重叠分布:")
for name, count in counts.items():
    print(name, count)

print("\n处理建议:")
for name, count in proposal_counts.items():
    print(name, count)

print("\n输出文件:")
print(output)
print(report)

print("\n自动批准: 0")
print("V1.1修改: 否")
print("正式知识图谱修改: 否")
print("训练数据修改: 否")
