from pathlib import Path
import csv

base = Path("experiments/data_audit")

source = base / "manual_review_priority_33_unique.csv"
second = base / "manual_review_priority_secondpass.csv"
output = base / "manual_review_highrisk_final_check.csv"

def load(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

groups = load(source)
reviews = load(second)

review_map = {r["复核编号"]: r for r in reviews}

if len(groups) != 33 or len(reviews) != 21:
    raise ValueError("输入文件数量异常")

result = []

for group in groups:
    ids = group["复核编号组"].split(";")
    matched = [review_map[x] for x in ids if x in review_map]

    if not matched:
        continue

    result.append({
        "审查组编号": group["审查组编号"],
        "复核编号组": group["复核编号组"],
        "原文": group["原文"],
        "A集合三元组": group["A集合三元组汇总"],
        "B集合三元组": group["B集合三元组汇总"],
        "二次核验意见": " || ".join(
            r["二次复核意见"] for r in matched
        ),
        "二次核验依据": " || ".join(
            r["二次复核依据"] for r in matched
        ),
        "建议处理动作": " || ".join(
            r["建议处理动作"] for r in matched
        ),
        "最终人工核验结论": "待人工确认",
        "最终核验依据": "",
        "确认后的正确三元组": "",
        "是否需要修正数据": "待确认"
    })

if len(result) != 19:
    raise ValueError(f"预期19组，实际{len(result)}组")

covered = [
    x
    for r in result
    for x in r["复核编号组"].split(";")
]

if len(covered) != 21 or set(covered) != set(review_map):
    raise ValueError("高风险编号覆盖不完整")

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=result[0].keys())
    writer.writeheader()
    writer.writerows(result)

print("===== 高风险最终核验清单 =====")
print("高风险原始记录:", len(covered))
print("去重后审查组:", len(result))
print("编号覆盖完整:", len(covered) == 21)
print("最终人工结论: 全部待确认")
print("输出文件:", output)
print("原始文件未修改")
print("验收: 通过")
