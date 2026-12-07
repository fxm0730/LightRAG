from pathlib import Path
from openpyxl import load_workbook

base = Path(
    "/mnt/d/xiangmu/东北民族古代方志知识图谱/"
    "5.Schema设计/V1.1修订版"
)

files = [
    (
        "主Schema",
        base / "东北多民族古代方志知识图谱_Schema设计_V1.1.xlsx",
        "关系类型"
    ),
    (
        "独立关系表",
        base / "关系类型定义表_V1.1.xlsx",
        "Sheet1"
    )
]

for label, path, sheet in files:
    print("\n" + "=" * 80)
    print(label, ":", path.name)

    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb[sheet]

    values = list(ws.iter_rows(values_only=True))
    headers = [str(x).strip() if x is not None else ""
               for x in values[0]]

    print("字段:", headers)
    print("定义数量:", len(values) - 1)

    for index, row in enumerate(values[1:], 1):
        data = dict(zip(headers, row))
        print(f"\n{index:02d}.")
        for key, value in data.items():
            if value is not None:
                print(f"  {key}: {value}")

    wb.close()

print("\n检查结束：只读，未修改任何原始文件。")
