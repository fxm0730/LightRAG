from pathlib import Path
from collections import Counter, defaultdict
import csv

base = Path("experiments/data_audit")

source = base / "warfare_relation_review_18.csv"
output = base / "warfare_relation_preliminary_review_18.csv"
report = base / "warfare_relation_preliminary_report.md"

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if len(rows) != 18:
    raise ValueError(f"预期18条，实际{len(rows)}条")

# 按原文方向提出初步审查意见
result = []

for row in rows:
    subject = row["原始主体"]
    obj = row["原始客体"]

    if subject == "秦" and obj != "秦":
        conclusion = "疑似方向错误"
        reason = "原文记载六个国家共同攻秦，秦应为被攻击方。"
        suggestion = f"建议核验反向关系：（{obj}，作战，秦）"
        category = "待核验的反向关系"

    elif subject != "秦" and obj == "秦":
        conclusion = "方向与原文一致"
        reason = "原文将该国家列为攻秦主体，秦为被攻击方。"
        suggestion = f"建议保留方向：（{subject}，作战，秦）"
        category = "方向一致"

    else:
        conclusion = "无法依据该句直接确认"
        reason = "主体和客体不符合本句所描述的攻秦方向。"
        suggestion = "回查原始抽取上下文。"
        category = "其他情况"

    item = dict(row)
    item["方向审查分类"] = category
    item["初步审查意见"] = conclusion
    item["原文核验依据"] = reason
    item["建议处理"] = suggestion
    item["最终人工核验结论"] = "待人工确认"
    item["是否修改原始数据"] = "否"

    result.append(item)

# 统计相同方向组合
pairs = defaultdict(list)

for index, row in enumerate(result):
    pairs[
        (row["原始主体"], row["原始客体"])
    ].append(index)

duplicate_count = 0

for pair, indices in pairs.items():
    if len(indices) > 1:
        duplicate_count += len(indices) - 1
        for index in indices:
            result[index]["重复情况"] = (
                f"重复组合，共{len(indices)}条来源记录"
            )
    else:
        result[indices[0]]["重复情况"] = "未发现重复"

# 输出逐条审查文件
with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f, fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

direction_counts = Counter(
    r["方向审查分类"] for r in result
)

# 报告
lines = [
    "# 作战关系18条初步审查报告",
    "",
    "## 一、数据规模",
    "",
    "- 原始记录：18条",
    f"- 不同有向关系组合：{len(pairs)}组",
    f"- 重复记录（超出首条）：{duplicate_count}条",
    "",
    "## 二、方向核验",
    ""
]

for category, count in direction_counts.items():
    lines.append(f"- {category}：{count}条")

lines += [
    "",
    "## 三、原文方向判断",
    "",
    "原文列举齐、韩、魏、赵、宋、中山共同攻秦。",
    "",
    "- 进攻方：齐、韩、魏、赵、宋、中山。",
    "- 被攻击方：秦。",
    "- 秦作为主体的作战关系需要重点核验。",
    "- 原文五国与实际列举六国不一致，暂不擅自修改。",
    "",
    "## 四、Schema兼容性",
    "",
    "- 当前Schema V1.1的参与关系定义域为人物。",
    "- 国家参与历史事件的关系不在当前定义域内。",
    "- 需要进一步审查国家、政权、组织等实体类型。",
    "- 建议评估建立战争事件节点的必要性。",
    "- 不直接把作战关系映射为参与关系。",
    "",
    "## 五、数据处理原则",
    "",
    "- 保留18条来源记录。",
    "- 重复记录单独标记，不自动删除。",
    "- 疑似反向关系不自动修改。",
    "- 所有最终结论待人工确认。",
    "- 不修改原始数据、Schema和训练集。",
    "",
    "## 六、输出文件",
    "",
    f"- {output.name}",
    f"- {report.name}"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("===== 作战关系初步审查验收 =====")
print("原始记录:", len(result))
print("不同有向组合:", len(pairs))
print("重复记录:", duplicate_count)

print("\n方向审查统计:")
for key, value in direction_counts.items():
    print(key, value)

print("\n输出文件:")
print(output)
print(report)

assert len(result) == 18
assert len(pairs) == 12
assert duplicate_count == 6

print("\n原始文件未修改")
print("Schema未修改")
print("训练数据未修改")
print("验收: 通过")
