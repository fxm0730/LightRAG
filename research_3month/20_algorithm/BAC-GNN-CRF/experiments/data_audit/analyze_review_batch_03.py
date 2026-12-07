from pathlib import Path
import csv

source = Path(
    "experiments/data_audit/manual_review_batch_03.csv"
)

output = Path(
    "experiments/data_audit/manual_review_batch_03_analysis.csv"
)

judgments = {
    "R021": (
        "疑似标注错误",
        "维翰担任枢密使有依据，但复奏置学士表示奏请设置学士，不能据此认定维翰任职学士。"
    ),
    "R022": (
        "疑似标注错误",
        "伊尹作伊训、徂后均有原文依据，但帝太甲与成汤是世系关系，不是同名关系。"
    ),
    "R023": (
        "合理差异",
        "允担任给事中和六军判官均有原文依据。隶属于重美的关系仍需结合关系定义核验。"
    ),
    "R024": (
        "疑似标注错误",
        "校书郎、拾遗、补阙属于职务或官职，进士属于科举身份，不宜直接标记为任职。"
    ),
    "R025": (
        "无法判断",
        "景达为元帅、齐王有原文依据，但隶属于景的语义和主体指向需要进一步核验。"
    ),
    "R026": (
        "疑似标注错误",
        "原文中的居温对应子带与翟后，不能据此标注襄王位于温。"
    ),
    "R027": (
        "合理差异",
        "项梁与籍一同避仇于吴中，两个主体均有明确文本依据。"
    ),
    "R028": (
        "合理差异",
        "原文称李傕、郭汜等杀允，两个主体均可能参与；李傕、郭汜作为卓将也有依据。"
    ),
    "R029": (
        "合理差异",
        "原文明确列举多个地区属于冀州，A、B集合抽取不同地区不构成直接冲突。"
    ),
    "R030": (
        "合理差异",
        "原文明确记载太祖及袁绍等皆为校尉，两条人物任职关系均有依据。"
    )
}

with source.open(
    encoding="utf-8-sig",
    newline=""
) as f:
    rows = list(csv.DictReader(f))

expected = [f"R{i:03d}" for i in range(21, 31)]

if len(rows) != 10:
    raise ValueError("第三批不是10条，停止处理")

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

print("===== 第三批初审分析完成 =====")
print("记录数量:", len(rows))
print("输出文件:", output)
print("原始任务文件未修改")
print("原始数据未修改")
print("最终人工结论尚未确认")
