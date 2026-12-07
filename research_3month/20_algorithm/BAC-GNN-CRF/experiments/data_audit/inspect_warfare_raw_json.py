from pathlib import Path
import json

files = [
    Path("datasets/C-CLUE-main/raw_data_guwen/train_data.json"),
    Path("datasets/C-CLUE-main/raw_data_guwen/dev_data.json"),
]

targets = {
    "train_data.json": [1774, 980, 2568, 1055, 1465, 1522],
}

print("=" * 70)
print("战争关系原始JSON结构检查")
print("=" * 70)

for path in files:
    print("\n文件:", path)
    print("文件大小:", path.stat().st_size, "bytes")

    with path.open("r", encoding="utf-8") as f:
        first = f.readline()

    print("第一行长度:", len(first))
    print("第一行开头:", repr(first[:300]))

    try:
        obj = json.loads(first)
        print("第一行JSON解析: 成功")
        print("第一行数据类型:", type(obj).__name__)

        if isinstance(obj, dict):
            print("字段:", list(obj.keys()))
        elif isinstance(obj, list):
            print("列表长度:", len(obj))

    except json.JSONDecodeError as e:
        print("第一行JSON解析: 失败")
        print("错误:", e)

    if path.name not in targets:
        continue

    print("\n重点来源行检查:")

    wanted = set(targets[path.name])

    with path.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if line_no not in wanted:
                continue

            print("\n行号:", line_no)
            print("字符长度:", len(line))

            try:
                data = json.loads(line)
                print("独立JSON解析: 成功")
                print("数据类型:", type(data).__name__)

                if isinstance(data, dict):
                    print("字段:", list(data.keys()))
                elif isinstance(data, list):
                    print("列表长度:", len(data))

                print("内容预览:", repr(data)[:1200])

            except json.JSONDecodeError:
                print("独立JSON解析: 失败")
                print("内容预览:", repr(line[:500]))

print("\n检查完成")
print("仅读取原始JSON")
print("未修改训练集")
print("未修改验证集")
print("未修改V1.1")
