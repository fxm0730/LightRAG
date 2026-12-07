from pathlib import Path
import csv
from collections import Counter

base = Path("experiments/data_audit")

source = base / "manual_review_all_92_preliminary.csv"

output = base / "manual_review_priority.csv"
low_risk = base / "manual_review_low_risk_pending.csv"

if not source.exists():
    raise FileNotFoundError(source)

with source.open(
    encoding="utf-8-sig",
    newline=""
) as f:
    rows = list(csv.DictReader(f))

if len(rows) != 92:
    raise ValueError(f"预期92条，实际{len(rows)}条")

if len({r["复核编号"] for r in rows}) != 92:
    raise ValueError("复核编号重复或缺失")

# 只处理尚未最终确认的记录
pending = [
    r for r in rows
    if r["最终人工核验结论"] == "待人工确认"
]

# 优先处理两类风险记录
risk = [
    r for r in pending
    if r["初审建议"] in [
        "疑似标注错误",
        "无法判断"
    ]
]

# 低风险记录单独保留
low = [
    r for r in pending
    if r["初审建议"] == "合理差异"
]

if len(risk) + len(low) != len(pending):
    raise ValueError("存在未分类的待核验记录")

# 增加人工复核字段
for row in risk:
    row["复核优先级"] = (
        "高" if row["初审建议"] == "疑似标注错误"
        else "中"
    )
    row["最终核验结论"] = "待人工核验"
    row["错误三元组"] = ""
    row["核验依据"] = ""
    row["处理建议"] = ""

for row in low:
    row["复核状态"] = "待后续抽查"

def save(path, data):
    if not data:
        print("无记录，不生成空文件:", path)
        return

    fields = list(dict.fromkeys(
        k for r in data for k in r
    ))

    with path.open(
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as f:
        writer = csv.DictWriter(
            f,
            fieldnames=fields
        )
        writer.writeheader()
        writer.writerows(data)

save(output, risk)
save(low_risk, low)

print("===== 集中风险筛选结果 =====")
print("原始记录:", len(rows))
print("已最终核验:", len(rows)-len(pending))
print("待核验:", len(pending))
print("高优先级疑似错误:",
      sum(r["复核优先级"] == "高" for r in risk))
print("中优先级无法判断:",
      sum(r["复核优先级"] == "中" for r in risk))
print("合理差异待抽查:", len(low))

print("\n风险记录差异类型:")
print(Counter(r["差异类型"] for r in risk))

print("\n输出文件:")
print(output)
print(low_risk)

print("\n原始文件未修改")
print("统一汇总文件未修改")
print("筛选验收:",
      "通过" if len(risk)+len(low)==len(pending) else "未通过")
