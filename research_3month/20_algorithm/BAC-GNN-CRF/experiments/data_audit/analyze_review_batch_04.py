from pathlib import Path
import csv

source = Path(
    "experiments/data_audit/manual_review_batch_04.csv"
)

output = Path(
    "experiments/data_audit/manual_review_batch_04_analysis.csv"
)

judgments = {
    "R031": (
        "合理差异",
        "周毖任尚书、伍琼任城门校尉均有原文依据，属于不同人物的职务事实。"
    ),
    "R032": (
        "合理差异",
        "太祖军到襄阳与刘备奔夏口分别有原文依据，属于不同人物的行动事实。"
    ),
    "R033": (
        "合理差异",
        "杨任假司马、丁原任并州刺史、何进杀硕均有原文依据。"
    ),
    "R034": (
        "合理差异",
        "曹真任大司马、司马宣王任大将军均有明确文本依据。"
    ),
    "R035": (
        "合理差异",
        "贺德伦原任平卢军节度使，后转任天雄军节度使；张筠任宣徽使后被任为节度使，均有文本依据。"
    ),
    "R036": (
        "疑似标注错误",
        "张绣是骠骑将军济的族子，不能标注为张绣以济为子；应核对亲属关系类型及方向。"
    ),
    "R037": (
        "无法判断",
        "段希尧与希尧可能是全名和简称，需核对实体规范化及名关系定义，不能直接认定为同名关系。"
    ),
    "R038": (
        "合理差异",
        "原文明确记载秦始皇帝是庄襄王之子，B集合的庄襄王—子—始皇帝符合文本。"
    ),
    "R039": (
        "疑似标注错误",
        "欲尊鲁为汉宁王表达的是拟议尊号，不能直接视为已经获得该称号；巴西与阎圃的关系也需核对。"
    ),
    "R040": (
        "无法判断",
        "龙敏与敏可能是全名和简称；敏客于梁表达客居关系，不能未经关系Schema核验就认定为组织隶属。"
    )
}

with source.open(
    encoding="utf-8-sig",
    newline=""
) as f:
    rows = list(csv.DictReader(f))

expected = [f"R{i:03d}" for i in range(31, 41)]

if len(rows) != 10:
    raise ValueError("第四批不是10条，停止处理")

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

print("===== 第四批初审分析完成 =====")
print("记录数量:", len(rows))
print("输出文件:", output)
print("前三批文件未修改")
print("原始任务文件未修改")
print("原始数据未修改")
print("最终人工结论尚未确认")
