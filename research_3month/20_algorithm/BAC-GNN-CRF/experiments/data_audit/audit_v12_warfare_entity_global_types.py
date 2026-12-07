from pathlib import Path
import json
import csv
from collections import defaultdict, Counter

root = Path("datasets/C-CLUE-main/raw_data_guwen")
base = Path("experiments/data_audit")

targets = {
    "秦", "齐", "韩", "魏", "赵", "宋", "中山"
}

files = [
    root / "train_data.json",
    root / "dev_data.json"
]

output = base / "v12_warfare_entity_global_type_evidence.csv"
report = base / "v12_warfare_entity_global_type_evidence.md"

details = []
type_counts = defaultdict(Counter)
relation_counts = defaultdict(Counter)
dataset_counts = defaultdict(Counter)

for path in files:
    if not path.exists():
        raise FileNotFoundError(path)

    dataset = path.stem

    with path.open(encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            data = json.loads(line)
            text = data.get("text", "")
            spo = data.get("spo_list", [])

            if isinstance(spo, dict):
                spo = [spo]

            if not isinstance(spo, list):
                continue

            for item in spo:
                if not isinstance(item, dict):
                    continue

                subject = str(item.get("subject", "")).strip()
                obj = str(item.get("object", "")).strip()
                predicate = str(item.get("predicate", "")).strip()

                for name, field, type_field in [
                    (subject, "主体", "subject_type"),
                    (obj, "客体", "object_type")
                ]:
                    if name not in targets:
                        continue

                    entity_type = str(
                        item.get(type_field, "")
                    ).strip()

                    type_counts[name][entity_type] += 1
                    relation_counts[name][predicate] += 1
                    dataset_counts[name][dataset] += 1

                    details.append({
                        "实体名称": name,
                        "出现位置": field,
                        "实体类型": entity_type,
                        "关系": predicate,
                        "主体": subject,
                        "客体": obj,
                        "数据集": dataset,
                        "文件": path.name,
                        "行号": line_no,
                        "原文": text
                    })

if not details:
    raise ValueError("未找到目标实体记录")

with output.open(
    "w", encoding="utf-8-sig", newline=""
) as f:
    writer = csv.DictWriter(
        f, fieldnames=list(details[0].keys())
    )
    writer.writeheader()
    writer.writerows(details)

lines = [
    "# V1.2战争候选政治实体全局类型证据审计",
    "",
    f"- 总匹配记录：{len(details)}",
    f"- 检查实体：{len(targets)}",
    "",
    "## 一、实体类型分布",
    ""
]

for name in sorted(targets):
    lines.append(f"### {name}")
    lines.append(
        f"- 总出现次数：{sum(type_counts[name].values())}"
    )

    for typ, count in type_counts[name].most_common():
        lines.append(f"- 类型 {typ}：{count}次")

    lines.append(
        "- 数据集：" +
        str(dict(dataset_counts[name]))
    )

    lines.append(
        "- 关系分布：" +
        str(dict(relation_counts[name]))
    )

    lines.append("")

lines += [
    "## 二、审核注意事项",
    "",
    "1. 数据集NER/SPO标签不等于Schema实体类型。",
    "2. 相同名称在不同语境下可能具有不同指称。",
    "3. 不根据单一关系自动确定实体类型。",
    "4. 不自动把ORG转换为PoliticalEntity。",
    "5. 需要结合原文、实体定义及历史时期核验。",
    "",
    "## 三、数据保护",
    "",
    "- 只读取train_data.json和dev_data.json。",
    "- 不修改原始数据。",
    "- 不修改V1.1。",
    "- 不修改知识图谱。",
    "- 不修改训练数据。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 65)
print("战争候选实体全局类型证据审计")
print("=" * 65)
print("总匹配记录:", len(details))

for name in sorted(targets):
    print("\n实体:", name)
    print("出现次数:", sum(type_counts[name].values()))
    print("类型分布:", dict(type_counts[name]))
    print("数据集分布:", dict(dataset_counts[name]))
    print("关系分布:", dict(relation_counts[name]))

print("\n输出文件:")
print(output)
print(report)

print("\n原始数据未修改")
print("V1.1未修改")
print("审计完成")
