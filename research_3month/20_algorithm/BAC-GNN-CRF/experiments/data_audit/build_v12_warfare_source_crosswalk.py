from pathlib import Path
import csv
import ast
import re
from collections import Counter

base = Path("experiments/data_audit")

warfare_file = base / "warfare_relation_review_18.csv"
overlap_file = base / "overlap_relation_conflict_details.csv"

output = base / "v12_warfare_source_crosswalk.csv"
report = base / "v12_warfare_source_crosswalk.md"

def normalize(text):
    return re.sub(r"\s+", "", str(text or ""))

def read_csv(path):
    with path.open(
        encoding="utf-8-sig",
        newline=""
    ) as f:
        return list(csv.DictReader(f))

warfare = read_csv(warfare_file)
overlap = read_csv(overlap_file)

if len(warfare) != 18:
    raise ValueError("战争审查记录数量异常")

# 建立原文索引
overlap_index = {}

for item in overlap:
    key = normalize(item["文本"])
    overlap_index.setdefault(key, []).append(item)

result = []

for index, row in enumerate(warfare, 1):
    text_key = normalize(row["原文"])

    target = (
        row["原始主体"].strip(),
        row["原始关系"].strip(),
        row["原始客体"].strip()
    )

    candidates = overlap_index.get(text_key, [])
    matches = []

    for conflict in candidates:
        for field in ["A集合记录", "B集合记录"]:
            raw = conflict.get(field, "")

            if not raw:
                continue

            try:
                records = ast.literal_eval(raw)
            except (ValueError, SyntaxError):
                continue

            if not isinstance(records, list):
                continue

            for record in records:
                triple = (
                    str(record.get("主体", "")).strip(),
                    str(record.get("关系", "")).strip(),
                    str(record.get("客体", "")).strip()
                )

                if triple != target:
                    continue

                matches.append({
                    "来源字段": field,
                    "原始集合": record.get("集合", ""),
                    "原始文件": record.get("文件", ""),
                    "原始行号": record.get("行号", ""),
                    "主体类型": record.get("主体类型", ""),
                    "客体类型": record.get("客体类型", ""),
                    "冲突集合对": conflict.get("集合对", "")
                })

    # 去除完全相同的来源定位
    unique = {
        (
            m["原始集合"],
            m["原始文件"],
            str(m["原始行号"]),
            m["来源字段"]
        ): m
        for m in matches
    }

    matches = list(unique.values())

    if not matches:
        result.append({
            "审查记录序号": index,
            "复核编号": row["复核编号"],
            "原始数据集合": row["数据集合"],
            "主体": target[0],
            "关系": target[1],
            "客体": target[2],
            "来源文件": "",
            "来源行号": "",
            "来源数据集": "",
            "主体类型": "",
            "客体类型": "",
            "来源匹配状态": "未匹配",
            "匹配数量": 0
        })
    else:
        for match in matches:
            result.append({
                "审查记录序号": index,
                "复核编号": row["复核编号"],
                "原始数据集合": row["数据集合"],
                "主体": target[0],
                "关系": target[1],
                "客体": target[2],
                "来源文件": match["原始文件"],
                "来源行号": match["原始行号"],
                "来源数据集": match["原始集合"],
                "主体类型": match["主体类型"],
                "客体类型": match["客体类型"],
                "来源匹配状态": "已匹配候选",
                "匹配数量": len(matches)
            })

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

status_counts = Counter(
    r["来源匹配状态"] for r in result
)

unique_records = {
    r["审查记录序号"]: r
    for r in result
}

matched = sum(
    1 for r in unique_records.values()
    if r["来源匹配状态"] == "已匹配候选"
)

unmatched = 18 - matched

lines = [
    "# V1.2战争关系原始来源交叉核验报告",
    "",
    f"- 原始战争审查记录：{len(warfare)}条",
    f"- 来源交叉核验输出：{len(result)}条",
    f"- 已匹配审查记录：{matched}条",
    f"- 未匹配审查记录：{unmatched}条",
    "",
    "## 一、来源定位结果",
    ""
]

for r in result:
    lines.append(
        f"- {r['复核编号']} | "
        f"{r['主体']}—{r['关系']}—{r['客体']} | "
        f"{r['来源文件']} | "
        f"行号={r['来源行号']} | "
        f"{r['来源匹配状态']}"
    )

lines += [
    "",
    "## 二、来源核验注意事项",
    "",
    "- 文件名和行号是来源定位候选，不代表人工核验通过。",
    "- 同一行可能对应不同数据集合中的记录。",
    "- 不自动判断重复关系是否应删除。",
    "- 不自动批准战争方向。",
    "- 不自动确认战争参与方。",
    "",
    "## 三、数据保护",
    "",
    "- 原始战争审查文件未修改。",
    "- overlap冲突文件未修改。",
    "- V1.1未修改。",
    "- 正式知识图谱未修改。",
    "- 训练数据未修改。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 65)
print("战争关系原始来源交叉核验")
print("=" * 65)
print("原始记录:", len(warfare))
print("交叉核验结果:", len(result))
print("已匹配审查记录:", matched)
print("未匹配审查记录:", unmatched)

print("\n匹配情况:")

for number, row in unique_records.items():
    print(
        row["复核编号"],
        "|",
        row["主体"],
        row["关系"],
        row["客体"],
        "|",
        row["来源匹配状态"]
    )

print("\n输出文件:")
print(output)
print(report)

print("\n所有原始数据保持不变")
print("来源交叉核验完成")
