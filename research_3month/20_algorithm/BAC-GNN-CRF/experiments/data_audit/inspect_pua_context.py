from pathlib import Path
import unicodedata
import csv

root = Path("datasets/C-CLUE-main/data_ner")

texts = (root / "source.txt").read_text(
    encoding="utf-8"
).splitlines()

labels = (root / "target.txt").read_text(
    encoding="utf-8"
).splitlines()

target_lines = [83, 85, 86, 89, 404, 550, 638, 783, 1521, 1522]

records = []

for line_no in target_lines:

    tokens = texts[line_no - 1].split(" ")
    tags = labels[line_no - 1].split(" ")

    print("\n" + "=" * 80)
    print("原始行号:", line_no)

    for i, token in enumerate(tokens):

        if any(0xE000 <= ord(c) <= 0xF8FF for c in token):

            start = max(0, i - 8)
            end = min(len(tokens), i + 9)

            print("\n特殊字符位置:", i)
            print("字符:", repr(token))
            print("Unicode:", [
                f"U+{ord(c):04X}" for c in token
            ])
            print("标签:", tags[i])

            print("上下文:")

            for j in range(start, end):
                print(
                    f"{j:03d} | {repr(tokens[j]):12s} | "
                    f"{tags[j]}"
                )

            records.append({
                "原始行号": line_no,
                "位置": i,
                "字符": repr(token),
                "Unicode": " ".join(
                    f"U+{ord(c):04X}" for c in token
                ),
                "标签": tags[i],
                "上下文": " ".join(tokens[start:end])
            })

output = Path(
    "experiments/data_audit/pua_context_audit.csv"
)

with output.open(
    "w", encoding="utf-8-sig", newline=""
) as f:

    writer = csv.DictWriter(
        f,
        fieldnames=records[0].keys()
    )
    writer.writeheader()
    writer.writerows(records)

print("\n上下文审计报告:", output)
print("原始数据未修改")
