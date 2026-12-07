from pathlib import Path
import csv

source = Path(
    "experiments/data_audit/manual_review_batch_10.csv"
)

output = Path(
    "experiments/data_audit/manual_review_batch_10_analysis.csv"
)

judgments = {
    "R091": (
        "合理差异",
        "原文明确记载太祖封度为永宁乡侯。A、B集合均抽取了（度，号，永宁乡侯），该三元组一致。A集合另外抽取了度任武威将军、度与康及恭的亲属关系，属于额外事实，不构成标注冲突。"
    ),
    "R092": (
        "合理差异",
        "原文明确记载郑伯、虢叔共同杀子穨。A集合抽取虢叔为施事主体，B集合抽取郑伯为施事主体，均有明确文本依据，属于共同事件的不同主体抽取。"
    )
}

with source.open(
    encoding="utf-8-sig",
    newline=""
) as f:
    rows = list(csv.DictReader(f))

expected = ["R091", "R092"]

if len(rows) != 2:
    raise ValueError("第十批不是2条，停止处理")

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

print("===== 第十批初审分析完成 =====")
print("记录数量:", len(rows))
print("输出文件:", output)
print("前九批文件未修改")
print("第十批原始任务文件未修改")
print("原始数据未修改")
print("最终人工结论尚未确认")
