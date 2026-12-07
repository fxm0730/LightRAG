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

print("=" * 75)
print("V1.2设计边界核验")
print("=" * 75)

# 1. 完整实体类型
print("\n一、全部实体类型")

ws = wb["实体类型"]

for row in ws.iter_rows(values_only=True):
    print(row)

# 2. 关系事实模板字段
print("\n二、关系事实模板")

ws = wb["关系事实模板"]

for row in ws.iter_rows(values_only=True):
    print(row)

# 3. 受控词表
print("\n三、受控词表")

ws = wb["受控词表"]

for row in ws.iter_rows(values_only=True):
    print(row)

# 4. 参与关系定义
print("\n四、参与关系")

ws = wb["关系类型"]

for row in ws.iter_rows(values_only=True):
    if any(str(v).strip() == "参与" for v in row if v is not None):
        print(row)

# 5. 校验规则
print("\n五、校验规则")

ws = wb["校验规则"]

for row in ws.iter_rows(values_only=True):
    print(row)

wb.close()

print("\n核验完成：只读，未修改V1.1。")
