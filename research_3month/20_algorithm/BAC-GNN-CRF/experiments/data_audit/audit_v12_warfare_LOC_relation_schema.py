from pathlib import Path
import csv
import json
from openpyxl import load_workbook

base = Path("experiments/data_audit")

review_file = base / "v12_warfare_LOC_first_review.csv"

schema_file = Path(
    "/mnt/d/xiangmu/东北民族古代方志知识图谱/"
    "5.Schema设计/V1.1修订版/"
    "东北多民族古代方志知识图谱_Schema设计_V1.1.xlsx"
)

raw_root = Path("datasets/C-CLUE-main/raw_data_guwen")

output = base / "v12_warfare_LOC_relation_schema_audit.csv"
report = base / "v12_warfare_LOC_relation_schema_audit.md"

# 读取LOC审核记录
with review_file.open(encoding="utf-8-sig", newline="") as f:
    review_rows = list(csv.DictReader(f))

if len(review_rows) != 7:
    raise ValueError("LOC审核记录数量异常")

# 读取V1.1关系Schema
wb = load_workbook(
    schema_file,
    read_only=True,
    data_only=True
)

ws = wb["关系类型"]
schema_rows = list(ws.iter_rows(values_only=True))
headers = [str(x).strip() if x is not None else "" for x in schema_rows[0]]

schema_relations = {}

for values in schema_rows[1:]:
    item = dict(zip(headers, values))
    name = str(item.get("关系名称中文") or "").strip()

    if name:
        schema_relations[name] = item

wb.close()

# 读取原始JSON
cache = {}
result = []

for row in review_rows:

    for locator in row["来源定位"].split(";"):

        filename, line_no = locator.rsplit(":", 1)

        if filename not in cache:
            with (raw_root / filename).open(
                encoding="utf-8"
            ) as f:
                cache[filename] = f.readlines()

        raw = json.loads(
            cache[filename][int(line_no) - 1]
        )

        spo = raw.get("spo_list", [])

        if isinstance(spo, dict):
            spo = [spo]

        for item in spo:

            predicate = str(
                item.get("predicate", "")
            ).strip()

            schema = schema_relations.get(predicate)

            if schema is None:
                schema_status = "V1.1未定义同名谓词"
                domain = ""
                range_ = ""
                semantic = ""
                restriction = ""
            else:
                schema_status = "存在同名谓词，需检查定义域和值域"
                domain = str(schema.get("主体类型/定义域") or "")
                range_ = str(schema.get("客体类型/值域") or "")
                semantic = str(schema.get("语义定义") or "")
                restriction = str(schema.get("使用限制") or "")

            result.append({
                "语境审核编号": row["语境审核编号"],
                "实体名称": row["实体名称"],
                "来源文件": filename,
                "来源行号": line_no,
                "原文": raw.get("text", ""),
                "主体": item.get("subject", ""),
                "原始关系": predicate,
                "客体": item.get("object", ""),
                "主体原始类型": item.get("subject_type", ""),
                "客体原始类型": item.get("object_type", ""),
                "V1.1谓词状态": schema_status,
                "Schema定义域": domain,
                "Schema值域": range_,
                "Schema语义": semantic,
                "Schema使用限制": restriction,
                "定义域审核": "待人工核验",
                "值域审核": "待人工核验",
                "语义一致性审核": "待人工核验",
                "建议处理方式": "待审核",
                "最终结论": "待确认"
            })

if not result:
    raise ValueError("没有生成关系审计记录")

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

# 汇总
from collections import Counter

predicate_counts = Counter(
    r["原始关系"] for r in result
)

status_counts = Counter(
    r["V1.1谓词状态"] for r in result
)

lines = [
    "# V1.2战争候选实体LOC关系Schema合规审计",
    "",
    f"- LOC语境组：{len(review_rows)}组",
    f"- 原始SPO记录：{len(result)}条",
    "",
    "## 一、关系分布",
    ""
]

for name, count in predicate_counts.items():
    lines.append(f"- {name}：{count}条")

lines += [
    "",
    "## 二、V1.1谓词检查",
    ""
]

for name, count in status_counts.items():
    lines.append(f"- {name}：{count}条")

lines += [
    "",
    "## 三、逐条审核记录",
    ""
]

for r in result:
    lines += [
        f'### {r["语境审核编号"]}：{r["主体"]}—{r["原始关系"]}—{r["客体"]}',
        f'- 来源：{r["来源文件"]}:{r["来源行号"]}',
        f'- 原始类型：{r["主体原始类型"]} → {r["客体原始类型"]}',
        f'- V1.1状态：{r["V1.1谓词状态"]}',
        f'- 定义域：{r["Schema定义域"]}',
        f'- 值域：{r["Schema值域"]}',
        f'- 原文：{r["原文"]}',
        ""
    ]

lines += [
    "## 四、重点语义风险",
    "",
    "1. 属于：检查V1.1是否存在适用的具体关系，不得自动映射。",
    "2. 去往：检查是否需要迁徙或移动类关系。",
    "3. 位于：检查人物主体是否符合现有定义域。",
    "4. 葬于：核验原文是否真正表达安葬。",
    "5. 所有关系必须同时满足定义域、值域和语义约束。",
    "",
    "## 五、数据保护",
    "",
    "- 不修改V1.1。",
    "- 不修改原始JSON。",
    "- 不修改正式知识图谱。",
    "- 不修改训练数据。",
    "- 不自动批准任何关系映射。",
    "- 最终审核结论全部待确认。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 70)
print("LOC关系Schema合规审计")
print("=" * 70)

print("语境组:", len(review_rows))
print("原始SPO记录:", len(result))

print("\n关系分布:")
for name, count in predicate_counts.items():
    print(name, count)

print("\nSchema检查:")
for name, count in status_counts.items():
    print(name, count)

print("\n输出文件:")
print(output)
print(report)

print("\nV1.1未修改")
print("原始JSON未修改")
print("知识图谱未修改")
print("训练数据未修改")
