from pathlib import Path
import csv
import json

base = Path("experiments/data_audit")

review_file = base / "v12_warfare_LOC_first_review.csv"
raw_root = Path("datasets/C-CLUE-main/raw_data_guwen")

with review_file.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if len(rows) != 7:
    raise ValueError(f"预期7组，实际{len(rows)}组")

cache = {}

print("=" * 75)
print("V1.2战争候选实体LOC原始证据复核")
print("=" * 75)

for row in rows:
    print("\n" + "=" * 65)
    print(row["语境审核编号"], row["实体名称"])
    print("=" * 65)

    locators = row["来源定位"].split(";")

    for locator in locators:
        filename, line_no = locator.rsplit(":", 1)

        if filename not in cache:
            path = raw_root / filename
            with path.open(encoding="utf-8") as f:
                cache[filename] = f.readlines()

        data = json.loads(
            cache[filename][int(line_no) - 1]
        )

        print("\n来源:", filename, "行号:", line_no)
        print("原文:", data.get("text", ""))

        spo = data.get("spo_list", [])

        if isinstance(spo, dict):
            spo = [spo]

        print("原始SPO记录:")

        for item in spo:
            print(
                item.get("subject"),
                "|", item.get("predicate"),
                "|", item.get("object"),
                "| 主体类型:", item.get("subject_type"),
                "| 客体类型:", item.get("object_type")
            )

print("\n" + "=" * 75)
print("原始证据提取完成")
print("仅读取原始JSON")
print("未修改训练集、验证集和Schema")
print("=" * 75)
