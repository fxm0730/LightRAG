from pathlib import Path
from collections import Counter
import csv
import ast
import re

base = Path("experiments/data_audit")

source = base / "manual_review_highrisk_assistant_review.csv"
output = base / "employment_relation_review_25.csv"
report = base / "employment_relation_review_25_report.md"

if not source.exists():
    raise FileNotFoundError(source)

# key = 复核编号、数据集合、主体、关系、客体
decisions = {}

def add(rid, side, subject, obj, category,
        conclusion, reason, suggestion,
        corrected="", schema="待Schema核验"):
    key = (rid, side, subject, "任职", obj)

    if key in decisions:
        raise ValueError(f"重复配置: {key}")

    decisions[key] = {
        "问题分类": category,
        "初步审查意见": conclusion,
        "原文核验依据": reason,
        "建议处理": suggestion,
        "建议修正三元组": corrected,
        "Schema兼容性": schema
    }

keep_reason = "原文直接支持人物担任该职官，建议保留。"
keep_action = "保留原始三元组；后续规范职官实体和关系类型。"

# R021
add("R021", "A集合三元组", "维翰", "枢密使",
    "原文支持",
    "建议保留",
    "原文：及维翰为枢密使。",
    keep_action,
    "（维翰，任职，枢密使）")

add("R021", "B集合三元组", "李彦韬", "内客省使",
    "原文支持",
    "建议保留",
    "原文：内客省使李彦韬。",
    keep_action,
    "（李彦韬，任职，内客省使）")

add("R021", "B集合三元组", "维翰", "奏置学士",
    "行为误标为任职",
    "疑似错误",
    "复奏置学士表示奏请设置学士，并不表示维翰担任奏置学士这一职务。",
    "删除错误任职三元组；如研究需要，另行考虑奏请或设立事件关系。",
    "")

# R024 / R086：皞
for rid, side, obj in [
    ("R024", "A集合三元组", "校书郎"),
    ("R086", "A集合三元组", "拾遗"),
    ("R086", "A集合三元组", "翰林学士"),
    ("R024", "B集合三元组", "补阙"),
    ("R086", "B集合三元组", "补阙")
]:
    add(rid, side, "皞", obj,
        "原文支持",
        "建议保留",
        "原文：拜校书郎、拾遗、补阙。事梁为翰林学士、中书舍人。",
        keep_action,
        f"（皞，任职，{obj}）")

for rid, side in [
    ("R024", "B集合三元组"),
    ("R086", "B集合三元组")
]:
    add(rid, side, "皞", "进士",
        "科举经历误标为任职",
        "建议修正",
        "原文：唐光化中举进士。举进士属于科举经历，不是担任职官。",
        "删除错误任职关系；科举经历是否单独建模由Schema评审决定。",
        "")

# R036
add("R036", "B集合三元组", "济", "骠骑将军",
    "原文支持",
    "建议保留",
    "原文：骠骑将军济族子也。骠骑将军修饰济。",
    keep_action,
    "（济，任职，骠骑将军）")

# R039
add("R039", "A集合三元组", "阎圃", "功曹",
    "原文支持",
    "建议保留",
    "原文：鲁功曹巴西阎圃。功曹为阎圃的职务。",
    keep_action,
    "（阎圃，任职，功曹）")

# R041
add("R041", "B集合三元组", "李存儒", "刺史",
    "原文支持",
    "建议保留",
    "原文：执其刺史李存儒。刺史为李存儒的职官。",
    keep_action,
    "（李存儒，任职，刺史）")

# R045
add("R045", "B集合三元组", "孙瑞", "尚书仆射士",
    "人物实体边界错误",
    "建议修正",
    "原文：尚书仆射士孙瑞。士孙是复姓，孙瑞不是完整人物名称。",
    "重新切分人物和职官实体。",
    "（士孙瑞，任职，尚书仆射）")

# R048
add("R048", "A集合三元组", "瓒", "奋武将军",
    "原文支持",
    "建议保留",
    "原文：瓒奋武将军，封蓟侯。",
    keep_action,
    "（瓒，任职，奋武将军）")

add("R048", "A集合三元组", "虞", "司马",
    "职官名称截断",
    "建议修正",
    "原文：迁虞大司马。现有客体司马缺少大字。",
    "补全职官名称并核验实体规范名称。",
    "（虞，大司马，职官）")

# R053
add("R053", "A集合三元组", "崧", "盐铁判官",
    "原文支持",
    "建议保留",
    "原文：用崧为盐铁判官。",
    keep_action,
    "（崧，任职，盐铁判官）")

add("R053", "B集合三元组", "崧", "圜判三司",
    "跨实体边界错误",
    "疑似错误",
    "原文：任圜判三司，用崧为盐铁判官。任圜是人物名称，不能将圜判三司整体标为崧的职务。",
    "删除错误三元组；另行核验任圜与判三司的语义。",
    "")

# R089
add("R089", "B集合三元组", "楼缓", "丞相",
    "原文支持",
    "建议保留",
    "原文：楼缓为丞相。",
    keep_action,
    "（楼缓，任职，丞相）")

# R060
add("R060", "A集合三元组", "羲", "魏中书令",
    "原文支持",
    "建议保留",
    "原文：祖羲，魏中书令。官职属于祖羲。",
    keep_action,
    "（羲，任职，魏中书令）")

add("R060", "A集合三元组", "道昭", "魏秘书监",
    "原文支持",
    "建议保留",
    "原文：父道昭，魏秘书监。官职属于道昭。",
    keep_action,
    "（道昭，任职，魏秘书监）")

add("R060", "B集合三元组", "郑述祖", "魏中书令",
    "跨句主体归属错误",
    "疑似错误",
    "魏中书令对应祖羲，而非郑述祖。",
    "删除错误三元组，保留祖羲的正确任职关系。",
    "")

# R067
add("R067", "A集合三元组", "贺瑰", "梁义成军节度使",
    "原文支持",
    "建议保留",
    "原文：梁义成军节度使贺瑰辟为从事。该职衔修饰贺瑰。",
    keep_action,
    "（贺瑰，任职，梁义成军节度使）")

add("R067", "B集合三元组", "凝", "进士",
    "科举经历误标为任职",
    "建议修正",
    "原文：而凝幼聪敏……举进士。举进士属于科举经历。",
    "删除错误任职关系；是否建立科举经历关系另行评审。",
    "")

# R080
add("R080", "A集合三元组", "张耳", "相",
    "职官名称不完整",
    "待进一步核验",
    "原文：赵相张耳素贤。相表示张耳的职官身份，但当前客体缺少赵这一限定。",
    "核对是否规范为赵相；不得擅自补写未经确认的职官名称。",
    "（张耳，任职，赵相）")

# 读取已有审查成果
with source.open(encoding="utf-8-sig", newline="") as f:
    source_rows = list(csv.DictReader(f))

group_text = {
    row["审查组编号"]: row["原文"]
    for row in source_rows
}

pattern = re.compile(
    r'(?P<rid>R\d{3}):\s*(?P<triples>\[[\s\S]*?\])(?=\s*\|\||$)'
)

result = []
seen = set()

for group in source_rows:
    group_id = group["审查组编号"]

    for side in ["A集合三元组", "B集合三元组"]:
        value = group[side] or ""

        for match in pattern.finditer(value):
            rid = match.group("rid")
            triples = ast.literal_eval(match.group("triples"))

            for triple in triples:
                if triple[1] != "任职":
                    continue

                key = (rid, side, *triple)

                if key not in decisions:
                    raise ValueError(f"缺少人工初审配置: {key}")

                if key in seen:
                    raise ValueError(f"发现重复来源记录: {key}")

                seen.add(key)

                decision = decisions[key]

                result.append({
                    "复核编号": rid,
                    "审查组": group_id,
                    "数据集合": side,
                    "原文": group_text[group_id],
                    "原始主体": triple[0],
                    "原始关系": triple[1],
                    "原始客体": triple[2],
                    **decision,
                    "最终人工核验结论": "待人工确认",
                    "是否修改原始数据": "否"
                })

if len(result) != 25 or len(seen) != 25:
    raise ValueError(
        f"任职关系数量异常：实际{len(result)}条"
    )

if len(decisions) != 25:
    raise ValueError(
        f"判定配置数量异常：{len(decisions)}条"
    )

fields = list(result[0].keys())

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(result)

categories = Counter(r["问题分类"] for r in result)
opinions = Counter(r["初步审查意见"] for r in result)

lines = [
    "# 任职关系25条专项审查报告",
    "",
    "## 一、审查范围",
    "",
    "- 原始任职三元组：25条",
    "- 来源：19组高风险审查记录",
    "- 本次仅形成初步审查意见，不修改训练数据。",
    "",
    "## 二、问题分类",
    ""
]

for key, value in categories.items():
    lines.append(f"- {key}：{value}条")

lines += ["", "## 三、初步审查意见", ""]

for key, value in opinions.items():
    lines.append(f"- {key}：{value}条")

lines += [
    "",
    "## 四、重点问题",
    "",
    "- 进士属于科举经历，不直接等同职官。",
    "- 士孙瑞存在人物实体边界问题。",
    "- 任圜判三司存在跨实体边界问题。",
    "- 郑述祖被错误赋予祖羲的官职。",
    "- 大司马和赵相需要检查职官完整性。",
    "- 当前Schema V1.1的任职于关系定义域和值域为人物到组织机构，不能直接覆盖人物到职官的关系。",
    "",
    "## 五、质量与安全",
    "",
    "- 25条记录逐条对应原始编号和数据集合。",
    "- 重复记录保留，不擅自删除。",
    "- 最终人工核验结论全部待确认。",
    "- 未修改原始抽样文件。",
    "- 未修改Schema。",
    "- 未修改训练数据。",
    "",
    "## 六、输出文件",
    "",
    f"- {output.name}",
    f"- {report.name}"
]

report.write_text("\n".join(lines) + "\n", encoding="utf-8")

print("===== 任职关系25条专项审查完成 =====")
print("实际记录:", len(result))
print("判定配置:", len(decisions))

print("\n问题分类:")
for key, value in categories.items():
    print(key, value)

print("\n初步意见:")
for key, value in opinions.items():
    print(key, value)

print("\n输出文件:")
print(output)
print(report)

print("\n最终人工核验: 全部待确认")
print("原始数据: 未修改")
print("Schema: 未修改")
print("训练数据: 未修改")
print("验收: 通过")
