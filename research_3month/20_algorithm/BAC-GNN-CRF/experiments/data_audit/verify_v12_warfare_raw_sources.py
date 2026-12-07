from pathlib import Path
import csv
import json
from collections import Counter, defaultdict

base = Path("experiments/data_audit")

crosswalk_file = base / "v12_warfare_source_crosswalk.csv"
warfare_file = base / "warfare_relation_review_18.csv"

raw_root = Path("datasets/C-CLUE-main/raw_data_guwen")

output = base / "v12_warfare_raw_source_verification.csv"
report = base / "v12_warfare_raw_source_verification.md"


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


crosswalk = read_csv(crosswalk_file)
warfare = read_csv(warfare_file)

if len(warfare) != 18:
    raise ValueError("原始战争审查记录数量异常")

if not crosswalk:
    raise ValueError("来源交叉核验表为空")


# 缓存原始JSON文件
cache = {}


def load_raw_record(filename, line_no):
    if filename not in cache:
        path = raw_root / filename

        if not path.exists():
            raise FileNotFoundError(path)

        with path.open(encoding="utf-8") as f:
            cache[filename] = f.readlines()

    lines = cache[filename]

    number = int(line_no)

    if number < 1 or number > len(lines):
        return None

    return json.loads(lines[number - 1])


results = []

for item in crosswalk:

    filename = item["来源文件"].strip()
    line_no = item["来源行号"].strip()

    if not filename or not line_no:
        status = "缺少来源定位"
        raw = None
    else:
        raw = load_raw_record(filename, line_no)

        if raw is None:
            status = "行号超出范围"
        else:
            status = "待比较"

    expected = (
        item["主体"].strip(),
        item["关系"].strip(),
        item["客体"].strip()
    )

    actual = ("", "", "")
    text = ""
    subject_type = ""
    object_type = ""

    if raw is not None:
        spo = raw.get("spo_list", {})

        if isinstance(spo, list):
            if len(spo) == 1:
                spo = spo[0]
            else:
                status = "spo_list结构异常"

        if isinstance(spo, dict):
            actual = (
                str(spo.get("subject", "")).strip(),
                str(spo.get("predicate", "")).strip(),
                str(spo.get("object", "")).strip()
            )

            text = str(raw.get("text", ""))

            subject_type = str(
                spo.get("subject_type", "")
            )

            object_type = str(
                spo.get("object_type", "")
            )

            if actual != expected:
                status = "三元组不一致"
            else:
                status = "原始三元组匹配"

    results.append({
        "复核编号": item["复核编号"],
        "原始数据集合": item["原始数据集合"],
        "来源文件": filename,
        "来源行号": line_no,
        "主体": expected[0],
        "关系": expected[1],
        "客体": expected[2],
        "原始文本": text,
        "原始主体": actual[0],
        "原始关系": actual[1],
        "原始客体": actual[2],
        "主体类型": subject_type,
        "客体类型": object_type,
        "三元组核验状态": status
    })


# 统计核验结果
status_counts = Counter(
    r["三元组核验状态"] for r in results
)

# 统计独立来源
locators = {
    (r["来源文件"], r["来源行号"])
    for r in results
    if r["来源文件"] and r["来源行号"]
}

# 统计跨复核编号共享的来源
locator_refs = defaultdict(set)

for r in results:
    key = (r["来源文件"], r["来源行号"])
    locator_refs[key].add(r["复核编号"])

shared = {
    key: refs
    for key, refs in locator_refs.items()
    if len(refs) > 1
}

# 输出CSV
if not results:
    raise ValueError("没有生成核验记录")

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=list(results[0].keys())
    )
    writer.writeheader()
    writer.writerows(results)


# 输出报告
lines = [
    "# V1.2战争关系原始JSON证据核验报告",
    "",
    f"- 来源交叉核验记录：{len(crosswalk)}",
    f"- 原始战争审查记录：{len(warfare)}",
    f"- 独立来源定位：{len(locators)}",
    f"- 跨复核编号共享来源：{len(shared)}",
    "",
    "## 一、原始三元组核验结果",
    ""
]

for status, count in status_counts.items():
    lines.append(f"- {status}：{count}条")

lines += [
    "",
    "## 二、逐条来源核验",
    ""
]

for r in results:
    lines.append(
        f"- {r['复核编号']} | "
        f"{r['主体']}—{r['关系']}—{r['客体']} | "
        f"{r['来源文件']}:{r['来源行号']} | "
        f"{r['三元组核验状态']}"
    )

lines += [
    "",
    "## 三、跨复核编号共享来源",
    ""
]

for locator, refs in sorted(shared.items()):
    lines.append(
        f"- {locator[0]}:{locator[1]} | "
        f"{';'.join(sorted(refs))}"
    )

lines += [
    "",
    "## 四、数据保护",
    "",
    "- 仅读取原始JSON。",
    "- 未修改train_data.json。",
    "- 未修改dev_data.json。",
    "- 未修改战争关系原始审查表。",
    "- 未修改V1.1。",
    "- 未修改正式知识图谱。",
    "- 未修改训练数据。",
    "",
    "## 五、审核边界",
    "",
    "- 原始三元组匹配不代表语义正确。",
    "- ORG类型匹配不代表政治实体类型已经通过Schema审核。",
    "- 同一来源定位不代表独立证据。",
    "- 最终关系方向及事件参与角色仍需人工审核。"
]

report.write_text(
    "\n".join(lines) + "\n",
    encoding="utf-8"
)

print("=" * 70)
print("战争关系原始JSON证据核验")
print("=" * 70)

print("来源交叉核验记录:", len(crosswalk))
print("独立来源定位:", len(locators))

print("\n核验状态:")

for status, count in status_counts.items():
    print(status, count)

print("\n跨复核编号共享来源:", len(shared))

for locator, refs in sorted(shared.items()):
    print(
        locator,
        "|",
        ";".join(sorted(refs))
    )

print("\n输出文件:")
print(output)
print(report)

print("\n原始JSON未修改")
print("V1.1未修改")
print("知识图谱未修改")
print("训练数据未修改")
