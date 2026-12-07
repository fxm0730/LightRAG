from pathlib import Path
from collections import defaultdict
import csv

base = Path("experiments/data_audit")

source = base / "warfare_duplicate_source_trace.csv"
output = base / "warfare_duplicate_groups.csv"

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if len(rows) != 18:
    raise ValueError("原始记录数量不等于18")

groups = defaultdict(list)

for row in rows:
    key = (
        row["主体"],
        row["关系"],
        row["客体"]
    )
    groups[key].append(row)

result = []

for key, items in groups.items():
    if len(items) <= 1:
        continue

    refs = [
        f'{r["复核编号"]}/{r["数据集合"]}'
        for r in items
    ]

    ids = [r["复核编号"] for r in items]
    sides = [r["数据集合"] for r in items]

    if len(set(ids)) == 1:
        origin_type = "同一复核编号内重复"
    elif len(set(sides)) == 1:
        origin_type = "同一集合跨复核编号重复"
    else:
        origin_type = "跨A/B集合重复"

    result.append({
        "主体": key[0],
        "关系": key[1],
        "客体": key[2],
        "出现次数": len(items),
        "超出首条的重复数量": len(items) - 1,
        "来源复核编号": ";".join(ids),
        "来源集合": ";".join(sides),
        "来源明细": ";".join(refs),
        "重复来源分类": origin_type,
        "最终处理": "待人工确认"
    })

if sum(r["出现次数"] for r in result) != 12:
    raise ValueError("重复涉及记录数量异常")

if sum(r["超出首条的重复数量"] for r in result) != 6:
    raise ValueError("重复数量异常")

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=list(result[0].keys())
    )
    writer.writeheader()
    writer.writerows(result)

print("===== 重复来源最终定位 =====")

for r in result:
    print(
        f'{r["主体"]} → {r["客体"]} | '
        f'出现{r["出现次数"]}次 | '
        f'{r["重复来源分类"]} | '
        f'{r["来源明细"]}'
    )

print("\n重复组合:", len(result))
print("重复涉及记录:", sum(r["出现次数"] for r in result))
print("超出首条的重复记录:", sum(
    r["超出首条的重复数量"] for r in result
))
print("输出:", output)

print("原始数据未修改")
print("Schema未修改")
print("训练数据未修改")
print("验收:", "通过" if len(result) == 6 else "未通过")
