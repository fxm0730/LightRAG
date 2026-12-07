from pathlib import Path
import csv

base = Path("experiments/data_audit")

targets = [
    "schema_v11_relation_compliance.csv",
    "employment_relation_review_25.csv",
    "warfare_relation_review_18.csv",
    "overlap_relation_conflict_details.csv",
    "v12_relation_type_mapping_detail.csv",
]

print("=" * 75)
print("已有关系审查成果内容检查")
print("=" * 75)

for filename in targets:
    path = base / filename

    if not path.exists():
        print("\n缺失:", filename)
        continue

    print("\n" + "=" * 65)
    print("文件:", filename)

    with path.open(
        encoding="utf-8-sig",
        newline=""
    ) as f:
        reader = csv.DictReader(f)

        headers = reader.fieldnames or []
        print("字段数量:", len(headers))
        print("字段:", headers)

        rows = []
        total = 0

        for row in reader:
            total += 1
            if len(rows) < 3:
                rows.append(row)

        print("记录总数:", total)

        for i, row in enumerate(rows, 1):
            print(f"\n样例记录 {i}:")
            for key, value in row.items():
                value = str(value or "")
                print(f"  {key}: {value[:150]}")

print("\n" + "=" * 75)
print("历史成果内容检查完成")
print("仅读取CSV")
print("没有修改任何原始文件")
print("V1.1未修改")
print("知识图谱未修改")
print("训练数据未修改")
