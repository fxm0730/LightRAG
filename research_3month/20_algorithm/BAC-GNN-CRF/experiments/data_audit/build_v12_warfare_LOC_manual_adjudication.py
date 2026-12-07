from pathlib import Path
import csv

base = Path("experiments/data_audit")

source = base / "v12_warfare_LOC_mapping_compatibility.csv"

output = base / "v12_warfare_LOC_manual_adjudication.csv"
report = base / "v12_warfare_LOC_manual_adjudication.md"

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if len(rows) != 9:
    raise ValueError(f"预期9条，实际{len(rows)}条")

rules = {
    "CA001": (
        "历史行政区域层级",
        "冀州与中山是否为行政区域包含关系",
        "候选：冀州→包含→中山",
        "核实历史时期及双方实际行政层级"
    ),
    "CA003": (
        "人物逃亡目的地",
        "奔中山是否表达明确逃亡行为",
        "暂不映射",
        "不能将逃亡直接等同一般迁徙"
    ),
    "CA004": (
        "历史地理隶属",
        "无极与中山是否构成行政区域层级",
        "候选：中山→包含→无极",
        "核实中山和无极的历史行政区划"
    ),
    "CA014": (
        "历史地域与政治实体指称",
        "赵是否指政权、历史地域或行政区域",
        "暂不映射",
        "先完成赵的实体消歧，再确定关系方向"
    ),
    "CA032": (
        "人物居住或活动地点",
        "别居赵是否足以证明居住关系",
        "暂不映射",
        "核实赵的具体地理指称及别居语义"
    ),
    "CA047": (
        "人物死亡地点",
        "没於魏是否表达死亡所在",
        "候选：死亡于",
        "不能认定为安葬地点"
    ),
    "CA051": (
        "人物历史活动地点",
        "庄宗在魏是否表达人物所在地点",
        "候选：扩展位于",
        "核实魏的具体地域及位于关系定义域"
    )
}

result = []

for row in rows:
    cid = row["语境审核编号"]

    if cid not in rules:
        raise ValueError(f"缺少规则：{cid}")

    category, question, proposal, evidence = rules[cid]

    item = dict(row)

    item["语义问题类别"] = category
    item["人工审核问题"] = question
    item["候选处理方案"] = proposal
    item["必须核验的证据"] = evidence

    item["实体指称审核"] = "待审核"
    item["定义域审核"] = "待审核"
    item["值域审核"] = "待审核"
    item["关系语义审核"] = "待审核"
    item["是否批准修订"] = "否"
    item["人工最终结论"] = "待确认"
    item["审核备注"] = ""

    result.append(item)

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

lines = [
    "# V1.2战争LOC关系人工裁决表",
    "",
    f"- 审核记录：{len(result)}条",
    "- 当前状态：待人工审核",
    "",
    "## 一、逐条审核",
    ""
]

for row in result:
    lines += [
        f'### {row["语境审核编号"]}',
        f'- 原始关系：{row["主体"]}—{row["原始关系"]}—{row["客体"]}',
        f'- 问题类别：{row["语义问题类别"]}',
        f'- 审核问题：{row["人工审核问题"]}',
        f'- 候选方案：{row["候选处理方案"]}',
        f'- 核验要求：{row["必须核验的证据"]}',
        '- 最终结论：待确认',
        ""
    ]

lines += [
    "## 二、统一审核标准",
    "",
    "1. 实体指称必须先于关系映射确定。",
    "2. 主体类型必须符合Schema定义域。",
    "3. 客体类型必须符合Schema值域。",
    "4. 关系方向必须符合原文语义。",
    "5. 历史时期和行政层级必须有证据。",
    "6. 新增关系必须有独立语义定义和使用限制。",
    "",
    "## 三、数据保护",
    "",
    "- 原始JSON不修改。",
    "- V1.1不修改。",
    "- 正式知识图谱不修改。",
    "- BAC-GNN-GRF训练数据不修改。",
    "- 所有修订仍待人工批准。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 65)
print("V1.2战争LOC关系人工裁决表")
print("=" * 65)
print("审核记录:", len(result))

for row in result:
    print(
        row["语境审核编号"],
        "|",
        row["语义问题类别"],
        "|",
        row["候选处理方案"]
    )

print("\n输出文件:")
print(output)
print(report)

print("\n所有审核状态保留待确认")
print("没有修改V1.1")
print("没有修改知识图谱")
print("没有修改训练数据")
