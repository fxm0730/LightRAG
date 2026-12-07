from pathlib import Path
from collections import Counter

root = Path("datasets/C-CLUE-main")

targets = {
    0xE3AB, 0xE863, 0xE400,
    0xE513, 0xE844, 0xE837
}

print("===== 私用区字符来源检索 =====")

for path in root.rglob("*"):

    if not path.is_file():
        continue

    try:
        if path.stat().st_size > 50 * 1024 * 1024:
            continue

        content = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        continue

    found = Counter(
        ord(c) for c in content if ord(c) in targets
    )

    if found:
        print("\n文件:", path)
        for code, count in found.items():
            print(f"U+{code:04X}: {count}次")

print("\n===== 检索结束 =====")
