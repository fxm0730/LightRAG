from pathlib import Path
import csv

source = Path(
    "experiments/data_audit/manual_review_batch_01.csv"
)

output = Path(
    "experiments/data_audit/manual_review_batch_01_reviewed.csv"
)

judgments = {
    "R001": (
        "合理差异",
        "不同人物分别担任不同官职，原文均有依据。"
    ),
    "R002": (
        "合理差异",
        "不同县与行政区域的归属关系均有原文依据。"
    ),
    "R003": (
        "无法判断",
        "人物与称号存在对应依据，但同名于关系是否符合Schema尚待核验。"
    ),
    "R004": (
        "疑似标注错误",
        "追尊皇帝称号不等同于通常意义上的任职关系。"
    ),
    "R005": (
        "疑似标注错误",
        "士孙瑞可能被错误切分为孙瑞，尚书仆射士可能存在官职边界错误。"
    ),
    "R006": (
        "疑似标注错误",
        "管理与隶属于的语义均需结合原始标注和关系定义复核。"
    ),
    "R007": (
        "疑似标注错误",
        "孝友可能是元孝友的简称，不宜直接认定为同名关系。"
    ),
    "R008": (
        "合理差异",
        "韩王从善与煜的兄弟关系及从善的身份均有原文依据，需遵循关系方向定义。"
    ),
    "R009": (
        "疑似标注错误",
        "年二十之后官职所属人物存在主体指代歧义，需要核对完整上下文。"
    ),
    "R010": (
        "合理差异",
        "习与令谦的父子关系及习的太子太师身份均有原文依据。"
    )
}

with source.open(
    encoding="utf-8-sig",
    newline=""
) as f:
    rows = list(csv.DictReader(f))

if len(rows) != 10:
    raise ValueError("第一批任务不是10条，停止写入。")

for row in rows:
    result, evidence = judgments[row["复核编号"]]
    row["人工核验结论"] = result
    row["核验依据"] = evidence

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

print("第一批审核记录保存成功")
print("输出文件:", output)
print("审核数量:", len(rows))
print("原始任务文件未修改")
print("原始数据未修改")
