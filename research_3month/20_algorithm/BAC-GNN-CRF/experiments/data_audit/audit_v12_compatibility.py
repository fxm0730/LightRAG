from pathlib import Path
from openpyxl import load_workbook

schema = Path(
    "/mnt/d/xiangmu/东北民族古代方志知识图谱/"
    "5.Schema设计/V1.1修订版/"
    "东北多民族古代方志知识图谱_Schema设计_V1.1.xlsx"
)

out = Path("experiments/data_audit")
report = out / "v12_compatibility_audit.md"

wb = load_workbook(
    schema,
    read_only=True,
    data_only=True
)

def read_sheet(name):
    ws = wb[name]
    rows = list(ws.iter_rows(values_only=True))
    headers = [
        str(v).strip() if v is not None else ""
        for v in rows[0]
    ]
    return [
        dict(zip(headers, row))
        for row in rows[1:]
        if any(v is not None for v in row)
    ]

relations = read_sheet("关系类型")
rules = read_sheet("校验规则")
templates = read_sheet("关系事实模板")

lines = ["# V1.2兼容性审计", ""]

lines += ["## 一、参与关系原始定义", ""]

matched = [
    r for r in relations
    if str(r.get("关系名称中文", "")).strip() == "参与"
]

if not matched:
    raise ValueError("没有找到参与关系")

for item in matched:
    for key, value in item.items():
        lines.append(f"- {key}: {value}")

lines += ["", "## 二、V04及相关校验规则", ""]

for item in rules:
    content = " ".join(
        str(v) for v in item.values() if v is not None
    )

    if any(k in content.lower() for k in [
        "v04", "定义域", "值域",
        "主体类型", "客体类型",
        "关系端点", "类型匹配"
    ]):
        lines.append(f"### {item.get('规则编号', '未编号')}")
        for key, value in item.items():
            lines.append(f"- {key}: {value}")
        lines.append("")

lines += ["## 三、关系事实模板", ""]

for item in templates:
    for key, value in item.items():
        lines.append(f"- {key}: {value}")

lines += [
    "",
    "## 四、待解决问题",
    "",
    "1. 参与关系是否允许政权/政治实体作为主体？",
    "2. 参与关系是否允许组织/机构作为主体？",
    "3. V04是否需要同步更新？",
    "4. 事件角色字段是否需要加入模板？",
    "5. 角色字段是否需要独立受控词表？",
    "6. 原有关系记录是否保持兼容？",
    "",
    "## 五、审计边界",
    "",
    "本次只读检查。",
    "不修改V1.1。",
    "不生成正式V1.2。",
    "不修改训练数据。"
]

wb.close()

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("参与关系定义:", len(matched))
print("关系规则总数:", len(rules))
print("输出:", report)
print("V1.1未修改")
print("训练数据未修改")
print("审计完成")
