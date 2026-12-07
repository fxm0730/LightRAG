from pathlib import Path
import xml.etree.ElementTree as ET
import json
import hashlib
from collections import Counter

source = Path(
    "rag_storage_jilin_v6/jilin_tongzhi_v6/"
    "graph_chunk_entity_relation.graphml"
)

out = Path("results/final_delivery/v7")
out.mkdir(parents=True, exist_ok=True)

target = out / "jilin_v7_normalized.graphml"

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
    "RECORDED_IN": "记载于",

    # 新增14类
    "USES_OBJECT": "使用物品",
    "CITES": "引用",
    "FOLLOWS_INSTITUTION": "遵循制度",
    "INVOLVES_WORK": "涉及作品",
    "HAS_APPLICABLE_PLACE": "记载适用地域",
    "ETHNIC_ORIGIN_CLAIM": "族群源出",
    "EXCERPTED_IN": "摘录见于",
    "PRACTICES_CUSTOM": "实行习俗",
    "EDITION_OF": "版本属于",
    "MADE_OF": "由材料制成",
    "WORSHIPS": "祭祀对象",
    "HAS_SPOUSE": "配偶为",
    "HAS_SOURCE_REGION": "来源地域",
    "APPLIES_TO": "适用于"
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

nodes = root.findall(".//g:node", ns)
edges = root.findall(".//g:edge", ns)

changed = 0
unchanged = 0
unknown = Counter()
multi = 0
type_counts = Counter()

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

        en = [x for x in labels if x.isascii()]
        zh = [x for x in labels if not x.isascii()]

        # 仅处理明确的一对一关系
        if len(en) == 1 and len(zh) == 1:

            if en[0] not in canonical:
                unknown[en[0]] += 1
                continue

            expected = canonical[en[0]]
            type_counts[en[0]] += 1

            if zh[0] != expected:
                d.text = ",".join(
                    expected if x == zh[0] else x
                    for x in labels
                )
                changed += 1
            else:
                unchanged += 1

        else:
            multi += 1

# 写入独立V7文件
tree.write(
    target,
    encoding="utf-8",
    xml_declaration=True
)

# 重新读取，检查结构
check_root = ET.parse(target).getroot()

check_nodes = check_root.findall(".//g:node", ns)
check_edges = check_root.findall(".//g:edge", ns)

result = {
    "project": "吉林通志 V7",
    "source": str(source),
    "output": str(target),
    "canonical_types": len(canonical),
    "original_nodes": len(nodes),
    "output_nodes": len(check_nodes),
    "original_edges": len(edges),
    "output_edges": len(check_edges),
    "changed_labels": changed,
    "unchanged_labels": unchanged,
    "multi_label_records": multi,
    "unknown_types": dict(unknown),
    "relation_type_counts": dict(type_counts),
    "original_unchanged": (
        hashlib.sha256(source.read_bytes()).hexdigest()
        == original_hash
    )
}

report = out / "jilin_v7_build_report.json"

report.write_text(
    json.dumps(result, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print("=" * 65)
print("吉林通志 V7 规范化图谱构建")
print("=" * 65)

print("规范关系类型：", len(canonical))
print("原始实体节点：", len(nodes))
print("V7实体节点：", len(check_nodes))
print("原始关系边：", len(edges))
print("V7关系边：", len(check_edges))
print("修改标签：", changed)
print("原本规范：", unchanged)
print("保留多标签记录：", multi)
print("未识别关系：", sum(unknown.values()))
print("原始图谱未修改：", result["original_unchanged"])

print("\nV7图谱：", target)
print("构建报告：", report)

if (
    len(nodes) == len(check_nodes)
    and len(edges) == len(check_edges)
    and result["original_unchanged"]
):
    print("\n结构验收：通过")
else:
    print("\n结构验收：失败")

print("=" * 65)
