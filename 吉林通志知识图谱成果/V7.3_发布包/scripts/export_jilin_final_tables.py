from pathlib import Path
import xml.etree.ElementTree as ET
import csv
import json
import shutil

source = Path(
    "results/final_delivery/v7_2/"
    "jilin_v7_2_normalized.graphml"
)

out = Path("results/final_delivery/v7_3")
out.mkdir(parents=True, exist_ok=True)

if not source.exists():
    raise FileNotFoundError(source)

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

entities = []
for node_id, info in nodes.items():
    entities.append({
        "实体ID": node_id,
        **info
    })

relations = []
for edge in graph.findall("g:edge", ns):
    s = edge.get("source")
    t = edge.get("target")
    relations.append({
        "起点ID": s,
        "起点名称": nodes.get(s, {}).get("entity_name", ""),
        "终点ID": t,
        "终点名称": nodes.get(t, {}).get("entity_name", ""),
        **read_data(edge)
    })

def export_csv(filename, rows):
    if not rows:
        return
    fields = list(dict.fromkeys(
        key for row in rows for key in row
    ))
    with (out / filename).open(
        "w", encoding="utf-8-sig", newline=""
    ) as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

export_csv("jilin_v73_entities_baseline.csv", entities)
export_csv("jilin_v73_relations_baseline.csv", relations)

summary = {
    "source_graph": str(source),
    "source_version": "V7.2",
    "entity_count": len(entities),
    "relation_count": len(relations),
    "entity_csv": "jilin_v73_entities_baseline.csv",
    "relation_csv": "jilin_v73_relations_baseline.csv",
    "note": "V7.2基准数据导出，尚非V7.3修订图谱",
    "original_graph_modified": False
}

(out / "jilin_v73_baseline_export_summary.json").write_text(
    json.dumps(summary, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print("=" * 55)
print("吉林通志核心数据导出完成")
print("实体数量：", len(entities))
print("关系数量：", len(relations))
print("实体表：", out / "jilin_v73_entities_baseline.csv")
print("关系表：", out / "jilin_v73_relations_baseline.csv")
print("统计文件：", out / "jilin_v73_baseline_export_summary.json")
print("原始V7.2图谱未修改")
print("=" * 55)
