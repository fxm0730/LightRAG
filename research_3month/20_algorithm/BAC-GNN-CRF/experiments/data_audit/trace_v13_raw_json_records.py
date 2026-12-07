from pathlib import Path
import json

base = Path("datasets/C-CLUE-main")
raw = base / "raw_data_guwen"

keywords = [
    "王彦章",
    "阳斐",
    "方城伯"
]

def read_records(path):
    text = path.read_text(encoding="utf-8-sig")

    # 首先尝试标准JSON
    try:
        obj = json.loads(text)
        if isinstance(obj, list):
            return obj
        if isinstance(obj, dict):
            return [obj]
    except json.JSONDecodeError:
        pass

    # 再尝试JSONL：逐行读取
    records = []
    for line_no, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line:
            continue

        try:
            records.append(json.loads(line))
        except json.JSONDecodeError as e:
            print(
                f"解析异常：{path.name} 第{line_no}行：{e}"
            )

    return records


print("=" * 75)
print("一、原始JSON格式识别")
print("=" * 75)

for filename in [
    "train_data.json",
    "dev_data.json",
    "test_data.json"
]:
    path = raw / filename

    if not path.exists():
        continue

    records = read_records(path)

    print(f"\n文件：{filename}")
    print("记录数量：", len(records))

    if records:
        print("第一条记录类型：", type(records[0]).__name__)

        if isinstance(records[0], dict):
            print("字段名称：", list(records[0].keys()))

print("\n" + "=" * 75)
print("二、检索两个异常文本对应的原始记录")
print("=" * 75)

for filename in [
    "train_data.json",
    "dev_data.json",
    "test_data.json"
]:
    path = raw / filename

    if not path.exists():
        continue

    records = read_records(path)

    for idx, record in enumerate(records):
        content = json.dumps(
            record, ensure_ascii=False
        )

        matched = [
            keyword for keyword in keywords
            if keyword in content
        ]

        if matched:
            print("\n文件：", filename)
            print("记录索引（从0开始）：", idx)
            print("匹配关键词：", matched)
            print("原始记录：")
            print(content[:5000])

print("\n" + "=" * 75)
print("三、检查数据预处理代码")
print("=" * 75)

for filename in [
    "sequence_labeling_data_manager.py",
    "prepare_data_for_labeling_infer.py",
    "run_sequnce_labeling.py"
]:
    path = base / filename

    if not path.exists():
        continue

    print(f"\n===== {filename} =====")

    lines = path.read_text(
        encoding="utf-8",
        errors="replace"
    ).splitlines()

    for i, line in enumerate(lines, 1):
        if any(key in line.lower() for key in [
            "json", "split", "token",
            "label", "source", "target",
            "write", "open"
        ]):
            print(f"{i}: {line[:250]}")

print("\n" + "=" * 75)
print("原始JSON溯源结束")
print("只读检查，没有修改任何文件")
