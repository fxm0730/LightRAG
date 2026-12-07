from pathlib import Path
from openpyxl import load_workbook

schema = Path(
    "/mnt/d/xiangmu/东北民族古代方志知识图谱/"
    "5.Schema设计/V1.1修订版/"
    "东北多民族古代方志知识图谱_Schema设计_V1.1.xlsx"
)

wb = load_workbook(
    schema,
    read_only=True,
    data_only=True
)

keywords = [
    "战争", "军事", "作战", "攻", "讨伐",
    "参与", "发生", "事件", "冲突", "交战"
]

# 一、完整检查关系类型
ws = wb["关系类型"]
rows = list(ws.iter_rows(values_only=True))
headers = [str(v).strip() if v else "" for v in rows[0]]

relations = [
    dict(zip(headers, row))
    for row in rows[1:]
    if any(v is not None for v in row)
]

print("=" * 75)
print("一、V1.1全部关系类型")
print("=" * 75)
print("关系总数:", len(relations))

for i, r in enumerate(relations, 1):
    print(
        f"\n{i}. {r['关系名称中文']} ({r['英文标识']})"
    )
    print("定义域:", r["主体类型/定义域"])
    print("值域:", r["客体类型/值域"])
    print("语义:", r["语义定义"])
    print("限制:", r["使用限制"])

print("\n" + "=" * 75)
print("二、战争及事件相关关系")
print("=" * 75)

for r in relations:
    content = " ".join(
        str(v or "") for v in r.values()
    )

    if any(k in content for k in keywords):
        print(
            r["关系名称中文"],
            "|",
            r["主体类型/定义域"],
            "→",
            r["客体类型/值域"]
        )
        print("语义:", r["语义定义"])
        print("限制:", r["使用限制"])

# 三、完整检查实体类型
ws = wb["实体类型"]
rows = list(ws.iter_rows(values_only=True))
headers = [str(v).strip() if v else "" for v in rows[0]]

entities = [
    dict(zip(headers, row))
    for row in rows[1:]
    if any(v is not None for v in row)
]

print("\n" + "=" * 75)
print("三、V1.1全部实体类型")
print("=" * 75)
print("实体类型总数:", len(entities))

for i, e in enumerate(entities, 1):
    print(
        f"\n{i}. {e['实体类型中文名']} "
        f"({e['英文标识']})"
    )
    print("定义:", e["定义"])
    print("使用边界:", e["使用边界"])

wb.close()

print("\n检查完成")
print("仅读取V1.1")
print("没有修改Schema")
print("没有修改知识图谱")
print("没有修改训练数据")
