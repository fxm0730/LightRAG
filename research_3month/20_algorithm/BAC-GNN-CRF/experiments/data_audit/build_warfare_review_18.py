from pathlib import Path
from collections import Counter, defaultdict
import csv
import ast
import re

base = Path("experiments/data_audit")

source = base / "manual_review_highrisk_assistant_review.csv"
output = base / "warfare_relation_review_18.csv"
report = base / "warfare_relation_review_18_report.md"

if not source.exists():
    raise FileNotFoundError(source)

with source.open(encoding="utf-8-sig", newline="") as f:
    groups = list(csv.DictReader(f))

target = [
    r for r in groups
    if r["审查组编号"] == "G021"
]

if len(target) != 1:
    raise ValueError(f"G021记录异常：{len(target)}")

group = target[0]
pattern = re.compile(
    r'(?P<rid>R\d{3}):\s*'
    r'(?P<triples>\[[\s\S]*?\])(?=\s*\|\||$)'
)

result = []

for side in ["A集合三元组", "B集合三元组"]:
    for match in pattern.finditer(group[side] or ""):
        rid = match.group("rid")
        triples = ast.literal_eval(match.group("triples"))

        for triple in triples:
            if triple[1] != "作战":
                continue

            if not isinstance(triple, tuple) or len(triple) != 3:
                raise ValueError(f"三元组格式错误：{triple}")

            subject, predicate, obj = triple

            result.append({
                "复核编号": rid,
                "审查组": "G021",
                "数据集合": side,
                "原文": group["原文"],
                "原始主体": subject,
                "原始关系": predicate,
                "原始客体": obj,
                "方向核验": "待人工确认",
                "重复情况": "待检查",
                "主体类型": "待核验",
                "客体类型": "待核验",
                "事件节点需求": "待核验",
                "初步审查意见": "待人工确认",
                "审查依据": "",
                "建议修正三元组": "",
                "最终人工核验结论": "待人工确认",
                "是否修改原始数据": "否"
            })

if len(result) != 18:
    raise ValueError(
        f"预期18条作战关系，实际{len(result)}条"
    )

# 检查相同方向的重复记录
pair_groups = defaultdict(list)

for i, row in enumerate(result):
    pair = (row["原始主体"], row["原始客体"])
    pair_groups[pair].append(i)

for pair, indices in pair_groups.items():
    if len(indices) > 1:
        for i in indices:
            result[i]["重复情况"] = (
                f"同方向重复，共{len(indices)}条"
            )
    else:
        result[indices[0]]["重复情况"] = "未发现同方向重复"

# 检查反向关系
for row in result:
    reverse = (
        row["原始客体"],
        row["原始主体"]
    )

    if reverse in pair_groups:
        row["方向核验"] = "存在反向关系，需重点核验"
    else:
        row["方向核验"] = "未发现反向记录，仍需核验原文"

# 统计
pair_counts = Counter(
    (r["原始主体"], r["原始客体"])
    for r in result
)

duplicate_count = sum(
    count - 1
    for count in pair_counts.values()
    if count > 1
)

unique_pairs = len(pair_counts)

fields = list(result[0].keys())

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(result)

# 生成报告
lines = [
    "# 作战关系18条专项审查报告",
    "",
    "## 一、审查范围",
    "",
    f"- 原始作战关系：{len(result)}条",
    f"- 不同有向主体客体组合：{unique_pairs}组",
    f"- 重复记录数量（超出首条）：{duplicate_count}条",
    "- 来源：G021高风险审查组",
    "",
    "## 二、原文",
    "",
    group["原文"],
    "",
    "## 三、主体与客体组合统计",
    ""
]

for (subject, obj), count in pair_counts.most_common():
    lines.append(
        f"- {subject} → {obj}：{count}条"
    )

lines += [
    "",
    "## 四、专项核验问题",
    "",
    "1. 原文列举的齐、韩、魏、赵、宋、中山是否均为进攻方？",
    "2. 秦是否为被攻击方？",
    "3. A、B集合是否存在相同三元组重复抽取？",
    "4. 秦→韩、秦→齐等反向关系是否存在原文依据？",
    "5. 国家实体是否被错误识别为人物？",
    "6. 是否需要建立战争或军事行动事件节点？",
    "7. Schema V1.1的参与关系是否支持国家参与历史事件？",
    "",
    "## 五、审查原则",
    "",
    "- 保留全部18条原始记录。",
    "- 不因重复而自动删除记录。",
    "- 不自动反转作战方向。",
    "- 不把国家直接改为人物。",
    "- 不自动将作战映射为参与。",
    "- 所有修正必须有原文依据和人工确认。",
    "",
    "## 六、输出文件",
    "",
    f"- {output.name}",
    f"- {report.name}",
    "",
    "原始数据、Schema及训练数据均未修改。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("===== 作战关系18条审查清单 =====")
print("原始关系数量:", len(result))
print("不同有向组合:", unique_pairs)
print("重复记录数量:", duplicate_count)

print("\n主体客体组合：")
for pair, count in pair_counts.most_common():
    print(pair, count)

print("\n输出文件：")
print(output)
print(report)

print("\n原始文件未修改")
print("Schema未修改")
print("训练数据未修改")
print("验收：通过")
