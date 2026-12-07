from pathlib import Path
import csv
from collections import Counter, defaultdict

base = Path("experiments/data_audit")

source = base / "v12_warfare_raw_source_verification.csv"

output = base / "v12_warfare_semantic_direction_review.csv"
report = base / "v12_warfare_semantic_direction_review.md"

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

# 按原始文件和行号去重
unique = {}

for row in rows:
    key = (
        row["来源文件"],
        row["来源行号"]
    )

    if key not in unique:
        unique[key] = row
    else:
        old = unique[key]

        if (
            old["主体"],
            old["关系"],
            old["客体"]
        ) != (
            row["主体"],
            row["关系"],
            row["客体"]
        ):
            raise ValueError(f"同一来源出现不同三元组: {key}")

participants = {
    "齐", "韩", "魏", "赵", "宋", "中山"
}

result = []

for row in unique.values():

    subject = row["主体"]
    obj = row["客体"]
    text = row["原始文本"]

    if "共攻秦" not in text:
        judgment = "缺少明确方向证据"
        reason = "原文未检测到共攻秦表达"

    elif obj == "秦" and subject in participants:
        judgment = "文本方向候选支持"
        reason = "主体属于共攻秦名单，客体为秦"

    elif subject == "秦" and obj in participants:
        judgment = "疑似方向冲突"
        reason = "原文表达共攻秦，现有三元组方向相反"

    else:
        judgment = "待人工核验"
        reason = "主体客体与原文参战方需要进一步核对"

    result.append({
        "来源文件": row["来源文件"],
        "来源行号": row["来源行号"],
        "复核编号": row["复核编号"],
        "主体": subject,
        "关系": row["关系"],
        "客体": obj,
        "主体类型": row["主体类型"],
        "客体类型": row["客体类型"],
        "原始文本": text,
        "方向审核建议": judgment,
        "判断依据": reason,
        "人工最终结论": "待确认",
        "是否修改原始数据": "否"
    })

result.sort(
    key=lambda r: (
        r["来源文件"],
        int(r["来源行号"])
    )
)

if len(result) != 12:
    raise ValueError(
        f"预期12个独立来源，实际{len(result)}个"
    )

counts = Counter(
    r["方向审核建议"] for r in result
)

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

lines = [
    "# V1.2战争关系方向语义审查",
    "",
    f"- 独立原始来源：{len(result)}",
    f"- 原始三元组匹配：12条",
    "",
    "## 一、方向审核统计",
    ""
]

for name, count in counts.items():
    lines.append(f"- {name}：{count}条")

lines += ["", "## 二、逐条审核", ""]

for r in result:
    lines += [
        f"### {r['来源文件']}:{r['来源行号']}",
        f"- 三元组：{r['主体']}—{r['关系']}—{r['客体']}",
        f"- 实体类型：{r['主体类型']} → {r['客体类型']}",
        f"- 审核建议：{r['方向审核建议']}",
        f"- 判断依据：{r['判断依据']}",
        f"- 最终结论：待确认",
        ""
    ]

lines += [
    "## 三、原文特殊问题",
    "",
    "原文列举齐、韩、魏、赵、宋、中山六个名称，",
    "但使用五国共攻秦的表述。",
    "",
    "必须核验原始文献，不能自动确定六个实体均为参战方。",
    "",
    "## 四、审核原则",
    "",
    "1. 方向建议不能代替人工审批。",
    "2. 不自动删除反向关系。",
    "3. 不自动认定六个实体均为参战方。",
    "4. 不将共同事件拆分成未经证实的独立战争。",
    "5. 不修改原始JSON。",
    "6. 不修改V1.1。",
    "7. 不修改知识图谱和训练数据。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 65)
print("战争关系方向语义审查")
print("=" * 65)
print("独立来源:", len(result))

for name, count in counts.items():
    print(name, count)

print("\n逐条结果:")

for r in result:
    print(
        r["来源行号"],
        "|",
        r["主体"],
        "→",
        r["客体"],
        "|",
        r["方向审核建议"]
    )

print("\n输出:")
print(output)
print(report)

print("\n最终人工结论全部保留待确认")
print("原始数据未修改")
print("V1.1未修改")
