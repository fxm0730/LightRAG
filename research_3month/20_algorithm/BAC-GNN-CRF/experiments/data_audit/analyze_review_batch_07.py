from pathlib import Path
import csv

source = Path(
    "experiments/data_audit/manual_review_batch_07.csv"
)

output = Path(
    "experiments/data_audit/manual_review_batch_07_analysis.csv"
)

judgments = {
    "R061": (
        "合理差异",
        "原文明确记载克用的随从包括薛铁山、贺回鹘等。两个集合分别抽取不同随从，均有文本依据。"
    ),
    "R062": (
        "合理差异",
        "原文记载齐国管仲、隰朋，两个集合分别抽取不同人物与齐的关联，属于不同事实。"
    ),
    "R063": (
        "合理差异",
        "原文明确列举詹事王昕、度支尚书陆操，两个职务关系均有文本依据。"
    ),
    "R064": (
        "合理差异",
        "洪曾任即丘长，后被太守张超请为功曹；张超的太守身份也有原文依据。"
    ),
    "R065": (
        "合理差异",
        "原文列举门下侍郎张居咏和右仆射张延翰，两个职务事实均有文本依据。"
    ),
    "R066": (
        "合理差异",
        "原文分别记载祖志庙号惠宗、考荣庙号庆宗，两个称号对应关系均有文本依据。"
    ),
    "R067": (
        "疑似标注错误",
        "凝举进士表达的是科举经历或身份，不能直接等同于担任进士这一职务。应核对任职关系的定义及实体类型。"
    ),
    "R068": (
        "疑似标注错误",
        "庚丁与帝庚丁是同一人物的简称与完整称谓；原文记载庚丁是帝廪辛之弟，A集合的兄关系存在方向或关系标签错误风险。"
    ),
    "R069": (
        "疑似标注错误",
        "原文记载帝外壬崩后，其弟河亶甲即位，是为帝河亶甲。河亶甲与帝河亶甲是同一人物的不同称谓，不应标记为兄弟关系。"
    ),
    "R070": (
        "合理差异",
        "周太史儋表明儋担任太史，A集合的任职关系有依据；B集合将儋与周建立隶属关系，需结合Schema确认该关系的适用范围。"
    )
}

with source.open(
    encoding="utf-8-sig",
    newline=""
) as f:
    rows = list(csv.DictReader(f))

expected = [
    f"R{i:03d}" for i in range(61, 71)
]

if len(rows) != 10:
    raise ValueError("第七批不是10条，停止处理")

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

print("===== 第七批初审分析完成 =====")
print("记录数量:", len(rows))
print("输出文件:", output)
print("前六批文件未修改")
print("第七批原始任务文件未修改")
print("原始数据未修改")
print("最终人工结论尚未确认")
