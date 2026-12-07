from pathlib import Path

roots = [
    Path("datasets"),
    Path("experiments"),
    Path("results"),
]

keywords = [
    "relation",
    "entity",
    "baseline",
    "jilin",
    "graph",
    "知识图谱",
    "关系",
    "实体"
]

print("=" * 70)
print("V1.2重点关系真实数据源检查")
print("=" * 70)

found = []

for root in roots:
    if not root.exists():
        continue

    for path in root.rglob("*"):
        if not path.is_file():
            continue

        name = path.name.lower()

        if (
            path.suffix.lower() in {
                ".csv", ".json", ".jsonl",
                ".xlsx", ".graphml", ".parquet"
            }
            and any(k in name for k in keywords)
        ):
            found.append(path)

for path in sorted(set(found)):
    print(
        path,
        "|",
        path.stat().st_size,
        "bytes"
    )

print("\n候选数据文件数量:", len(set(found)))
print("\n本次仅检查文件位置和大小")
print("未读取或修改正式数据")
print("未修改V1.1")
print("检查完成")
