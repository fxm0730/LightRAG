from pathlib import Path
import csv

source = Path(
    "experiments/data_audit/manual_review_batch_06.csv"
)

output = Path(
    "experiments/data_audit/manual_review_batch_06_analysis.csv"
)

judgments = {
    "R051": (
        "合理差异",
        "原文明确记载吴峦为郓州卢县人。卢县是更具体的籍贯地点，郓州是上级行政区域，两种表达可以同时成立。"
    ),
    "R052": (
        "无法判断",
        "克用被拜为河东节度使并封陇西郡王，前者属于官职，后者属于爵号。两个事实均有原文依据，但升迁关系是否适用于封爵需要核对Schema。"
    ),
    "R053": (
        "疑似标注错误",
        "原文为任圜判三司，用崧为盐铁判官。任圜是人物名称，B集合可能将任圜判三司错误识别为崧的任职关系。"
    ),
    "R054": (
        "疑似标注错误",
        "原文明确记载齐、韩、魏、赵、宋、中山等共同攻秦。部分三元组将秦标为作战主体，疑似存在关系方向不一致，需要对照作战关系Schema及原始标注核验。"
    ),
    "R055": (
        "合理差异",
        "原文记载芝迁散骑常侍、长水校尉。两个集合抽取不同官职事实，均有文本依据，应保留多事实抽取的可能性。"
    ),
    "R056": (
        "无法判断",
        "原文记载本号朱邪、后世别自号曰沙陀，并以朱邪为姓。涉及族称、名称及姓氏关系，需要核对同名于关系的定义和方向。"
    ),
    "R057": (
        "疑似标注错误",
        "出于西突厥表达来源或族源，不足以证明出生地为西突厥；庄宗与朱邪的名称及身份对应关系也需要核对实体规范化。"
    ),
    "R058": (
        "合理差异",
        "原文列举沛国多个县，洨属于其中之一。A、B集合抽取不同县的属于关系，不构成直接冲突。"
    ),
    "R059": (
        "无法判断",
        "原文记载帝乙之子辛即位后为帝辛，天下称之为纣。辛、帝辛、纣涉及简称和称号规范化，需要核对同名关系及方向约定。"
    ),
    "R060": (
        "疑似标注错误",
        "原文明确区分祖羲、父道昭和郑述祖本人。羲任魏中书令，不能将其任职关系错误赋予郑述祖。"
    )
}

with source.open(
    encoding="utf-8-sig",
    newline=""
) as f:
    rows = list(csv.DictReader(f))

expected = [
    f"R{i:03d}" for i in range(51, 61)
]

if len(rows) != 10:
    raise ValueError("第六批不是10条，停止处理")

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

print("===== 第六批初审分析完成 =====")
print("记录数量:", len(rows))
print("输出文件:", output)
print("前五批文件未修改")
print("第六批原始任务文件未修改")
print("原始数据未修改")
print("最终人工结论尚未确认")
