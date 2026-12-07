from pathlib import Path
import csv
from collections import Counter

base = Path("experiments/data_audit")

warfare_file = base / "warfare_relation_review_18.csv"
compliance_file = base / "schema_v11_relation_compliance.csv"

with warfare_file.open(encoding="utf-8-sig", newline="") as f:
    warfare = list(csv.DictReader(f))

with compliance_file.open(encoding="utf-8-sig", newline="") as f:
    compliance = list(csv.DictReader(f))

if len(warfare) != 18:
    raise ValueError(f"战争审查记录数量异常：{len(warfare)}")

# 统计已有战争关系
relation_counts = Counter(
    r["原始关系"] for r in warfare
)

decision_counts = Counter(
    r["初步审查意见"] for r in warfare
)

event_counts = Counter(
    r["事件节点需求"] for r in warfare
)

# 筛选与事件参与相关的合规记录
keywords = [
    "参与", "作战", "攻", "讨伐",
    "战争", "征讨", "攻打", "交战"
]

related = [
    r for r in compliance
    if any(k in str(r["关系"]) for k in keywords)
]

print("=" * 70)
print("战争关系真实数据专项分析")
print("=" * 70)

print("\n一、战争关系数量")
for name, count in relation_counts.items():
    print(name, count)

print("\n二、初步审查意见")
for name, count in decision_counts.items():
    print(name, count)

print("\n三、事件节点需求")
for name, count in event_counts.items():
    print(name, count)

print("\n四、18条战争关系逐条检查")

for i, row in enumerate(warfare, 1):
    print(f"\n记录 {i}")
    for field in [
        "复核编号",
        "原始主体",
        "原始关系",
        "原始客体",
        "方向核验",
        "重复情况",
        "主体类型",
        "客体类型",
        "事件节点需求",
        "初步审查意见",
        "审查依据",
        "建议修正三元组"
    ]:
        print(f"{field}: {row.get(field, '')}")

print("\n五、94条合规记录中的相关关系")

print("相关记录数:", len(related))

for row in related:
    print(
        row["复核编号组"],
        "|",
        row["主体"],
        "|",
        row["关系"],
        "|",
        row["客体"],
        "|",
        row["Schema谓词状态"]
    )

# 保存分析摘要
report = base / "v12_warfare_evidence_analysis.md"

lines = [
    "# V1.2战争关系真实数据分析",
    "",
    f"- 战争审查记录：{len(warfare)}条",
    f"- V1.1相关合规记录：{len(related)}条",
    "",
    "## 一、原始战争关系统计",
    ""
]

for name, count in relation_counts.items():
    lines.append(f"- {name}：{count}条")

lines += [
    "",
    "## 二、事件节点需求统计",
    ""
]

for name, count in event_counts.items():
    lines.append(f"- {name}：{count}条")

lines += [
    "",
    "## 三、审计结论边界",
    "",
    "- 不将作战关系自动等同于参与关系。",
    "- 不将战争双方自动合并为一个参与主体。",
    "- 不将同一事件中的所有实体自动认定为参战方。",
    "- 需要根据原文判断主体、客体和事件节点。",
    "- 所有人工核验结论仍需保留。",
    "- 不修改V1.1。",
    "- 不修改正式知识图谱。",
    "- 不修改训练数据。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("\n分析报告:", report)
print("\n原始文件未修改")
print("分析完成")
