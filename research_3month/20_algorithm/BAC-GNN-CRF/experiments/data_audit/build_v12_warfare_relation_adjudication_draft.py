from pathlib import Path
import csv

base = Path("experiments/data_audit")

source = base / "v12_warfare_relation_definition_verification.csv"

output = base / "v12_warfare_relation_adjudication_draft.csv"
report = base / "v12_warfare_relation_adjudication_draft.md"

decisions = {
    ("包含", "包含"): (
        "直接复用",
        "定义域、值域和空间组成语义基本兼容",
        "不需要新增关系；核实历史行政层级"
    ),
    ("包含", "管辖"): (
        "不复用",
        "行政管辖权不等于空间组成",
        "保留管辖和包含的语义区别"
    ),
    ("包含", "位于"): (
        "不复用",
        "空间位置不等于组成关系",
        "保留位于关系"
    ),
    ("包含", "沿革为"): (
        "不复用",
        "历史演变不等于空间组成",
        "保留沿革为关系"
    ),
    ("逃往", "迁徙至"): (
        "条件性复用",
        "目的地语义兼容，但逃亡具有行为特征",
        "评估迁徙至的语义边界，必要时考虑新增逃往"
    ),
    ("逃往", "迁出自"): (
        "不复用",
        "迁出自表达来源地而非目的地",
        "不进行方向替换"
    ),
    ("逃往", "位于"): (
        "不复用",
        "动态逃亡行为不等于静态位置",
        "不修改位于语义"
    ),
    ("逃往", "参与"): (
        "不复用",
        "人物参与事件与逃亡目的地不同",
        "必要时通过逃亡事件建模"
    ),
    ("逃往", "分布于"): (
        "不复用",
        "个人逃亡与民族群体分布不同",
        "保留分布于关系"
    ),
    ("居住于", "分布于"): (
        "不复用",
        "个人居住与群体分布不同",
        "不扩展民族分布语义"
    ),
    ("居住于", "位于"): (
        "评估扩展或新增",
        "主体类型不兼容且居住状态比位置更具体",
        "区分临时所在和持续居住"
    ),
    ("居住于", "迁徙至"): (
        "不复用",
        "迁徙目的地不代表持续居住",
        "保留迁徙与居住区别"
    ),
    ("居住于", "迁出自"): (
        "不复用",
        "迁出地点不等于居住状态",
        "保留迁出关系"
    ),
    ("死亡于", "发生于"): (
        "考虑事件建模",
        "发生于的定义域是历史事件，不是人物",
        "评估死亡事件节点及其地点关系"
    ),
    ("死亡于", "参与"): (
        "不直接复用",
        "参与关系不能直接表达死亡地点",
        "可作为死亡事件建模的辅助关系"
    ),
    ("死亡于", "记载于"): (
        "不复用",
        "文献来源关系不等于死亡地点关系",
        "保留记载于关系"
    ),
    ("死亡于", "位于"): (
        "不复用",
        "死亡事实不等于一般空间位置",
        "考虑死亡事件建模"
    ),
    ("位于（人物主体扩展）", "位于"): (
        "优先评估扩展",
        "关系语义基本一致，但当前定义域不包含人物",
        "评估增加人物主体及时间限定"
    ),
    ("位于（人物主体扩展）", "发生于"): (
        "不复用",
        "人物位置和事件发生地点是不同语义",
        "保留发生于关系"
    ),
    ("位于（人物主体扩展）", "参与"): (
        "不复用",
        "人物所在地点和事件参与关系不同",
        "保留参与关系"
    ),
    ("位于（人物主体扩展）", "分布于"): (
        "不复用",
        "个人位置和民族群体分布不同",
        "保留分布于关系"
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

    if key not in decisions:
        raise ValueError(f"缺少裁决规则：{key}")

    decision, reason, proposal = decisions[key]

    item = dict(row)
    item["初步裁决"] = decision
    item["裁决依据"] = reason
    item["后续处理建议"] = proposal
    item["人工复核状态"] = "待确认"
    item["是否批准修改Schema"] = "否"
    item["最终结论"] = "待确认"

    result.append(item)

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

from collections import Counter

counts = Counter(r["初步裁决"] for r in result)

lines = [
    "# V1.2战争候选关系初步裁决报告",
    "",
    f"- 总审核记录：{len(result)}条",
    "- 审核依据：V1.1原始Schema定义",
    "- 审核性质：研究性初步裁决",
    "",
    "## 一、裁决统计",
    ""
]

for name, count in counts.items():
    lines.append(f"- {name}：{count}条")

lines += [
    "",
    "## 二、逐项裁决",
    ""
]

for row in result:
    lines += [
        f'### {row["审核编号"]}：'
        f'{row["候选关系"]} × {row["V1.1关系名称"]}',
        f'- 初步裁决：{row["初步裁决"]}',
        f'- 裁决依据：{row["裁决依据"]}',
        f'- 后续建议：{row["后续处理建议"]}',
        '- 人工最终结论：待确认',
        ""
    ]

lines += [
    "## 三、重点待研究事项",
    "",
    "1. 包含关系在历史行政区划中的复用。",
    "2. 逃往与迁徙至的语义边界。",
    "3. 居住于与位于的区别。",
    "4. 死亡事件的节点化建模。",
    "5. 位于关系增加人物主体的必要性。",
    "",
    "## 四、数据保护",
    "",
    "- V1.1未修改。",
    "- 原始JSON未修改。",
    "- 正式知识图谱未修改。",
    "- BAC-GNN-GRF训练数据未修改。",
    "- 没有批准任何Schema变更。",
    "- 所有最终结论等待人工审核。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 65)
print("V1.2关系初步裁决完成")
print("=" * 65)
print("审核记录:", len(result))

for name, count in counts.items():
    print(name, count)

print("\n输出文件:")
print(output)
print(report)

print("\n正式Schema修改批准: 0")
print("人工最终裁决: 待确认")
