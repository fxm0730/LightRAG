from pathlib import Path
import csv

source = Path(
    "experiments/data_audit/manual_review_batch_08.csv"
)

output = Path(
    "experiments/data_audit/manual_review_batch_08_analysis.csv"
)

judgments = {
    "R071": (
        "合理差异",
        "原文记载希萼与希崇为兄弟。A集合以希崇为主体标注兄关系，B集合以希萼为主体标注弟关系，语义可能一致，需保持关系方向规范统一。"
    ),
    "R072": (
        "合理差异",
        "原文明确记载张邈的弟弟为超。A集合标注张邈的弟关系，B集合标注超的兄关系，属于同一亲属事实的不同方向表达。"
    ),
    "R073": (
        "合理差异",
        "原文记载吕布为卓将，并记载王允任司徒。两个集合分别抽取不同人物的事实，均有文本依据。"
    ),
    "R074": (
        "合理差异",
        "原文记载恭被封为平郭侯，并追赠康为大司马。两个集合分别抽取不同人物的爵号和追赠官职事实。"
    ),
    "R075": (
        "合理差异",
        "尚、熙、速仆丸奔辽东与公孙康任辽东太守均有原文依据，属于不同人物的行动和职务事实。"
    ),
    "R076": (
        "合理差异",
        "原文记载帝颛顼生穷蝉，也记载高辛是帝喾。两个集合抽取的是不同事实，均有文本依据。"
    ),
    "R077": (
        "无法判断",
        "薛志勤任潞州守将有明确依据。李罕之据潞州表示占据或控制该地，是否符合管理关系的定义，需要对照Schema核验。"
    ),
    "R078": (
        "无法判断",
        "亚父者，范增也，明确说明亚父与范增指向同一人物。两个集合的同名于关系方向相反，需要核对关系方向及实体规范化规则。"
    ),
    "R079": (
        "无法判断",
        "原文记载追尊古公为太王、公季为王季。两组称谓具有明确对应依据，但同名于关系是否适合表达追尊称号，需要核对Schema。"
    ),
    "R080": (
        "疑似标注错误",
        "布为九江王、当阳君黥布等表达涉及姓名、简称和封号。封号不应未经定义直接作为同名实体，需核对实体规范化及关系类型。"
    )
}

with source.open(
    encoding="utf-8-sig",
    newline=""
) as f:
    rows = list(csv.DictReader(f))

expected = [
    f"R{i:03d}" for i in range(71, 81)
]

if len(rows) != 10:
    raise ValueError("第八批不是10条，停止处理")

if [r["复核编号"] for r in rows] != expected:
    raise ValueError("复核编号异常，停止处理")

for row in rows:
    result, reason = judgments[row["复核编号"]]

    row["初审建议"] = result
    row["初审依据"] = reason
    row["最终人工核验结论"] = "待人工确认"
    row["最终核验备注"] = ""

with output.open(
    "w",
    encoding="utf-8-sig",
    newline=""
) as f:
    writer = csv.DictWriter(
        f,
        fieldnames=rows[0].keys()
    )
    writer.writeheader()
    writer.writerows(rows)

print("===== 第八批初审分析完成 =====")
print("记录数量:", len(rows))
print("输出文件:", output)
print("前七批文件未修改")
print("第八批原始任务文件未修改")
print("原始数据未修改")
print("最终人工结论尚未确认")
