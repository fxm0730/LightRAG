from pathlib import Path
import csv
from openpyxl import load_workbook

base = Path("experiments/data_audit")

schema_file = Path(
    "/mnt/d/xiangmu/东北民族古代方志知识图谱/"
    "5.Schema设计/V1.1修订版/"
    "东北多民族古代方志知识图谱_Schema设计_V1.1.xlsx"
)

output = base / "v12_warfare_relation_semantic_overlap_matrix.csv"
report = base / "v12_warfare_relation_semantic_overlap_matrix.md"

if not schema_file.exists():
    raise FileNotFoundError(schema_file)

# 读取V1.1关系定义
wb = load_workbook(
    schema_file,
    read_only=True,
    data_only=True
)

ws = wb["关系类型"]
raw = list(ws.iter_rows(values_only=True))

headers = [
    str(x).strip() if x is not None else ""
    for x in raw[0]
]

required = [
    "关系名称中文",
    "英文标识",
    "主体类型/定义域",
    "客体类型/值域",
    "语义定义",
    "使用限制",
    "级别"
]

for field in required:
    if field not in headers:
        raise ValueError(f"Schema缺少字段：{field}")

relations = []

for values in raw[1:]:
    item = dict(zip(headers, values))

    if item.get("关系名称中文"):
        relations.append(item)

wb.close()

if len(relations) != 22:
    raise ValueError(
        f"预期22种关系，实际{len(relations)}种"
    )

# 五个候选关系概念
candidates = [
    {
        "候选关系": "包含",
        "候选性质": "现有关系复用",
        "候选定义域": "地名/行政区",
        "候选值域": "地名",
        "候选语义": "一个地理区域或行政区域包含另一个地理区域",
        "重点问题": "是否与V1.1包含关系完全一致"
    },
    {
        "候选关系": "逃往",
        "候选性质": "潜在新增关系",
        "候选定义域": "人物",
        "候选值域": "地名/地理实体",
        "候选语义": "人物因逃亡行为前往某地",
        "重点问题": "是否区别于一般迁徙及移动"
    },
    {
        "候选关系": "居住于",
        "候选性质": "潜在新增关系",
        "候选定义域": "人物",
        "候选值域": "地名/地理实体",
        "候选语义": "人物在特定时期居住于某地",
        "重点问题": "是否区别于民族分布和一般位置"
    },
    {
        "候选关系": "死亡于",
        "候选性质": "潜在新增关系",
        "候选定义域": "人物",
        "候选值域": "地名/地理实体",
        "候选语义": "人物在某地死亡",
        "重点问题": "是否区别于事件发生地点及安葬地点"
    },
    {
        "候选关系": "位于（人物主体扩展）",
        "候选性质": "现有关系定义域扩展",
        "候选定义域": "人物/组织/遗址/建筑",
        "候选值域": "地名/地理实体",
        "候选语义": "人物或其他实体在特定时期处于某地",
        "重点问题": "是否有必要扩展V1.1位于关系定义域"
    }
]

result = []

for candidate in candidates:
    for relation in relations:

        existing_name = str(
            relation["关系名称中文"]
        ).strip()

        if (
            candidate["候选关系"] == "包含"
            and existing_name == "包含"
        ):
            initial_status = "现有关系自身定义基准"
        else:
            initial_status = "待人工语义比较"

        result.append({
            "候选关系": candidate["候选关系"],
            "候选性质": candidate["候选性质"],
            "候选定义域": candidate["候选定义域"],
            "候选值域": candidate["候选值域"],
            "候选语义": candidate["候选语义"],
            "重点问题": candidate["重点问题"],
            "V1.1关系名称": existing_name,
            "V1.1英文标识": relation["英文标识"],
            "V1.1定义域": relation["主体类型/定义域"],
            "V1.1值域": relation["客体类型/值域"],
            "V1.1语义定义": relation["语义定义"],
            "V1.1使用限制": relation["使用限制"],
            "初步检查状态": initial_status,
            "语义重叠程度": "待人工判断",
            "定义域兼容性": "待人工判断",
            "值域兼容性": "待人工判断",
            "方向兼容性": "待人工判断",
            "是否可以复用": "待人工判断",
            "是否需要扩展": "待人工判断",
            "是否需要新增": "待人工判断",
            "最终审核结论": "待确认",
            "审核依据": ""
        })

if len(result) != 110:
    raise ValueError(
        f"预期110条对照记录，实际{len(result)}条"
    )

# 输出CSV
with output.open(
    "w",
    encoding="utf-8-sig",
    newline=""
) as f:
    writer = csv.DictWriter(
        f,
        fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

# 输出报告
lines = [
    "# V1.2战争候选关系语义重叠矩阵",
    "",
    f"- V1.1现有关系：{len(relations)}种",
    f"- 候选关系概念：{len(candidates)}种",
    f"- 对照记录：{len(result)}条",
    "",
    "## 一、候选关系",
    ""
]

for c in candidates:
    lines += [
        f"### {c['候选关系']}",
        f"- 性质：{c['候选性质']}",
        f"- 定义域：{c['候选定义域']}",
        f"- 值域：{c['候选值域']}",
        f"- 语义：{c['候选语义']}",
        f"- 审查重点：{c['重点问题']}",
        ""
    ]

lines += [
    "## 二、V1.1现有关系",
    ""
]

for i, r in enumerate(relations, 1):
    lines += [
        f"{i}. {r['关系名称中文']}（{r['英文标识']}）",
        f"   - 定义域：{r['主体类型/定义域']}",
        f"   - 值域：{r['客体类型/值域']}",
        f"   - 语义：{r['语义定义']}",
        f"   - 限制：{r['使用限制']}",
        ""
    ]

lines += [
    "## 三、审查规则",
    "",
    "1. 必须同时比较定义域和值域。",
    "2. 必须比较关系方向。",
    "3. 必须比较语义范围及使用限制。",
    "4. 不能仅凭关系名称相似认定语义重复。",
    "5. 不能仅凭关系名称不同认定语义独立。",
    "6. 包含作为V1.1现有关系进行复用检查。",
    "7. 逃往、居住于、死亡于作为潜在新增关系评估。",
    "8. 位于作为现有关系定义域扩展进行评估。",
    "9. 所有最终结论由人工审核。",
    "",
    "## 四、数据保护",
    "",
    "- 仅读取V1.1。",
    "- 不修改V1.1。",
    "- 不修改原始JSON。",
    "- 不修改正式知识图谱。",
    "- 不修改BAC-GNN-GRF训练数据。",
    "- 不自动批准任何关系扩展。",
    "",
    "## 五、审核状态",
    "",
    "全部对照记录保留待人工确认。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 70)
print("V1.2候选关系语义重叠矩阵")
print("=" * 70)
print("V1.1关系:", len(relations))
print("候选关系:", len(candidates))
print("对照记录:", len(result))

for c in candidates:
    print(
        c["候选关系"],
        "|",
        sum(
            r["候选关系"] == c["候选关系"]
            for r in result
        ),
        "条"
    )

print("\n输出文件:")
print(output)
print(report)

print("\nV1.1未修改")
print("知识图谱未修改")
print("训练数据未修改")
print("最终结论全部待确认")
