from pathlib import Path
from collections import defaultdict
import json
import hashlib

root = Path("datasets/C-CLUE-main/raw_data_guwen")

groups = defaultdict(list)

for file in sorted(root.glob("*.json")):

    with file.open(encoding="utf-8") as f:

        for line_no, line in enumerate(f, 1):
            if not line.strip():
                continue

            item = json.loads(line)

            text = item.get("text", "")
            spo = item.get("spo_list", {})

            key = hashlib.sha256(
                text.encode("utf-8")
            ).hexdigest()

            groups[key].append({
                "文件": file.name,
                "行号": line_no,
                "文本": text,
                "主体": spo.get("subject", ""),
                "关系": spo.get("predicate", ""),
                "客体": spo.get("object", "")
            })

print("===== 跨数据集重复文本检查 =====")

duplicate_groups = 0
cross_split_groups = 0

for items in groups.values():

    if len(items) <= 1:
        continue

    duplicate_groups += 1

    splits = set(x["文件"] for x in items)

    if len(splits) > 1:
        cross_split_groups += 1

        print("\n" + "=" * 70)

        for x in items:
            print(
                x["文件"],
                "第", x["行号"], "行",
                "|", x["主体"],
                "|", x["关系"],
                "|", x["客体"]
            )

print("\n===== 统计结果 =====")
print("重复文本组:", duplicate_groups)
print("跨数据集重复组:", cross_split_groups)

print("检查结束：原始文件未修改")
