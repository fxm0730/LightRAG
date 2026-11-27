from pathlib import Path
import xml.etree.ElementTree as ET
from collections import Counter, deque, defaultdict
import csv
import json

source = Path(
    "results/final_delivery/v7_2/"
    "jilin_v7_2_normalized.graphml"
)

out = Path("results/final_delivery/v7_3")
out.mkdir(parents=True, exist_ok=True)

ns = {"g": "http://graphml.graphdrawing.org/xmlns"}

root = ET.parse(source).getroot()
graph = root.find("g:graph", ns)

keymap = {
    k.get("id"): k.get("attr.name", k.get("id"))
    for k in root.findall("g:key", ns)
}

def read_data(element):
    result = {}
    for d in element.findall("g:data", ns):
        result[keymap.get(d.get("key"), d.get("key"))] = d.text or ""
    return result

nodes = {}
for node in graph.findall("g:node", ns):
    nodes[node.get("id")] = read_data(node)

edges = []
for edge in graph.findall("g:edge", ns):
    edges.append({
        "source": edge.get("source"),
        "target": edge.get("target"),
        **read_data(edge)
    })

# 1. 孤立实体
adj = {n: set() for n in nodes}

for e in edges:
    s, t = e["source"], e["target"]
    if s in adj and t in adj:
        adj[s].add(t)
        adj[t].add(s)

isolated = []

for node_id, info in nodes.items():
    if not adj[node_id]:
        isolated.append({
            "实体ID": node_id,
            "实体类型": info.get("entity_type", ""),
            "实体描述": info.get("description", ""),
            "来源文件": info.get("file_path", ""),
            "来源片段": info.get("source_id", ""),
            "人工审核": ""
        })

# 2. 连通分量
visited = set()
components = []
component_members = []

for start in nodes:
    if start in visited:
        continue

    queue = deque([start])
    visited.add(start)
    members = []

    while queue:
        current = queue.popleft()
        members.append(current)

        for nxt in adj[current]:
            if nxt not in visited:
                visited.add(nxt)
                queue.append(nxt)

    components.append(len(members))
    component_members.append(members)

components.sort(reverse=True)

component_rows = []

for i, members in enumerate(component_members):
    component_rows.append({
        "分量编号": i + 1,
        "实体数量": len(members),
        "实体示例": "；".join(members[:15]),
        "是否孤立": "是" if len(members) == 1 else "否"
    })

# 3. 实体类型规范化候选
type_groups = defaultdict(Counter)

type_mapping = {
    "職官": "职官",
    "官职": "职官",
    "地點": "地点",
    "時間": "时间",
    "歷史事件": "历史事件",
    "文獻與作品": "文献与作品",
    "節令": "节令",
    "組織機構": "组织机构",
    "文化習俗": "文化习俗",
    "物質對象": "物质对象",
    "社會群體": "社会群体"
}

for node_id, info in nodes.items():
    original = info.get("entity_type", "未标注")
    suggested = type_mapping.get(original, original)

    type_groups[suggested][original] += 1

type_rows = []

for canonical, variants in sorted(type_groups.items()):
    for original, count in variants.items():
        type_rows.append({
            "建议规范类型": canonical,
            "原始类型": original,
            "实体数量": count,
            "人工确认": ""
        })

# 4. 中英文关系标签数量不匹配
mismatch = []
multi = []

for e in edges:
    labels = [
        x.strip()
        for x in e.get("keywords", "").split(",")
        if x.strip()
    ]

    en = [x for x in labels if x.isascii()]
    zh = [x for x in labels if not x.isascii()]

    if len(en) != len(zh):
        mismatch.append({
            "起点": e["source"],
            "终点": e["target"],
            "英文标签": "；".join(en),
            "中文标签": "；".join(zh),
            "英文数量": len(en),
            "中文数量": len(zh),
            "关系描述": e.get("description", ""),
            "来源文件": e.get("file_path", ""),
            "人工审核": ""
        })

    if len(labels) > 2:
        multi.append({
            "起点": e["source"],
            "终点": e["target"],
            "英文标签": "；".join(en),
            "中文标签": "；".join(zh),
            "关系描述": e.get("description", ""),
            "来源文件": e.get("file_path", ""),
            "人工审核": ""
        })

def write_csv(name, rows):
    path = out / name

    if rows:
        fields = list(rows[0].keys())
    else:
        fields = ["检查结果"]

    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    return str(path)

files = {
    "isolated_entities": write_csv(
        "jilin_v73_isolated_entities.csv", isolated
    ),
    "components": write_csv(
        "jilin_v73_component_distribution.csv", component_rows
    ),
    "entity_types": write_csv(
        "jilin_v73_entity_type_candidates.csv", type_rows
    ),
    "relation_mismatch": write_csv(
        "jilin_v73_relation_label_mismatch.csv", mismatch
    ),
    "multilabel": write_csv(
        "jilin_v73_multilabel_review.csv", multi
    )
}

summary = {
    "nodes": len(nodes),
    "edges": len(edges),
    "isolated_entities": len(isolated),
    "connected_components": len(components),
    "largest_component": max(components, default=0),
    "component_size_distribution": dict(Counter(components)),
    "entity_type_count": len(type_groups),
    "original_entity_type_count": len(set(
        info.get("entity_type", "未标注")
        for info in nodes.values()
    )),
    "relation_label_mismatches": len(mismatch),
    "multilabel_edges_over_two_labels": len(multi),
    "output_files": files,
    "graph_modified": False
}

(out / "jilin_v73_quality_summary.json").write_text(
    json.dumps(summary, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print("=" * 65)
print("吉林通志 V7.3 数据质量调查")
print("=" * 65)
print("实体节点：", len(nodes))
print("关系边：", len(edges))
print("孤立实体：", len(isolated))
print("连通分量：", len(components))
print("最大连通分量：", max(components, default=0))
print("实体类型规范化候选：", len(type_rows))
print("原始实体类型数量：", summary["original_entity_type_count"])
print("中英文标签数量不匹配：", len(mismatch))
print("多标签关系：", len(multi))

print("\n前20个最大连通分量：")
for i, size in enumerate(components[:20], 1):
    print(i, "：", size)

print("\n输出文件：")
for name, path in files.items():
    print(name, "：", path)

print("\n汇总报告：",
      out / "jilin_v73_quality_summary.json")

print("\n本次仅生成审查报告，没有修改V7.2图谱。")
print("=" * 65)
