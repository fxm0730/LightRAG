from pathlib import Path
import csv
from collections import defaultdict

base = Path("experiments/data_audit")

source = base / "v12_warfare_raw_source_verification.csv"
output = base / "v12_warfare_entity_type_review.csv"
report = base / "v12_warfare_entity_type_review.md"

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if not rows:
    raise ValueError("来源核验表为空")

# 独立来源去重
unique = {}

for row in rows:
    key = (row["来源文件"], row["来源行号"])
    unique[key] = row

# 汇总实体及其来源
entities = defaultdict(lambda: {
    "types": set(),
    "sources": set(),
    "triples": set()
})

for row in unique.values():
    for name, field in [
        (row["主体"], "主体类型"),
        (row["客体"], "客体类型")
    ]:
        entities[name]["types"].add(row[field])
        entities[name]["sources"].add(
            f'{row["来源文件"]}:{row["来源行号"]}'
        )
        entities[name]["triples"].add(
            f'{row["主体"]}—{row["关系"]}—{row["客体"]}'
        )

result = []

for name, info in sorted(entities.items()):
    if name == "秦":
        role = "候选被攻击方"
    else:
        role = "原文列举的候选攻击方"

    result.append({
        "实体名称": name,
        "原始实体类型": ";".join(sorted(info["types"])),
        "候选Schema类型": "PoliticalEntity",
        "候选历史角色": role,
        "来源数量": len(info["sources"]),
        "来源定位": ";".join(sorted(info["sources"])),
        "相关三元组": ";".join(sorted(info["triples"])),
        "政治实体身份核验": "待人工确认",
        "是否纳入V1.2": "待定",
        "审核依据": ""
    })

if len(result) != 7:
    raise ValueError(f"预期7个实体，实际{len(result)}个")

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f, fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

lines = [
    "# V1.2战争参与实体类型审核",
    "",
    f"- 独立原始来源：{len(unique)}",
    f"- 候选政治实体：{len(result)}",
    "",
    "## 一、实体类型审核",
    ""
]

for row in result:
    lines += [
        f"### {row['实体名称']}",
        f"- 原始类型：{row['原始实体类型']}",
        f"- 候选类型：{row['候选Schema类型']}",
        f"- 候选角色：{row['候选历史角色']}",
        f"- 来源数量：{row['来源数量']}",
        "- 最终结论：待人工确认",
        ""
    ]

lines += [
    "## 二、重点问题",
    "",
    "原文列出齐、韩、魏、赵、宋、中山六个名称，",
    "但使用五国共攻秦的表述。",
    "",
    "不得仅根据ORG标签认定政治实体类型。",
    "不得仅根据原文列举认定实际参战。",
    "",
    "## 三、数据保护",
    "",
    "- V1.1未修改。",
    "- 原始JSON未修改。",
    "- 知识图谱未修改。",
    "- BAC-GNN-GRF训练数据未修改。",
    "- 人工最终结论均待确认。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 65)
print("战争参与实体类型审核表")
print("=" * 65)
print("独立来源:", len(unique))
print("候选实体:", len(result))

for row in result:
    print(
        row["实体名称"],
        "|",
        row["原始实体类型"],
        "|",
        row["候选历史角色"]
    )

print("\n输出:")
print(output)
print(report)

print("\n未修改V1.1")
print("未修改知识图谱")
print("未修改训练数据")
