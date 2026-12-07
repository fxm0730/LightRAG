from pathlib import Path
import csv

base = Path("experiments/data_audit")

source = base / "warfare_duplicate_source_trace.csv"
output = base / "warfare_final_manual_review_18.csv"
report = base / "warfare_final_manual_review_report.md"

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if len(rows) != 18:
    raise ValueError(f"预期18条，实际{len(rows)}条")

attackers = {"齐", "韩", "魏", "赵", "宋", "中山"}

# 每条唯一事实的规范方向候选
result = []

for row in rows:
    subject = row["主体"]
    obj = row["客体"]

    if subject in attackers and obj == "秦":
        direction = "符合原文方向"
        candidate = f"（{subject}，作战，秦）"
        correction = "建议保留，等待人工确认"

    elif subject == "秦" and obj in attackers:
        direction = "疑似方向错误"
        candidate = f"（{obj}，作战，秦）"
        correction = "建议核验反向修正"

    else:
        direction = "无法判断"
        candidate = ""
        correction = "回查原文"

    item = dict(row)

    item["方向核验结果"] = direction
    item["候选规范三元组"] = candidate
    item["修正建议"] = correction

    if row["重复类型"] == "同集合重复":
        item["重复审查结论"] = "同一原文跨编号重复抽取"
    else:
        item["重复审查结论"] = "未发现重复"

    item["人工最终结论"] = "待人工确认"
    item["是否允许修改原始数据"] = "否"

    result.append(item)

# 数量检查
direction_counts = {}
for row in result:
    key = row["方向核验结果"]
    direction_counts[key] = direction_counts.get(key, 0) + 1

unique_triples = {
    (r["主体"], r["关系"], r["客体"])
    for r in result
}

duplicate_excess = len(result) - len(unique_triples)

assert len(result) == 18
assert len(unique_triples) == 12
assert duplicate_excess == 6
assert direction_counts.get("符合原文方向") == 8
assert direction_counts.get("疑似方向错误") == 10

# 输出完整核验表
with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

lines = [
    "# 作战关系18条最终人工核验清单",
    "",
    "## 一、审计规模",
    "",
    "- 原始记录：18条",
    "- 唯一三元组：12条",
    "- 重复记录：6条",
    "",
    "## 二、方向核验统计",
    ""
]

for key, value in direction_counts.items():
    lines.append(f"- {key}：{value}条")

lines += [
    "",
    "## 三、原文数量矛盾",
    "",
    "原文称五国共攻秦，但实际列举齐、韩、魏、赵、宋、中山六个名称。",
    "必须保留原文，不擅自修改国家数量。",
    "",
    "## 四、数据处理原则",
    "",
    "- 重复关系保留原始来源记录。",
    "- 规范事实可以考虑去重，但必须保留来源追踪。",
    "- 疑似方向错误只形成修正建议。",
    "- 所有最终结论等待人工确认。",
    "- 不自动修改原始三元组。",
    "- 不修改Schema和训练数据。",
    "",
    "## 五、验收",
    "",
    "- 18条来源记录完整。",
    "- 12条唯一三元组。",
    "- 6条重复记录。",
    "- 人工确认状态全部待确认。",
    "",
    f"输出文件：{output.name}"
]

report.write_text("\n".join(lines) + "\n", encoding="utf-8")

print("===== 作战关系最终核验清单 =====")
print("来源记录:", len(result))
print("唯一三元组:", len(unique_triples))
print("重复记录:", duplicate_excess)

print("\n方向统计:")
for k, v in direction_counts.items():
    print(k, v)

print("\n输出文件:")
print(output)
print(report)

print("\n原始数据未修改")
print("Schema未修改")
print("训练数据未修改")
print("验收: 通过")
