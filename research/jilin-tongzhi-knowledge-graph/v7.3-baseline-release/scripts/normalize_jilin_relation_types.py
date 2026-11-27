from pathlib import Path
import xml.etree.ElementTree as ET
import csv
import json
from collections import Counter, defaultdict

root = Path("rag_storage_jilin_v6/jilin_tongzhi_v6")
graph = root / "graph_chunk_entity_relation.graphml"

ns = {"g": "http://graphml.graphdrawing.org/xmlns"}

tree = ET.parse(graph)
xmlroot = tree.getroot()

keymap = {
    key.get("id"): key.get("attr.name", key.get("id"))
    for key in xmlroot.findall(".//g:key", ns)
}

edges = xmlroot.findall(".//g:edge", ns)

english_counts = Counter()
chinese_counts = Counter()
pairs = Counter()
details = []

for edge in edges:
    item = {
        "source": edge.get("source"),
        "target": edge.get("target")
    }

    for d in edge.findall("g:data", ns):
        item[keymap.get(d.get("key"), d.get("key"))] = d.text or ""

    keywords = [
        x.strip()
        for x in item.get("keywords", "").split(",")
        if x.strip()
    ]

    english = [x for x in keywords if x.isascii()]
    chinese = [x for x in keywords if not x.isascii()]

    for x in english:
        english_counts[x] += 1

    for x in chinese:
        chinese_counts[x] += 1

    pairs[(
        "|".join(english) if english else "无英文标签",
        "|".join(chinese) if chinese else "无中文标签"
    )] += 1

    details.append({
        "source": item["source"],
        "target": item["target"],
        "english_type": "|".join(english),
        "chinese_type": "|".join(chinese),
        "description": item.get("description", ""),
        "file_path": item.get("file_path", "")
    })

out = Path("results/final_delivery/reports")
out.mkdir(parents=True, exist_ok=True)

# 英文关系类型统计
with (out / "jilin_v6_english_relation_types.csv").open(
    "w", encoding="utf-8-sig", newline=""
) as f:
    w = csv.writer(f)
    w.writerow(["关系类型", "出现次数"])
    w.writerows(english_counts.most_common())

# 中文关系类型统计
with (out / "jilin_v6_chinese_relation_types.csv").open(
    "w", encoding="utf-8-sig", newline=""
) as f:
    w = csv.writer(f)
    w.writerow(["关系类型", "出现次数"])
    w.writerows(chinese_counts.most_common())

# 中英文组合统计
with (out / "jilin_v6_relation_type_pairs.csv").open(
    "w", encoding="utf-8-sig", newline=""
) as f:
    w = csv.writer(f)
    w.writerow(["英文标签", "中文标签", "出现次数"])
    for (en, zh), count in pairs.most_common():
        w.writerow([en, zh, count])

# 全部关系明细
with (out / "jilin_v6_normalized_relation_details.csv").open(
    "w", encoding="utf-8-sig", newline=""
) as f:
    fields = [
        "source", "target", "english_type",
        "chinese_type", "description", "file_path"
    ]
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(details)

summary = {
    "total_edges": len(edges),
    "english_type_count": len(english_counts),
    "chinese_type_count": len(chinese_counts),
    "relation_type_combinations": len(pairs),
    "english_distribution": dict(english_counts.most_common()),
    "chinese_distribution": dict(chinese_counts.most_common())
}

(out / "jilin_v6_normalized_relation_summary.json").write_text(
    json.dumps(summary, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print("=" * 65)
print("吉林通志 V6 关系类型规范化分析")
print("=" * 65)

print("关系边总数：", len(edges))
print("英文标签数量：", len(english_counts))
print("中文标签数量：", len(chinese_counts))
print("中英文组合数量：", len(pairs))

print("\n英文关系类型前15：")
for name, count in english_counts.most_common(15):
    print(name, ":", count)

print("\n中文关系类型前15：")
for name, count in chinese_counts.most_common(15):
    print(name, ":", count)

print("\n输出目录：", out)
print("原始GraphML未修改")
print("原始实体和关系数据未修改")
print("=" * 65)
