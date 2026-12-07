from pathlib import Path
from openpyxl import load_workbook
import hashlib

base = Path(
    "/mnt/d/xiangmu/东北民族古代方志知识图谱/"
    "5.Schema设计/V1.1修订版"
)

files = [
    "东北多民族古代方志知识图谱_Schema设计_V1.1.xlsx",
    "实体类型定义表_V1.1.xlsx",
    "实体属性定义表_V1.1.xlsx",
    "关系类型定义表_V1.1.xlsx",
]

print("=" * 75)
print("Schema V1.1 正式定义只读审计")
print("=" * 75)

for filename in files:
    path = base / filename

    if not path.exists():
        raise FileNotFoundError(path)

    raw = path.read_bytes()

    print("\n" + "=" * 75)
    print("文件:", filename)
    print("SHA256:", hashlib.sha256(raw).hexdigest())

    wb = load_workbook(
        path,
        read_only=True,
        data_only=True
    )

    print("工作表:", wb.sheetnames)

    for ws in wb.worksheets:
        print("\n--- 工作表:", ws.title, "---")
        print("行数:", ws.max_row)
        print("列数:", ws.max_column)

        for row in ws.iter_rows(values_only=True):
            values = [
                str(v).strip() if v is not None else ""
                for v in row
            ]

            if any(values):
                print(" | ".join(values))

    wb.close()

print("\n" + "=" * 75)
print("V1.1读取完成")
print("未修改Schema文件")
print("未修改审核结果")
print("未修改训练数据")
print("=" * 75)
