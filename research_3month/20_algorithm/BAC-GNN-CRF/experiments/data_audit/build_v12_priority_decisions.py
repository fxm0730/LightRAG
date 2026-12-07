from pathlib import Path
import csv

base = Path("experiments/data_audit")

decisions = {
    "参与": {
        "Person": (
            "建议通过",
            "人物直接参与历史事件，须有证据"
        ),
        "PoliticalEntity": (
            "建议通过",
            "政权作为政治行动主体参与，须有直接依据"
        ),
        "Organization": (
            "建议通过",
            "组织以组织身份参与，不得由成员行为推断"
        ),
        "EthnicGroup": (
            "条件通过",
            "仅限明确记载民族群体整体参与的情况"
        )
    },
    "记载于": {
        "Document": (
            "条件通过",
            "须区分文献被其他文献记载与文献引用"
        ),
        "DocumentEdition": (
            "条件通过",
            "须区分版本著录与版本内容记载"
        )
    }
}

files = [
    ("v12_participated_in_review.csv", "参与"),
    ("v12_recorded_in_review.csv", "记载于")
]

for filename, relation in files:
    source = base / filename
    output = base / filename.replace(
        "_review.csv", "_decision_proposal.csv"
    )

    with source.open(
        encoding="utf-8-sig", newline=""
    ) as f:
        rows = list(csv.DictReader(f))

    for row in rows:
        entity_type = row["候选主体类型"]

        if entity_type in decisions[relation]:
            judgment, reason = decisions[relation][entity_type]
        elif relation == "参与":
            judgment = "待进一步核验"
            reason = "需要核实具体参与行为及证据"
        else:
            judgment = "建议通过"
            reason = "符合知识实体被文献记载的基本语义，须有来源定位"

        row["第一轮研究建议"] = judgment
        row["建议理由"] = reason
        row["人工最终结论"] = "待确认"
        row["最终纳入V1.2"] = "待定"

    fields = list(rows[0].keys())

    with output.open(
        "w", encoding="utf-8-sig", newline=""
    ) as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    print(output)
    print("记录数:", len(rows))

print("\n第一轮决策建议生成完成")
print("原始审查表未修改")
print("V1.1未修改")
print("知识图谱未修改")
print("训练数据未修改")
print("最终结论仍待人工确认")
