from pathlib import Path
from openpyxl import load_workbook
import csv

schema = Path(
    "/mnt/d/xiangmu/东北民族古代方志知识图谱/"
    "5.Schema设计/V1.1修订版/"
    "东北多民族古代方志知识图谱_Schema设计_V1.1.xlsx"
)

base = Path("experiments/data_audit")
out_participation = base / "v12_participated_in_review.csv"
out_recorded = base / "v12_recorded_in_review.csv"
report = base / "v12_priority_relation_review_report.md"

if not schema.exists():
    raise FileNotFoundError(schema)

wb = load_workbook(schema, read_only=True, data_only=True)

def read_sheet(name):
    ws = wb[name]
    rows = list(ws.iter_rows(values_only=True))
    headers = [
        str(v).strip() if v is not None else ""
        for v in rows[0]
    ]
    return [
        dict(zip(headers, row))
        for row in rows[1:]
        if any(v is not None for v in row)
    ]

entities = read_sheet("实体类型")
relations = read_sheet("关系类型")
wb.close()

entity_map = {
    r["英文标识"]: r
    for r in entities
}

def get_relation(name):
    matches = [
        r for r in relations
        if str(r["关系名称中文"]).strip() == name
    ]
    if len(matches) != 1:
        raise ValueError(f"{name}关系定义数量异常")
    return matches[0]

participation = get_relation("参与")
recorded = get_relation("记载于")

# 第一部分：参与关系
participant_types = [
    "Person",
    "EthnicGroup",
    "PoliticalEntity",
    "Organization"
]

participant_questions = {
    "Person": (
        "人物是否直接参与事件",
        "人物身份与事件参与行为必须有证据"
    ),
    "EthnicGroup": (
        "是否为群体整体参与事件",
        "不得将个别成员参与扩大为整个民族参与"
    ),
    "PoliticalEntity": (
        "政权是否以政治主体身份参与事件",
        "应区分政权参与、统治者参与和军队参与"
    ),
    "Organization": (
        "组织是否以组织身份参与事件",
        "应区分组织参与与组织成员个人参与"
    )
}

participant_rows = []

for entity_type in participant_types:
    entity = entity_map[entity_type]

    question, boundary = participant_questions[entity_type]

    participant_rows.append({
        "关系名称": "参与",
        "英文标识": participation["英文标识"],
        "原始定义域": participation["主体类型/定义域"],
        "原始值域": participation["客体类型/值域"],
        "候选主体类型": entity_type,
        "实体中文名称": entity["实体类型中文名"],
        "实体定义": entity["定义"],
        "实体使用边界": entity["使用边界"],
        "核心审查问题": question,
        "必须满足的限制": boundary,
        "语义审核结论": "待审核",
        "最终是否纳入V1.2": "待定",
        "审核依据": ""
    })

# 第二部分：记载于关系
recorded_rows = []

for entity in entities:
    entity_type = entity["英文标识"]
    name = entity["实体类型中文名"]

    if entity_type == "Document":
        question = "文献作为主体时，是否表示被其他文献记载？"
        boundary = "必须区分文献内容记载与文献之间的引用关系"

    elif entity_type == "DocumentEdition":
        question = "文献版本是否需要作为独立主体？"
        boundary = "必须区分作品本身与具体版本的著录信息"

    elif entity_type == "HistoricalClaim":
        question = "历史解释主张是否可以被其他文献记载？"
        boundary = "应保留主张内容、提出者和证据之间的关联"

    else:
        question = f"{name}是否可以作为文献记载关系的主体？"
        boundary = "必须存在具体文献和可定位的原文证据"

    recorded_rows.append({
        "关系名称": "记载于",
        "英文标识": recorded["英文标识"],
        "原始定义域": recorded["主体类型/定义域"],
        "原始值域": recorded["客体类型/值域"],
        "候选主体类型": entity_type,
        "实体中文名称": name,
        "实体定义": entity["定义"],
        "实体使用边界": entity["使用边界"],
        "核心审查问题": question,
        "必须满足的限制": boundary,
        "语义审核结论": "待审核",
        "最终是否纳入V1.2": "待定",
        "审核依据": ""
    })

def save_csv(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(rows[0].keys())
        )
        writer.writeheader()
        writer.writerows(rows)

save_csv(out_participation, participant_rows)
save_csv(out_recorded, recorded_rows)

lines = [
    "# Schema V1.2重点关系语义审查报告",
    "",
    "## 一、审查依据",
    "",
    "- 原始Schema：V1.1",
    "- 实体类型：17类",
    "- 关系类型：22类",
    "- 本轮重点：参与、记载于",
    "",
    "## 二、参与关系",
    "",
    f"- 原始定义域：{participation['主体类型/定义域']}",
    f"- 原始值域：{participation['客体类型/值域']}",
    f"- 原始语义：{participation['语义定义']}",
    f"- 原始限制：{participation['使用限制']}",
    "- 候选主体类型：Person、EthnicGroup、PoliticalEntity、Organization",
    "- 需要重点区分个体参与、群体参与、政权参与和组织参与。",
    "",
    "## 三、记载于关系",
    "",
    f"- 原始定义域：{recorded['主体类型/定义域']}",
    f"- 原始值域：{recorded['客体类型/值域']}",
    f"- 原始语义：{recorded['语义定义']}",
    f"- 候选实体类型数量：{len(recorded_rows)}",
    "- 需要重点核实文献与文献版本作为主体的特殊情况。",
    "",
    "## 四、审查原则",
    "",
    "1. 不因实体类型存在就自动允许其参与所有关系。",
    "2. 不因同段出现就推断参与关系。",
    "3. 不将个体行为扩大为群体行为。",
    "4. 不将文献记载关系与文献引用关系混淆。",
    "5. 所有关系必须具有可追溯证据。",
    "6. 保留V1.1原始定义，逐项记录变更理由。",
    "",
    "## 五、审查状态",
    "",
    "- 本轮仅生成审查表。",
    "- 尚未批准任何定义域扩展。",
    "- 尚未修改V1.1。",
    "- 尚未修改正式知识图谱。",
    "- 尚未修改训练数据。",
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 65)
print("V1.2重点关系专项审查表")
print("=" * 65)
print("参与关系候选主体:", len(participant_rows))
print("记载于候选主体:", len(recorded_rows))
print("实体类型总数:", len(entities))
print("关系类型总数:", len(relations))

print("\n生成文件:")
print(out_participation)
print(out_recorded)
print(report)

print("\nV1.1未修改")
print("知识图谱未修改")
print("训练数据未修改")
print("专项审查表生成完成")
