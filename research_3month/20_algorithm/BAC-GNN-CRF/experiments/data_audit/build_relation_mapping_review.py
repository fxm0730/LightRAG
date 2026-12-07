from pathlib import Path
from collections import defaultdict, Counter
import csv

base = Path("experiments/data_audit")

source = base / "schema_v11_relation_compliance.csv"
output = base / "schema_v11_relation_mapping_review.csv"

# 只提出审查建议，不自动映射
decisions = {
    "隶属于": (
        "同名关系",
        "隶属于",
        "需要检查主体和客体类型"
    ),
    "位于": (
        "同名关系",
        "位于",
        "需要检查定义域和值域"
    ),
    "属于": (
        "同名关系",
        "属于",
        "需要检查是否为人物归属民族"
    ),
    "任职": (
        "语义相关但不等价",
        "任职于",
        "当前客体为职官，不能直接映射组织机构"
    ),
    "管理": (
        "语义相关但不等价",
        "管辖",
        "检查主体是否为政权或组织"
    ),
    "去往": (
        "语义相关但不等价",
        "迁徙至",
        "需要确认是否具有明确迁徙语义"
    ),
    "作战": (
        "需要事件结构转换",
        "参与",
        "需建立历史事件节点，不能直接替换"
    ),
    "讨伐": (
        "需要事件结构转换",
        "参与",
        "需确认事件参与主体及事件节点"
    ),
    "同名于": (
        "无直接对应关系",
        "待定义或属性处理",
        "区分同一人物、别名、封号和民族称谓"
    ),
    "子": (
        "无直接对应关系",
        "待定义",
        "需要明确父母与子女的关系方向"
    ),
    "父": (
        "无直接对应关系",
        "待定义",
        "需要明确亲属关系方向"
    ),
    "兄": (
        "无直接对应关系",
        "待定义",
        "需要核验兄弟关系方向"
    ),
    "弟": (
        "无直接对应关系",
        "待定义",
        "需要核验兄弟关系方向"
    ),
    "出生地": (
        "无直接对应关系",
        "待定义",
        "不能与籍贯或分布地域混同"
    ),
    "名": (
        "属性候选",
        "人物名称属性",
        "区分姓名、字、别名及原文写法"
    ),
    "号": (
        "属性候选",
        "人物称号属性",
        "区分封号、谥号和其他称谓"
    ),
    "姓": (
        "属性候选",
        "姓氏属性",
        "检查实体类型及姓氏规范化"
    ),
    "作": (
        "语义待核",
        "待定义",
        "检查创作主体与作品客体"
    ),
    "朋友": (
        "无直接对应关系",
        "待定义",
        "核验人物之间的交往关系"
    )
}

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if len(rows) != 94:
    raise ValueError(f"预期94条，实际{len(rows)}条")

groups = defaultdict(list)

for row in rows:
    groups[row["关系"]].append(row)

result = []

for predicate, items in sorted(
    groups.items(),
    key=lambda x: -len(x[1])
):
    category, candidate, reason = decisions.get(
        predicate,
        ("待审查", "无预设映射", "需要人工检查")
    )

    result.append({
        "原始关系标签": predicate,
        "出现次数": len(items),
        "映射分类": category,
        "候选Schema关系": candidate,
        "处理建议": reason,
        "示例主体": items[0]["主体"],
        "示例客体": items[0]["客体"],
        "最终映射结论": "待人工确认"
    })

if sum(r["出现次数"] for r in result) != 94:
    raise ValueError("关系频次总数不等于94")

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=result[0].keys()
    )
    writer.writeheader()
    writer.writerows(result)

print("===== 关系映射审查表 =====")
print("三元组总数:", len(rows))
print("不同关系标签:", len(result))

for r in result:
    print(
        r["原始关系标签"],
        r["出现次数"],
        r["映射分类"],
        r["候选Schema关系"]
    )

print("\n输出:", output)
print("最终映射全部保留待人工确认")
print("原始审计文件未修改")
print("训练数据未修改")
print("Schema未修改")

print("\n验收:",
      "通过" if sum(r["出现次数"] for r in result) == 94
      else "未通过")
