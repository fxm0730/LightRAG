from pathlib import Path
import csv

source = Path(
    "experiments/data_audit/manual_review_batch_02.csv"
)

output = Path(
    "experiments/data_audit/manual_review_batch_02_analysis.csv"
)

judgments = {
    "R011": (
        "合理差异",
        "郑仲明任荥阳太守和元韶避难嵩山分别有原文依据，属于不同事实。"
    ),
    "R012": (
        "合理差异",
        "廷赟去蜀和赵延祚名为延祚属于不同事实，未发现直接冲突。"
    ),
    "R013": (
        "疑似标注错误",
        "及守东莱的邵指邢邵，B集合将主体标为昕，存在主体指代错误风险。"
    ),
    "R014": (
        "合理差异",
        "汉高祖在晋和杜重威同制加平章事均有文本依据。"
    ),
    "R015": (
        "合理差异",
        "田常与齐的关联及常相之均有依据，但常与田常的实体规范化需核验。"
    ),
    "R016": (
        "疑似标注错误",
        "收齐不能直接解释为讨伐齐；齐王是田荣之子广，两个同名关系均缺乏依据。"
    ),
    "R017": (
        "无法判断",
        "原文明确记载少梁更名为夏阳，但两个集合关系方向相反，须对照Schema。"
    ),
    "R018": (
        "合理差异",
        "王肱任东郡太守、刘岱杀瑁均有文本依据，简称与规范实体名称需核验。"
    ),
    "R019": (
        "合理差异",
        "志任徐州判司与唐宪宗、恪、超、志之间的世系关系均有原文依据。"
    ),
    "R020": (
        "无法判断",
        "季胜生孟增有明确依据；孟增与宅皋狼的关系性质及方向需要核对Schema。"
    )
}

with source.open(
    encoding="utf-8-sig",
    newline=""
) as f:
    rows = list(csv.DictReader(f))

if len(rows) != 10:
    raise ValueError(f"预期10条，实际{len(rows)}条")

expected = {f"R{i:03d}" for i in range(11, 21)}
actual = {r["复核编号"] for r in rows}

if actual != expected:
    raise ValueError("复核编号不完整或存在重复")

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

print("===== 第二批初审分析完成 =====")
print("记录数量:", len(rows))
print("输出文件:", output)
print("原始任务文件未修改")
print("原始数据未修改")
print("最终人工结论尚未确认")
