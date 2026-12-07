from pathlib import Path
import xml.etree.ElementTree as ET
from collections import Counter, deque
import json
import hashlib

source = Path(
    "results/final_delivery/v7_1/"
    "jilin_v7_1_normalized.graphml"
)

target = Path(
    "results/final_delivery/v7_2/"
    "jilin_v7_2_normalized.graphml"
)

out = Path("results/final_delivery/v7_2")
out.mkdir(parents=True, exist_ok=True)

ns = {"g": "http://graphml.graphdrawing.org/xmlns"}

def load_graph(path):
    root = ET.parse(path).getroot()

    keymap = {
        k.get("id"): k.get("attr.name", k.get("id"))
        for k in root.findall(".//g:key", ns)
    }

    graph = root.find("g:graph", ns)
    if graph is None:
        raise RuntimeError(f"缺少GraphML graph结构: {path}")

    nodes = {}
    for node in graph.findall("g:node", ns):
        info = {}
        for d in node.findall("g:data", ns):
            info[keymap.get(d.get("key"), d.get("key"))] = d.text or ""
        nodes[node.get("id")] = info

    edges = []
    for edge in graph.findall("g:edge", ns):
        item = {
            "source": edge.get("source"),
            "target": edge.get("target"),
            "data": {}
        }
        for d in edge.findall("g:data", ns):
            item["data"][keymap.get(d.get("key"), d.get("key"))] = d.text or ""
        edges.append(item)

    return nodes, edges

if not source.exists() or not target.exists():
    raise FileNotFoundError("V7.1或V7.2图谱文件不存在")

source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
nodes, edges = load_graph(target)
old_nodes, old_edges = load_graph(source)

node_ids = set(nodes)

# 检查无效关系
invalid_edges = [
    e for e in edges
    if e["source"] not in node_ids
    or e["target"] not in node_ids
]

# 检查重复关系
edge_pairs = [
    (e["source"], e["target"])
    for e in edges
]

duplicate_count = len(edge_pairs) - len(set(edge_pairs))

# 建立无向邻接表
adj = {n: set() for n in node_ids}

for e in edges:
    s, t = e["source"], e["target"]
    if s in node_ids and t in node_ids:
        adj[s].add(t)
        adj[t].add(s)

isolated = [n for n in node_ids if not adj[n]]

# 连通分量
visited = set()
components = []

for start in node_ids:
    if start in visited:
        continue

    queue = deque([start])
    visited.add(start)
    size = 0

    while queue:
        current = queue.popleft()
        size += 1

        for nxt in adj[current]:
            if nxt not in visited:
                visited.add(nxt)
                queue.append(nxt)

    components.append(size)

components.sort(reverse=True)

# 关系标签统计
relation_types = Counter()
unlabeled_edges = []
multilabel_edges = []

for e in edges:
    keywords = e["data"].get("keywords", "")
    labels = [
        x.strip() for x in keywords.split(",") if x.strip()
    ]

    if not labels:
        unlabeled_edges.append(e)
    elif len(labels) > 2:
        multilabel_edges.append({
            "source": e["source"],
            "target": e["target"],
            "keywords": keywords
        })

    for label in labels:
        relation_types[label] += 1

# 节点类型统计
entity_types = Counter(
    info.get("entity_type", "未标注")
    for info in nodes.values()
)

# V7.1与V7.2结构对照
node_changes = set(old_nodes) ^ set(nodes)

old_pairs = [
    (e["source"], e["target"]) for e in old_edges
]
new_pairs = [
    (e["source"], e["target"]) for e in edges
]

structural_comparison = {
    "node_count_before": len(old_nodes),
    "node_count_after": len(nodes),
    "edge_count_before": len(old_edges),
    "edge_count_after": len(edges),
    "node_id_changes": len(node_changes),
    "edge_count_change": len(edges) - len(old_edges)
}

# 验证V7.2关键修复
required = {
    ("吉林通志", "上諭"):
        ["CITES", "INVOLVES_WORK", "RECORDED_IN",
         "引用", "涉及作品", "记载于"],
    ("吉林通志", "東珠"):
        ["RECORDED_IN", "记载于"],
    ("貝勒", "納林布祿"):
        ["HOLDS_OFFICE", "担任职官"],
    ("貝勒", "錦台什"):
        ["HOLDS_OFFICE", "担任职官"],
    ("貝勒", "布揚古"):
        ["HOLDS_OFFICE", "担任职官"],
    ("防禦", "伊勒杭阿"):
        ["HOLDS_OFFICE", "担任职官"],
    ("布揚古", "西城"):
        ["LOCATED_IN", "位于"],
    ("正身旗丁", "雜項壯丁"):
        ["DIFFERENT_FROM", "不同于"]
}

repair_checks = []

for pair, expected in required.items():
    matches = [
        e for e in edges
        if (e["source"], e["target"]) == pair
    ]

    actual = []
    if len(matches) == 1:
        actual = [
            x.strip()
            for x in matches[0]["data"].get("keywords", "").split(",")
            if x.strip()
        ]

    repair_checks.append({
        "source": pair[0],
        "target": pair[1],
        "passed": len(matches) == 1
                   and actual == expected,
        "actual": actual
    })

result = {
    "project": "吉林通志 V7.2 全图质量验收",
    "nodes": len(nodes),
    "edges": len(edges),
    "invalid_edges": len(invalid_edges),
    "duplicate_edges": duplicate_count,
    "isolated_nodes": len(isolated),
    "connected_components": len(components),
    "largest_component": components[0] if components else 0,
    "unlabeled_edges": len(unlabeled_edges),
    "multilabel_edges_over_two_labels": len(multilabel_edges),
    "relation_type_count": len(relation_types),
    "relation_type_distribution": dict(relation_types.most_common()),
    "entity_type_distribution": dict(entity_types.most_common()),
    "repair_checks": repair_checks,
    "structural_comparison": structural_comparison,
    "v7_1_sha256_before": source_hash,
    "v7_1_unchanged": (
        hashlib.sha256(source.read_bytes()).hexdigest()
        == source_hash
    )
}

report = out / "jilin_v7_2_full_quality_report.json"

report.write_text(
    json.dumps(result, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print("=" * 65)
print("吉林通志 V7.2 全图质量验收")
print("=" * 65)

for key in [
    "nodes", "edges", "invalid_edges",
    "duplicate_edges", "isolated_nodes",
    "connected_components", "largest_component",
    "unlabeled_edges", "multilabel_edges_over_two_labels",
    "relation_type_count"
]:
    print(key, "：", result[key])

print("\n八条修复记录：")
for item in repair_checks:
    print(
        item["source"], "→", item["target"],
        "：", "通过" if item["passed"] else "失败"
    )

print("\n节点类型分布：")
for k, v in entity_types.most_common():
    print(k, "：", v)

print("\n关系类型前20：")
for k, v in relation_types.most_common(20):
    print(k, "：", v)

print("\nV7.1结构对照：")
for k, v in structural_comparison.items():
    print(k, "：", v)

passed = (
    not invalid_edges
    and duplicate_count == 0
    and not unlabeled_edges
    and all(x["passed"] for x in repair_checks)
    and not node_changes
    and len(old_edges) == len(edges)
    and result["v7_1_unchanged"]
)

print("\n原始V7.1未修改：", result["v7_1_unchanged"])
print("全图基础验收：", "通过" if passed else "未通过")
print("报告：", report)

print("=" * 65)
