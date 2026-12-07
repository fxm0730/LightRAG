from pathlib import Path
import csv

source = Path(
    "experiments/data_audit/manual_review_batch_09.csv"
)

output = Path(
    "experiments/data_audit/manual_review_batch_09_analysis.csv"
)

judgments = {
    "R081": (
        "合理差异",
        "原文记载昪任中书令、景通任司徒同平章事，并明确说明景通为昪之子。两个集合分别抽取不同事实。"
    ),
    "R082": (
        "合理差异",
        "原文记载习以太子太师致仕后归昭庆，令谦任赵州刺史。两个集合抽取的是不同人物及不同事实。"
    ),
    "R083": (
        "合理差异",
        "原文记载常任太保、沧州刺史并获谥忠武，也记载金祚字神敬、安定人。各项事实均有文本依据。"
    ),
    "R084": (
        "合理差异",
        "原文列举多位官员的职务调整，华歆、曹休、曹真、王朗、陈群、司马宣王及锺繇的职务均有对应依据。"
    ),
    "R085": (
        "合理差异",
        "原文记载全忠被授检校司徒、同中书门下平章事，两项均有文本依据，属于同一人物的不同职务或官职称号。"
    ),
    "R086": (
        "疑似标注错误",
        "皞举进士属于科举经历，不宜直接标记为任职关系。补阙、拾遗、翰林学士等需要结合职务定义核验。"
    ),
    "R087": (
        "合理差异",
        "王景仁原任宁国军节度使，随后被任命为北面行营招讨使，两个任职关系均有明确文本依据。"
    ),
    "R088": (
        "合理差异",
        "原文列举袁术的将领桥蕤、李丰、梁纲、乐就，桥蕤与李丰均有隶属于术的文本依据。"
    ),
    "R089": (
        "疑似标注错误",
        "原文明确记载齐、韩、魏、赵、宋、中山五国共同攻秦。A集合部分作战关系的主体与客体方向可能颠倒，应核对关系方向及原始标注。"
    ),
    "R090": (
        "无法判断",
        "原文将蒯通与主父偃并列于齐相关语境，但仅凭该句不能充分确定两人均与齐存在隶属关系，需要结合上下文核验。"
    )
}

with source.open(
    encoding="utf-8-sig",
    newline=""
) as f:
    rows = list(csv.DictReader(f))

expected = [
    f"R{i:03d}" for i in range(81, 91)
]

if len(rows) != 10:
    raise ValueError("第九批不是10条，停止处理")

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

print("===== 第九批初审分析完成 =====")
print("记录数量:", len(rows))
print("输出文件:", output)
print("前八批文件未修改")
print("第九批原始任务文件未修改")
print("原始数据未修改")
print("最终人工结论尚未确认")
