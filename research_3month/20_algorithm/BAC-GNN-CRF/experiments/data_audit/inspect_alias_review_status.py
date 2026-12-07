from pathlib import Path
import csv
from collections import defaultdict

base = Path("experiments/data_audit")

files = [
    "v12_alias_manual_decisions.csv",
    "v12_broad_domain_manual_decisions.csv"
]

for filename in files:
    path = base / filename

    with path.open(
        encoding="utf-8-sig",
        newline=""
    ) as f:
        rows = list(csv.DictReader(f))

    print("\n" + "=" * 65)
    print(filename)
    print("记录数量:", len(rows))

    groups = defaultdict(list)

    for row in rows:
        groups[row["原始类型"]].append(row)

    for name, items in groups.items():
        print(
            f"\n{name}: {len(items)}项"
        )

        for item in items:
            print(
                "  ",
                item["关系名称"],
                "|",
                item["检查位置"],
                "|",
                item["规范类型"],
                "|",
                item["人工核验结论"]
            )

    pending = sum(
        1 for row in rows
        if row["人工核验结论"] == "待人工确认"
    )

    print("\n待审核:", pending)
    print("已审核:", len(rows) - pending)

print("\n审核状态检查完成")
print("未修改任何审核结论")
print("未修改V1.1")
