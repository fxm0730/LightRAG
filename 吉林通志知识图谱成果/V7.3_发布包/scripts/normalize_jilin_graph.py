from pathlib import Path
import xml.etree.ElementTree as ET
import json
import hashlib
from collections import Counter

source = Path(
    "rag_storage_jilin_v6/jilin_tongzhi_v6/"
    "graph_chunk_entity_relation.graphml"
)

out = Path("results/final_delivery/normalized_graph")
out.mkdir(parents=True, exist_ok=True)

target = out / "jilin_v6_normalized.graphml"

# 以英文关系类型为依据，统一中文标签
canonical = {
    "ADMINISTRATIVELY_WITHIN": "行政隶属",
    "AFFILIATED_WITH": "组织隶属",
    "APPLIES_DURING": "适用时期",
    "ASSOCIATED_WITH_CALENDAR": "关联节令",
    "CONCERNS_GROUP": "记载涉及人群",
    "CREATES_WORK": "编撰或创作",
    "CUSTOM_PRACTICED_IN": "习俗适用地域",
    "DESCRIBES": "记述对象",
    "DISTRIBUTED_IN": "分布于",
    "FROM_DOCUMENT": "出自文献",
    "HAS_APPLICABLE_TIME": "记载适用时间",
    "HAS_COMPONENT_ACTIVITY": "包含环节",
    "HAS_ETHNIC_AFFILIATION": "族群归属",
    "HAS_NATIVE_PLACE": "籍贯为",
    "HAS_PARENT": "父母为",
    "HOLDS_OFFICE": "担任职官",
    "LOCATED_IN": "位于",
    "OCCURS_AT": "发生地点",
    "OCCURS_DURING": "发生时间",
    "PARTICIPATES_IN": "参与",
    "PRODUCES": "出产",
    "RECORDED_IN": "记载于"
}

if not source.exists():
    raise FileNotFoundError(source)

original_hash = hashlib.sha256(
    source.read_bytes()
).hexdigest()

ns = {"g": "http://graphml.graphdrawing.org/xmlns"}

tree = ET.parse(source)
root = tree.getroot()

keymap = {
    k.get("id"): k.get("attr.name", k.get("id"))
    for k in root.findall(".//g:key", ns)
}

edges = root.findall(".//g:edge", ns)
nodes = root.findall(".//g:node", ns)

changed = 0
unchanged = 0
skipped = 0
before = Counter()
after = Counter()

for edge in edges:
    for d in edge.findall("g:data", ns):
        field = keymap.get(d.get("key"), d.get("key"))

        if field != "keywords":
            continue

        labels = [
            x.strip()
            for x in (d.text or "").split(",")
            if x.strip()
        ]

        english = [x for x in labels if x.isascii()]
        chinese = [x for x in labels if not x.isascii()]

        if len(english) == 1 and len(chinese) == 1:
            en = english[0]
            zh = chinese[0]

            if en in canonical:
                before[zh] += 1
                new_zh = canonical[en]
                after[new_zh] += 1

                if zh != new_zh:
                    d.text = ",".join(
                        new_zh if x == zh else x
                        for x in labels
                    )
                    changed += 1
                else:
                    unchanged += 1
            else:
                skipped += 1
        elif english or chinese:
            skipped += 1

# 保存独立副本
tree.write(
    target,
    encoding="utf-8",
    xml_declaration=True
)

# 重新读取副本验证
check_root = ET.parse(target).getroot()

check_nodes = check_root.findall(".//g:node", ns)
check_edges = check_root.findall(".//g:edge", ns)

result = {
    "source": str(source),
    "normalized_graph": str(target),
    "original_nodes": len(nodes),
    "normalized_nodes": len(check_nodes),
    "original_edges": len(edges),
    "normalized_edges": len(check_edges),
    "changed_labels": changed,
    "unchanged_labels": unchanged,
    "skipped_records": skipped,
    "canonical_relation_types": len(canonical),
    "original_sha256": original_hash,
    "original_unchanged": (
        hashlib.sha256(source.read_bytes()).hexdigest()
        == original_hash
    )
}

report = out / "normalization_report.json"

report.write_text(
    json.dumps(result, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print("=" * 65)
print("吉林通志 V6 关系类型规范化")
print("=" * 65)
print("原始节点：", len(nodes))
print("规范化节点：", len(check_nodes))
print("原始关系：", len(edges))
print("规范化关系：", len(check_edges))
print("修改标签数量：", changed)
print("原本已经规范的标签：", unchanged)
print("跳过的记录：", skipped)
print("规范关系类型：", len(canonical))
print("原始文件未修改：", result["original_unchanged"])

print("\n规范化图谱：", target)
print("验收报告：", report)

if (
    len(nodes) == len(check_nodes)
    and len(edges) == len(check_edges)
    and result["original_unchanged"]
):
    print("\n结果：结构验收通过")
else:
    print("\n结果：验收未通过，请检查")

print("=" * 65)
