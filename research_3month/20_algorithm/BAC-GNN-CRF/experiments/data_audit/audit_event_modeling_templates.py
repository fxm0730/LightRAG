from pathlib import Path
from openpyxl import load_workbook

schema = Path(
    "/mnt/d/xiangmu/东北民族古代方志知识图谱/"
    "5.Schema设计/V1.1修订版/"
    "东北多民族古代方志知识图谱_Schema设计_V1.1.xlsx"
)

output = Path(
    "experiments/data_audit/event_modeling_template_audit.md"
)

if not schema.exists():
    raise FileNotFoundError(schema)

wb = load_workbook(
    schema,
    read_only=True,
    data_only=True
)

targets = [
    "实体登记模板",
    "关系事实模板",
    "主张与观点模板",
    "证据与来源模板",
    "受控词表"
]

data = {}

for name in targets:
    if name not in wb.sheetnames:
        raise ValueError(f"缺少工作表：{name}")

    ws = wb[name]
    rows = list(ws.iter_rows(values_only=True))

    data[name] = [
        [str(v).strip() if v is not None else "" for v in row]
        for row in rows
    ]

wb.close()

lines = [
    "# Schema V1.1事件建模模板审计",
    "",
    "## 一、模板结构检查",
    ""
]

for name in targets:
    rows = data[name]

    lines += [
        f"### {name}",
        "",
        f"- 字段数量：{len(rows[0])}",
        f"- 当前模板数据行：{max(0, len(rows)-1)}",
        "",
        "| 序号 | 字段名称 |",
        "|---|---|"
    ]

    for i, field in enumerate(rows[0], 1):
        lines.append(f"| {i} | {field} |")

    lines.append("")

# 重点检查角色表达字段
relation_fields = data["关系事实模板"][0]
entity_fields = data["实体登记模板"][0]
claim_fields = data["主张与观点模板"][0]

role_keywords = [
    "角色", "进攻方", "被攻击方",
    "参战方", "参与者", "行动方",
    "participant_role", "event_role"
]

role_fields = [
    field for field in relation_fields + entity_fields + claim_fields
    if any(k.lower() in field.lower() for k in role_keywords)
]

lines += [
    "## 二、事件角色字段检查",
    "",
    f"- 检查字段总数：{len(relation_fields) + len(entity_fields) + len(claim_fields)}",
    f"- 直接匹配角色关键词的字段：{len(role_fields)}",
    ""
]

if role_fields:
    for field in role_fields:
        lines.append(f"- {field}")
else:
    lines.append("- 未发现直接匹配的事件角色字段。")

lines += [
    "",
    "## 三、关系事实模板能力",
    "",
    f"- 是否包含主体字段：{'是' if 'subject_id' in relation_fields else '否'}",
    f"- 是否包含关系谓词字段：{'是' if 'predicate' in relation_fields else '否'}",
    f"- 是否包含客体字段：{'是' if 'object_id' in relation_fields else '否'}",
    f"- 是否包含时间字段：{'是' if 'valid_time' in relation_fields else '否'}",
    f"- 是否包含空间字段：{'是' if 'spatial_scope' in relation_fields else '否'}",
    f"- 是否包含证据字段：{'是' if 'evidence_id' in relation_fields else '否'}",
    "",
    "## 四、受控词表",
    ""
]

for row in data["受控词表"]:
    lines.append("- " + " | ".join(row))

lines += [
    "",
    "## 五、待决策问题",
    "",
    "1. 是否需要在关系事实模板增加关系角色字段？",
    "2. 是否应将进攻方和被攻击方作为战争事件参与角色？",
    "3. 是否需要增加国家/政权参与历史事件的关系定义域？",
    "4. 是否需要单独记录战争事件的时间、地点和证据？",
    "5. 角色信息应该作为关系属性还是独立关系类型？",
    "",
    "本次仅检查模板，不修改Schema。",
    "不修改原始知识图谱和训练数据。"
]

output.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("===== 事件建模模板审计 =====")

for name in targets:
    print("\n" + name)
    print("字段:", data[name][0])

print("\n角色字段:", role_fields)
print("\n输出:", output)
print("原始Schema未修改")
print("训练数据未修改")
print("审计完成")
