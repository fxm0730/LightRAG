from pathlib import Path
import json
from collections import Counter

root = Path("datasets/C-CLUE-main/raw_data_guwen")

targets = {
    0xE3AB, 0xE863, 0xE400,
    0xE513, 0xE844, 0xE837
}

def walk(obj, path="$"):
    if isinstance(obj, dict):
        for key, value in obj.items():
            yield from walk(value, f"{path}.{key}")
    elif isinstance(obj, list):
        for i, value in enumerate(obj):
            yield from walk(value, f"{path}[{i}]")
    elif isinstance(obj, str):
        for i, char in enumerate(obj):
            if ord(char) in targets:
                yield path, char, i, obj[max(0,i-40):i+41]

for file in sorted(root.glob("*.json")):
    print(f"\n===== {file.name} =====")

    counts = Counter()
    total = 0

    with file.open(encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if not line.strip():
                continue

            record = json.loads(line)

            for path, char, pos, context in walk(record):
                code = f"U+{ord(char):04X}"
                counts[code] += 1
                total += 1

                print(
                    f"记录行号: {line_no}\n"
                    f"JSON字段: {path}\n"
                    f"编码: {code}\n"
                    f"字符: {repr(char)}\n"
                    f"位置: {pos}\n"
                    f"上下文: {repr(context)}\n"
                )

    print("字符统计:", dict(counts))
    print("命中总数:", total)

print("\n===== 检查结束：原始文件未修改 =====")
