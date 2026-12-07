from pathlib import Path
from collections import defaultdict
import csv
import re

base = Path("experiments/data_audit")

source = base / "manual_review_priority.csv"
secondpass = base / "manual_review_priority_secondpass.csv"
output = base / "manual_review_priority_33_unique.csv"

# 读取35条风险记录
with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if len(rows) != 35:
    raise ValueError(f"预期35条，实际{len(rows)}条")

# 读取21条二次核验结果
with secondpass.open(encoding="utf-8-sig", newline="") as f:
    second_rows = list(csv.DictReader(f))

second_map = {
    r["复核编号"]: r for r in second_rows
}

if len(second_map) != 21:
    raise ValueError("二次核验记录数量异常")

# 按原文去重
groups = defaultdict(list)

for row in rows:
    key = re.sub(r"\s+", "", row["原文"])
    groups[key].append(row)

result = []

for index, (text, items) in enumerate(groups.items(), 1):

    review_notes = []

    for r in items:
        review = second_map.get(r["复核编号"])

        if review:
            opinion = review.get("二次复核意见", "")
            evidence = review.get("二次复核依据", "")
            action = review.get("建议处理动作", "")
        else:
            opinion = r.get("初审建议", "")
            evidence = r.get("初审依据", "")
            action = "待进一步核验"

        review_notes.append(
            f'{r["复核编号"]}: {opinion}；依据：{evidence}；动作：{action}'
        )

    result.append({
        "审查组编号": f"G{index:03d}",
        "复核编号组": ";".join(
            r["复核编号"] for r in items
        ),
        "原文": items[0]["原文"],
        "集合对": ";".join(sorted(set(
            r["集合对"] for r in items
        ))),
        "差异类型": ";".join(sorted(set(
            r["差异类型"] for r in items
        ))),
        "A集合三元组汇总": " || ".join(
            f'{r["复核编号"]}: {r["A集合三元组"]}'
            for r in items
        ),
        "B集合三元组汇总": " || ".join(
            f'{r["复核编号"]}: {r["B集合三元组"]}'
            for r in items
        ),
        "二次核验意见汇总": " || ".join(review_notes),
        "最终核验结论": "待人工确认"
    })

# 完整性检查
if len(result) != 33:
    raise ValueError(f"预期33组，实际{len(result)}组")

total = sum(
    len(r["复核编号组"].split(";"))
    for r in result
)

if total != 35:
    raise ValueError(f"原始编号数量异常：{total}")

all_ids = [
    x
    for r in result
    for x in r["复核编号组"].split(";")
]

if len(all_ids) != len(set(all_ids)):
    raise ValueError("存在重复编号")

# 写入新文件
with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=result[0].keys()
    )
    writer.writeheader()
    writer.writerows(result)

print("===== 去重审查清单生成 =====")
print("原始风险记录:", len(rows))
print("二次核验记录:", len(second_rows))
print("唯一原文组:", len(result))
print("合并记录:", len(rows) - len(result))
print("复核编号总数:", total)

for r in result:
    if ";" in r["复核编号组"]:
        print("重复原文合并:", r["复核编号组"])

print("\n输出:", output)
print("原始风险清单未修改")
print("二次核验文件未修改")
print("原始数据未修改")
print("验收: 通过")
