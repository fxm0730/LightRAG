from pathlib import Path
from collections import Counter
import xml.etree.ElementTree as ET
import csv
import json

root = Path("results/final_delivery/v7_3")

graph_file = Path(
    "results/final_delivery/v7_2/"
    "jilin_v7_2_normalized.graphml"
)

entity_file = root / "jilin_v73_entities_baseline.csv"
relation_file = root / "jilin_v73_relations_baseline.csv"

ns = {"g": "http://graphml.graphdrawing.org/xmlns"}

xml = ET.parse(graph_file).getroot()
graph = xml.find("g:graph", ns)

keys = {
    x.get("id"): x.get("attr.name", x.get("id"))
    for x in xml.findall("g:key", ns)
}

def attrs(element):
    return {
        keys.get(x.get("key"), x.get("key")): x.text or ""
        for x in element.findall("g:data", ns)
    }

nodes = {}
for node in graph.findall("g:node", ns):
    nodes[node.get("id")] = attrs(node)

edges = graph.findall("g:edge", ns)

with entity_file.open(encoding="utf-8-sig", newline="") as f:
    exported_entities = list(csv.DictReader(f))

with relation_file.open(encoding="utf-8-sig", newline="") as f:
    exported_relations = list(csv.DictReader(f))

# 实体属性字段检查
entity_fields = Counter()
type_stats = Counter()
missing_name = []
missing_type = []

for node_id, data in nodes.items():
    entity_fields.update(data.keys())

    name = data.get("entity_name") or data.get("name")
    entity_type = data.get("entity_type") or data.get("type")

    if not name:
        missing_name.append(node_id)

    if not entity_type:
        missing_type.append(node_id)

    if entity_type:
        type_stats[entity_type] += 1

# 关系结构检查
orphan_edges = []
missing_relation_type = []
edge_types = Counter()
edge_pairs = Counter()

for edge in edges:
    s = edge.get("source")
    t = edge.get("target")
    data = attrs(edge)

    if s not in nodes or t not in nodes:
        orphan_edges.append((s, t))

    relation_type = (
        data.get("description")
        or data.get("keywords")
        or data.get("relation_type")
        or data.get("type")
    )

    if not relation_type:
        missing_relation_type.append((s, t))
    else:
        edge_types[relation_type] += 1

    edge_pairs[(s, t)] += 1

duplicate_pairs = {
    f"{s} -> {t}": count
    for (s, t), count in edge_pairs.items()
    if count > 1
}

# CSV与原图数量核对
entity_ids = [x.get("实体ID") for x in exported_entities]
duplicate_ids = [
    k for k, v in Counter(entity_ids).items()
    if v > 1
]

entity_count_match = len(exported_entities) == len(nodes)
relation_count_match = len(exported_relations) == len(edges)

checks = {
    "实体数量一致": entity_count_match,
    "关系数量一致": relation_count_match,
    "实体ID无重复": not duplicate_ids,
    "关系端点全部存在": not orphan_edges,
    "实体名称字段完整": not missing_name,
    "实体类型字段完整": not missing_type,
    "关系类型字段完整": not missing_relation_type,
}

report = {
    "source": str(graph_file),
    "node_count": len(nodes),
    "edge_count": len(edges),
    "csv_entity_count": len(exported_entities),
    "csv_relation_count": len(exported_relations),
    "graph_default_edge_direction": graph.get("edgedefault"),
    "node_attribute_fields": dict(entity_fields),
    "entity_type_distribution": dict(type_stats.most_common()),
    "relation_type_top30": dict(edge_types.most_common(30)),
    "checks": checks,
    "missing_entity_names_count": len(missing_name),
    "missing_entity_names_examples": missing_name[:30],
    "missing_entity_types_count": len(missing_type),
    "missing_entity_types_examples": missing_type[:30],
    "orphan_edges_count": len(orphan_edges),
    "orphan_edges_examples": orphan_edges[:30],
    "missing_relation_type_count": len(missing_relation_type),
    "duplicate_entity_ids": duplicate_ids[:30],
    "duplicate_endpoint_pairs_count": len(duplicate_pairs),
    "duplicate_endpoint_pairs_examples": dict(
        list(duplicate_pairs.items())[:30]
    ),
    "all_checks_passed": all(checks.values()),
    "original_graph_modified": False
}

target = root / "jilin_v73_export_quality_validation.json"

target.write_text(
    json.dumps(report, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print("=" * 65)
print("吉林通志 V7.2基准图谱导出质量检查")
print("=" * 65)

for name, value in checks.items():
    print(("通过" if value else "需要检查"), name)

print("\n实体数：", len(nodes))
print("关系数：", len(edges))
print("实体名称缺失：", len(missing_name))
print("实体类型缺失：", len(missing_type))
print("关系端点异常：", len(orphan_edges))
print("关系类型缺失：", len(missing_relation_type))
print("重复实体ID：", len(duplicate_ids))
print("\n实体属性字段：", dict(entity_fields))
print("\n实体类型分布：")

for name, count in type_stats.most_common():
    print(name, count)

print("\n质量检查报告：", target)
print("原始V7.2图谱未修改")
print("=" * 65)
