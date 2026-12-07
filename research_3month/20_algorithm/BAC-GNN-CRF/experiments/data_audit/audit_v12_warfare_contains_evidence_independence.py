from pathlib import Path
import csv
import re
import hashlib
from collections import defaultdict, Counter

base = Path("experiments/data_audit")

source = base / "v12_warfare_contains_reuse_adjudication.csv"

output = base / "v12_warfare_contains_evidence_independence.csv"
report = base / "v12_warfare_contains_evidence_independence.md"


def normalize(text):
    return re.sub(r"\s+", "", str(text or ""))


with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if len(rows) != 5:
    raise ValueError(
        f"预期5条关系记录，实际{len(rows)}条"
    )

# 检查必要字段
required = [
    "语境审核编号",
    "实体名称",
    "原始关系",
    "主体",
    "客体",
    "原文",
    "来源文件",
    "来源行号",
    "候选方向"
]

for field in required:
    if field not in rows[0]:
        raise ValueError(f"缺少必要字段：{field}")

# 按原文内容分组
text_groups = defaultdict(list)

for row in rows:
    key = normalize(row["原文"])

    if not key:
        raise ValueError(
            f'原文为空：{row["语境审核编号"]}'
        )

    text_groups[key].append(row)

result = []

for row in rows:

    text_key = normalize(row["原文"])
    group = text_groups[text_key]

    group_id = hashlib.sha1(
        text_key.encode("utf-8")
    ).hexdigest()[:12]

    # 统计来源
    locations = sorted({
        f'{r["来源文件"]}:{r["来源行号"]}'
        for r in group
    })

    datasets = sorted({
        Path(r["来源文件"]).stem
        for r in group
    })

    triples = sorted({
        f'{r["主体"]}—{r["原始关系"]}—{r["客体"]}'
        for r in group
    })

    cross_dataset = len(datasets) > 1

    multi_triple = len(triples) > 1

    if len(group) > 1:
        evidence_status = "同一原文共享证据，不重复计数"
    else:
        evidence_status = "当前审核记录仅对应一个原文组"

    item = dict(row)

    item["独立原文分组编号"] = group_id
    item["同原文关系记录数"] = len(group)
    item["同原文不同三元组数"] = len(triples)
    item["同原文来源数量"] = len(locations)
    item["同原文涉及数据集"] = ";".join(datasets)
    item["同原文来源定位"] = ";".join(locations)

    item["是否跨数据集重复"] = (
        "是" if cross_dataset else "否"
    )

    item["是否同段多三元组"] = (
        "是" if multi_triple else "否"
    )

    item["证据独立性判断"] = evidence_status

    item["是否删除原始记录"] = "否"
    item["是否修改正式数据"] = "否"

    result.append(item)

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

# 汇总统计
dataset_counts = Counter(
    Path(r["来源文件"]).stem
    for r in rows
)

cross_dataset_groups = [
    group
    for group in text_groups.values()
    if len({
        Path(r["来源文件"]).stem
        for r in group
    }) > 1
]

multi_triple_groups = [
    group
    for group in text_groups.values()
    if len({
        (
            r["主体"],
            r["原始关系"],
            r["客体"]
        )
        for r in group
    }) > 1
]

lines = [
    "# V1.2战争候选包含关系证据独立性审计",
    "",
    "## 一、审计规模",
    "",
    f"- 原始关系记录：{len(rows)}条",
    f"- 不同原文组：{len(text_groups)}组",
    f"- 跨数据集重复原文组：{len(cross_dataset_groups)}组",
    f"- 同一原文产生多条三元组的分组：{len(multi_triple_groups)}组",
    "",
    "## 二、数据集分布",
    ""
]

for name, count in dataset_counts.items():
    lines.append(f"- {name}：{count}条")

lines += [
    "",
    "## 三、原文分组审计",
    ""
]

for index, (text, group) in enumerate(
    sorted(text_groups.items()),
    1
):

    locations = sorted({
        f'{r["来源文件"]}:{r["来源行号"]}'
        for r in group
    })

    datasets = sorted({
        Path(r["来源文件"]).stem
        for r in group
    })

    triples = sorted({
        f'{r["主体"]}—{r["原始关系"]}—{r["客体"]}'
        for r in group
    })

    lines += [
        f"### 原文组 {index}",
        f"- 原文组编号：{hashlib.sha1(text.encode('utf-8')).hexdigest()[:12]}",
        f"- 关系记录数：{len(group)}",
        f"- 涉及数据集：{'、'.join(datasets)}",
        f"- 来源定位：{'；'.join(locations)}",
        f"- 不同三元组数量：{len(triples)}",
        "",
        "三元组："
    ]

    for triple in triples:
        lines.append(f"- {triple}")

    lines += [
        "",
        "原文：",
        group[0]["原文"],
        ""
    ]

lines += [
    "## 四、证据独立性审核规则",
    "",
    "1. 相同原文只计为一个独立文本证据组。",
    "2. 同一原文产生多个三元组，不视为多份独立史料。",
    "3. train和dev中的相同原文不重复计算为独立证据。",
    "4. 不同原文也不自动等于不同历史史料，仍需核对文献出处。",
    "5. 保留每条原始三元组及其来源定位。",
    "",
    "## 五、数据保护",
    "",
    "- 原始五条关系全部保留。",
    "- 不删除重复记录。",
    "- 不修改原始JSON。",
    "- 不修改train和dev。",
    "- 不修改V1.1 Schema。",
    "- 不修改正式知识图谱。",
    "- 不修改BAC-GNN-GRF训练数据。",
    "",
    "## 六、审计结论",
    "",
    "本报告只评价当前文本证据的独立性，",
    "不直接判定历史事实真伪，",
    "也不自动批准关系映射。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 70)
print("V1.2包含关系证据独立性审计")
print("=" * 70)

print("原始关系记录:", len(rows))
print("不同原文组:", len(text_groups))
print("跨数据集重复原文组:", len(cross_dataset_groups))
print("同段多三元组分组:", len(multi_triple_groups))

print("\n数据集分布:")
for name, count in dataset_counts.items():
    print(name, count)

print("\n逐条审核:")

for row in result:
    print(
        row["语境审核编号"],
        "|",
        row["主体"],
        "—",
        row["原始关系"],
        "—",
        row["客体"],
        "| 原文组:",
        row["独立原文分组编号"],
        "| 同原文记录:",
        row["同原文关系记录数"]
    )

print("\n输出文件:")
print(output)
print(report)

print("\n原始数据未修改")
print("V1.1未修改")
print("知识图谱未修改")
print("训练数据未修改")
print("审计完成")
