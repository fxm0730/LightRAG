from pathlib import Path
import csv

base = Path("experiments/data_audit")

source = base / "v12_warfare_LOC_first_review.csv"
output = base / "v12_warfare_LOC_adjudication_proposal.csv"
report = base / "v12_warfare_LOC_adjudication_proposal.md"

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if len(rows) != 7:
    raise ValueError(f"预期7组，实际{len(rows)}组")

proposals = {
    "CA001": (
        "Place",
        "冀州所属的历史行政区域",
        "原文将中山与河东、河内、魏郡等并列为区域"
    ),
    "CA003": (
        "Place",
        "历史地理目的地",
        "尚奔中山，体现移动目的地"
    ),
    "CA004": (
        "Place",
        "历史地域",
        "中山无极人，体现人物籍贯地域"
    ),
    "CA014": (
        "Place",
        "历史行政辖域",
        "襄国、邯郸、易阳被表述为赵所属地域"
    ),
    "CA032": (
        "Place",
        "历史封地或居住地域",
        "赵城封造父、别居赵，具体指称仍需核验"
    ),
    "CA047": (
        "Place（暂定）",
        "历史地域或政权疆域",
        "没於魏表示死亡所在，但魏的具体指称待核验"
    ),
    "CA051": (
        "Place（暂定）",
        "历史地域或政治辖域",
        "庄宗在魏，具体地理范围待核验"
    )
}

result = []

for row in rows:
    cid = row["语境审核编号"]

    if cid not in proposals:
        raise ValueError(f"缺少审核建议：{cid}")

    schema_type, meaning, reason = proposals[cid]

    item = dict(row)

    item["初步实际指称"] = meaning
    item["候选Schema类型"] = schema_type
    item["初步判断依据"] = reason
    item["是否需要实体消歧"] = "是"
    item["是否修改原始关系"] = "否"
    item["人工最终结论"] = "待确认"
    item["审核人员意见"] = ""

    result.append(item)

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

lines = [
    "# V1.2战争候选实体LOC第一轮人工审核建议",
    "",
    "- 审核单元：7组",
    "- 审核性质：初步语义判断，不是最终审批",
    "",
    "## 一、审核建议",
    ""
]

for row in result:
    lines += [
        f'### {row["语境审核编号"]}：{row["实体名称"]}',
        f'- 原始三元组：{row["原始三元组"]}',
        f'- 初步实际指称：{row["初步实际指称"]}',
        f'- 候选Schema类型：{row["候选Schema类型"]}',
        f'- 判断依据：{row["初步判断依据"]}',
        f'- 人工最终结论：待确认',
        ""
    ]

lines += [
    "## 二、特殊问题",
    "",
    "CA032：需要区分赵城与赵的指称。",
    "CA047：原文没於魏，原始关系葬于存在语义偏差风险。",
    "CA051：需要核实魏的具体地域范围。",
    "",
    "## 三、审核边界",
    "",
    "- 不自动批准候选类型。",
    "- 不自动合并同名实体。",
    "- 不自动修正关系。",
    "- 不修改V1.1 Schema。",
    "- 不修改原始JSON。",
    "- 不修改正式知识图谱。",
    "- 不修改训练数据。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 65)
print("LOC第一轮人工审核建议表")
print("=" * 65)

for row in result:
    print(
        row["语境审核编号"],
        row["实体名称"],
        "|",
        row["候选Schema类型"],
        "|",
        row["初步实际指称"]
    )

print("\n输出文件：")
print(output)
print(report)

print("\n最终结论全部保留待确认")
print("原始数据未修改")
print("V1.1未修改")
