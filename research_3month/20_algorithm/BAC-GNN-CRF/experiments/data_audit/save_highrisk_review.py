from pathlib import Path
import csv

base = Path("experiments/data_audit")

source = base / "manual_review_highrisk_final_check.csv"
output = base / "manual_review_highrisk_assistant_review.csv"

judgments = {
    "G001": ("合理差异", "昕守东莱，邢邵举室就之；之前的主体误判需要纠正。"),
    "G002": ("疑似标注错误", "田横收齐不是讨伐齐；齐王是田荣之子广。"),
    "G005": ("部分正确", "维翰任枢密使成立；奏置学士不是维翰任职学士。"),
    "G006": ("部分正确", "伊尹作伊训、徂后成立；帝太甲与成汤不是同名关系。"),
    "G007": ("部分正确", "进士属于科举经历；校书郎、拾遗、补阙、翰林学士等为职务。"),
    "G009": ("部分正确", "翟后居温有依据，襄王位于温缺乏依据；子带也是相关主体。"),
    "G010": ("部分正确", "张绣为济族子，不是济之子；出生地祖厉及济任骠骑将军有依据。"),
    "G012": ("待Schema核验", "拟尊鲁为汉宁王不能当作已经获得称号；阎圃与巴西的关系需核验。"),
    "G014": ("疑似标注错误", "戴思远攻取淇门不能标注为出生地；李存儒任刺史有依据。"),
    "G015": ("疑似标注错误", "士孙瑞是完整人名，尚书仆射是职务，实体边界需要修正。"),
    "G016": ("部分正确", "虞任大司马，不能截断为司马；瓒任奋武将军并封蓟侯。"),
    "G020": ("部分正确", "任圜是人物；崧任盐铁判官有依据，其他隶属及管理关系需核验。"),
    "G021": ("疑似标注错误", "攻秦的作战关系方向应统一，原文列举国名与五国数量存在不一致。"),
    "G023": ("疑似标注错误", "出于西突厥不等于出生地；朱邪、沙陀、姓氏关系需要区分。"),
    "G025": ("部分正确", "羲任魏中书令，道昭任魏秘书监；恭文是字，不是名。"),
    "G026": ("部分正确", "举进士不属于任职；贺瑰任梁义成军节度使有依据。"),
    "G027": ("部分正确", "庚丁与帝庚丁是同一人物；庚丁是帝廪辛之弟。"),
    "G028": ("疑似标注错误", "河亶甲与帝河亶甲是同一人物，不能建立兄弟关系。"),
    "G032": ("疑似标注错误", "赵王歇、张耳、黥布涉及简称和封号，不应全部标记为同名关系。")
}

with source.open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

if len(rows) != 19:
    raise ValueError("原始审查组不是19组")

for row in rows:
    group = row["审查组编号"]

    if group not in judgments:
        raise ValueError(f"缺少审查意见：{group}")

    result, reason = judgments[group]

    row["本轮复核建议"] = result
    row["本轮复核依据"] = reason

    # 保留最终人工确认状态
    row["最终人工核验结论"] = "待人工确认"
    row["最终核验依据"] = ""
    row["确认后的正确三元组"] = ""
    row["是否需要修正数据"] = "待确认"

with output.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

print("===== 本轮高风险复核结果保存 =====")
print("审查组:", len(rows))
print("复核编号:", sum(
    len(r["复核编号组"].split(";")) for r in rows
))
print("输出文件:", output)
print("最终人工确认状态: 全部保留待确认")
print("原始文件未修改")
print("训练数据未修改")
print("验收: 通过")
