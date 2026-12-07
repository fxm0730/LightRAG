from pathlib import Path
from openpyxl import load_workbook

schema = Path(
    "/mnt/d/xiangmu/东北民族古代方志知识图谱/"
    "5.Schema设计/V1.1修订版/"
    "东北多民族古代方志知识图谱_Schema设计_V1.1.xlsx"
)

if not schema.exists():
    raise FileNotFoundError(schema)

wb = load_workbook(
    schema,
    read_only=True,
    data_only=True
)

print("=" * 70)
print("V1.1 作战关系及相关实体定义")
print("=" * 70)

for sheet_name in ["关系类型", "实体类型"]:
    ws = wb[sheet_name]
    rows = list(ws.iter_rows(values_only=True))

    headers = [
        str(v).strip() if v is not None else ""
        for v in rows[0]
    ]

    print("\n工作表:", sheet_name)
    print("字段:", headers)

    for row in rows[1:]:
        data = dict(zip(headers, row))

        if sheet_name == "关系类型":
            if str(data.get("关系名称中文", "")).strip() == "作战":
                print("\n作战关系完整定义:")
                for k, v in data.items():
                    print(f"{k}: {v}")

        else:
            name = str(
                data.get("英文标识", "")
            ).strip()

            if name in [
                "PoliticalEntity",
                "Organization",
                "Event"
            ]:
                print("\n实体类型:", name)
                for k, v in data.items():
                    print(f"{k}: {v}")

wb.close()

print("\n检查完成：仅读取V1.1")
