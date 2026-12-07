from pathlib import Path
import csv
from collections import defaultdict
import re

base = Path("experiments/data_audit")

source = base / "v12_warfare_contains_evidence_independence.csv"

output = base / "v12_warfare_historical_geography_dossier.csv"
report = base / "v12_warfare_historical_geography_dossier.md"

def normalize(text):
    return re.sub(r"\s+", "", str(text or ""))

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if len(rows) != 5:
    raise ValueError(f"预期5条关系，实际{len(rows)}条")

groups = defaultdict(list)

for row in rows:
    groups[row["独立原文分组编号"]].append(row)

if len(groups) != 3:
    raise ValueError(f"预期3组独立原文，实际{len(groups)}组")

rules = {
    "7023358d47d3": {
        "审核对象": "中山",
        "语境类型": "历史行政区域或地域并列语境",
        "初步指称问题": "中山是否为冀州所属的历史行政区域",
        "重点核验": "中山在该原文所处历史时期的行政属性及与冀州的关系",
        "候选类型": "Place / HistoricalAdministrativeRegion / PoliticalEntity",
    },
    "221e4f3ab0e8": {
        "审核对象": "无极、中山",
        "语境类型": "人物籍贯语境",
        "初步指称问题": "中山无极人是否表示人物籍贯为中山郡或中山地域内的无极县",
        "重点核验": "无极的历史行政属性、中山的历史地域范围及二者的隶属关系",
        "候选类型": "Place / HistoricalAdministrativeRegion",
    },
    "d42d019cc8c0": {
        "审核对象": "赵",
        "语境类型": "历史地域与政治辖域语境",
        "初步指称问题": "赵之襄国、邯郸、易阳中的赵究竟指赵国政权还是其辖域",
        "重点核验": "赵的实体性质、具体历史时期及三个地点与赵的关系",
        "候选类型": "PoliticalEntity / HistoricalAdministrativeRegion / Place",
    }
}

result = []

for group_id, items in groups.items():

    if group_id not in rules:
        raise ValueError(f"缺少审核规则：{group_id}")

    rule = rules[group_id]
    first = items[0]

    triples = sorted({
        f'{r["主体"]}—{r["原始关系"]}—{r["客体"]}'
        for r in items
    })

    sources = sorted({
        f'{r["来源文件"]}:{r["来源行号"]}'
        for r in items
    })

    datasets = sorted({
        r["同原文涉及数据集"]
        for r in items
    })

    result.append({
        "证据组编号": group_id,
        "审核对象": rule["审核对象"],
        "原文": first["原文"],
        "原始三元组": "；".join(triples),
        "原始记录数量": len(items),
        "来源定位": "；".join(sources),
        "涉及数据集": "；".join(datasets),
        "语境类型": rule["语境类型"],
        "初步指称问题": rule["初步指称问题"],
        "重点核验事项": rule["重点核验"],
        "候选实体类型": rule["候选类型"],
        "历史时期核验": "待核验",
        "行政层级核验": "待核验",
        "实体指称结论": "待人工确认",
        "关系映射结论": "待人工确认",
        "最终审核状态": "待确认",
        "审核依据": ""
    })

result.sort(key=lambda x: x["证据组编号"])

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

lines = [
    "# V1.2战争候选实体历史地理消歧证据档案",
    "",
    "- 原始关系记录：5条",
    "- 独立原文组：3组",
    "- 当前性质：历史地理实体消歧前置审核",
    "",
    "## 一、中山：冀州并列地域",
    "",
    "原文：今以冀州之河东、河内、魏郡、赵国、中山、常山、钜鹿、安平、甘陵、平原凡十郡。",
    "",
    "审核重点：",
    "- 核实中山的历史时期。",
    "- 核实中山是否为行政区域。",
    "- 核实中山与冀州的历史层级关系。",
    "",
    "## 二、无极与中山：人物籍贯",
    "",
    "原文：文昭甄皇后，中山无极人。",
    "",
    "审核重点：",
    "- 无极在该历史时期的行政属性。",
    "- 中山的具体历史指称。",
    "- 是否存在中山与无极的行政隶属关系。",
    "",
    "## 三、赵：历史地域与政权指称",
    "",
    "原文：赵之襄国、邯郸、易阳以益魏郡。",
    "",
    "审核重点：",
    "- 赵是否指赵国政权。",
    "- 是否指赵国的历史辖域。",
    "- 三个地点在该历史时期的行政属性。",
    "- 是否适合建立包含关系。",
    "",
    "## 四、统一审核规则",
    "",
    "1. 不以现代地名直接替代历史实体。",
    "2. 不以同名认定同一历史实体。",
    "3. 必须结合原文所属历史时期。",
    "4. 必须区分政权、行政区和一般地域。",
    "5. 行政隶属与空间包含不得直接等同。",
    "6. 历史证据不足时保留待确认。",
    "",
    "## 五、数据保护",
    "",
    "- 原始JSON不修改。",
    "- 原始train/dev不修改。",
    "- V1.1 Schema不修改。",
    "- 正式知识图谱不修改。",
    "- BAC-GNN-GRF训练数据不修改。",
    "- 不自动批准任何实体合并或关系映射。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 70)
print("历史地理实体消歧证据档案")
print("=" * 70)
print("原始关系记录:", len(rows))
print("独立原文组:", len(result))

for item in result:
    print("\n证据组:", item["证据组编号"])
    print("审核对象:", item["审核对象"])
    print("原始三元组:", item["原始三元组"])
    print("来源:", item["来源定位"])
    print("核验事项:", item["重点核验事项"])

print("\n输出文件:")
print(output)
print(report)

print("\n原始数据未修改")
print("V1.1未修改")
print("正式知识图谱未修改")
print("训练数据未修改")
