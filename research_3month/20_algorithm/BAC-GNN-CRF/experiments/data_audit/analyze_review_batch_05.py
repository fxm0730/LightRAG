from pathlib import Path
import csv

source = Path(
    "experiments/data_audit/manual_review_batch_05.csv"
)

output = Path(
    "experiments/data_audit/manual_review_batch_05_analysis.csv"
)

judgments = {
    "R041": (
        "疑似标注错误",
        "戴思远克淇门表示攻取淇门，不能据此认定淇门为其出生地。"
    ),
    "R042": (
        "合理差异",
        "王权出生地为太原、字为秀山均有文本依据；泽任太常少卿属于另一事实，但需核对泽的主体指代。"
    ),
    "R043": (
        "合理差异",
        "景崇任右卫大将军与高祖到京师是两个不同事实，均有原文依据。"
    ),
    "R044": (
        "合理差异",
        "详与钊的父子关系、述封列侯及明悼毛皇后的籍贯均有文本依据。"
    ),
    "R045": (
        "疑似标注错误",
        "士孙瑞可能被错误切分为孙瑞，尚书仆射士也可能存在官职边界错误，应核对原始文本分词及实体标注。"
    ),
    "R046": (
        "合理差异",
        "不窋生鞠、鞠生公刘属于不同世系关系，两个集合抽取了不同的有效事实。"
    ),
    "R047": (
        "合理差异",
        "公刘生庆节、庆节生皇仆、皇仆生差弗均有原文依据，属于不同世系事实。"
    ),
    "R048": (
        "疑似标注错误",
        "原文为虞任大司马、瓒任奋武将军并封蓟侯；A集合中的司马可能存在官职截断，需核验实体边界。"
    ),
    "R049": (
        "无法判断",
        "刘备与备可能是同一人物的全称和简称，同名于关系方向相反，需要核对实体规范化和Schema方向约定。"
    ),
    "R050": (
        "无法判断",
        "王延与延可能是全名和简称，冯道与延的朋友关系出现双向记录，需要核对实体规范化及关系方向规范。"
    )
}

with source.open(
    encoding="utf-8-sig",
    newline=""
) as f:
    rows = list(csv.DictReader(f))

expected = [f"R{i:03d}" for i in range(41, 51)]

if len(rows) != 10:
    raise ValueError("第五批不是10条，停止处理")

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

print("===== 第五批初审分析完成 =====")
print("记录数量:", len(rows))
print("输出文件:", output)
print("前四批文件未修改")
print("第五批原始任务文件未修改")
print("原始数据未修改")
print("最终人工结论尚未确认")
