from pathlib import Path
import csv

base = Path("experiments/data_audit")

spec = base / "schema_v12_formal_design_spec.md"
changes = base / "schema_v12_change_inventory.csv"
tests = base / "schema_v12_validation_cases.csv"

content = """# 东北多民族古代方志知识图谱 Schema V1.2设计规格初稿

## 一、版本定位

V1.2是在V1.1基础上的兼容性扩展。
V1.1保持不变，V1.2目前仅为待验证设计规格。

## 二、参与关系定义

关系名称：参与
英文标识：PARTICIPATED_IN

主体类型候选：
1. 人物（Person）
2. 民族（EthnicGroup）
3. 政权/政治实体（PoliticalEntity）
4. 组织/机构（Organization）

客体类型：
历史事件（HistoricalEvent）

语义：
主体参与特定历史事件。

使用限制：
1. 必须有直接证据或可追溯的研究依据。
2. 不得仅凭同段出现推断参与。
3. 民族群体参与不得推断为所有成员参与。
4. 政权参与不得推断为所有成员参与。
5. 参与角色必须有独立证据。
6. 事件时间与关系有效时间分别记录。

## 三、关系事实模板

保留V1.1原有10个字段：

relation_id
subject_id
predicate
object_id
valid_time
spatial_scope
陈述类别
claim_status
evidence_id
notes

建议增加：

event_participant_role

字段类型：String / Controlled Vocabulary
必填性：可选
适用条件：predicate = PARTICIPATED_IN
其他关系：必须为空

## 四、事件参与角色受控词表

候选标准值：

- 进攻方
- 被攻击方
- 参战方
- 支援方
- 调停方
- 其他
- 不详

使用原则：

1. 角色必须有证据。
2. 不能根据常识推断角色。
3. 原文未明确时使用不详或留空。
4. 参战方用于无法确认更具体角色的情形。
5. 保留原文角色表达及证据。

## 五、质量规则

保留V1.1的V01-V15。

建议新增：

EV01：参与关系客体必须为历史事件。
EV02：参与关系主体必须属于允许的四类实体。
EV03：事件角色字段仅适用于参与关系。
EV04：事件角色必须属于受控词表。
EV05：事件角色必须具备证据支持。
EV06：区分事件发生时间和关系有效时间。
EV07：同一事件允许多个参与主体。
EV08：保留完整文献溯源信息。

## 六、兼容性要求

1. 不删除V1.1任何字段。
2. 不改变原有实体ID。
3. 不改变原有关系ID。
4. 不强制旧关系填写事件角色。
5. 不改变原有关系谓词。
6. 新字段仅对参与关系生效。
7. V04必须依据新版定义域和值域进行校验。
8. 新旧版本数据应能够进行版本识别和追溯。

## 七、测试要求

必须进行：

1. 原有Person参与事件的兼容性测试。
2. PoliticalEntity参与事件的正向测试。
3. Organization参与事件的正向测试。
4. EthnicGroup参与事件的正向测试。
5. 错误主体类型的阻断测试。
6. 错误客体类型的阻断测试。
7. 非参与关系填写事件角色的阻断测试。
8. 非法角色值的阻断测试。
9. 缺少证据的阻断测试。
10. 多主体参与同一事件的测试。
11. V1.1旧数据迁移兼容性测试。
12. 事件时间与关系有效时间独立性测试。

## 八、版本状态

当前状态：设计规格初稿。
尚未通过测试。
不得作为正式Schema V1.2发布。
不得据此自动修改知识图谱。
"""

spec.write_text(content, encoding="utf-8")

change_rows = [
    ["关系类型", "参与", "扩展定义域为四类主体", "待验证"],
    ["关系事实模板", "event_participant_role", "新增可选字段", "待验证"],
    ["受控词表", "事件参与角色", "增加七个候选标准值", "待验证"],
    ["质量规则", "EV01-EV08", "增加事件专项规则", "待验证"],
    ["质量规则", "V04", "同步更新关系端点类型检查", "待验证"],
    ["版本兼容", "V1.1", "保留原字段和原始数据", "待验证"],
]

with changes.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["设计对象", "修改项目", "设计内容", "状态"])
    writer.writerows(change_rows)

test_rows = [
    ["T01", "Person参与事件", "允许", "正向"],
    ["T02", "PoliticalEntity参与事件", "允许", "正向"],
    ["T03", "Organization参与事件", "允许", "正向"],
    ["T04", "EthnicGroup参与事件", "允许", "正向"],
    ["T05", "错误主体类型", "阻断", "反向"],
    ["T06", "客体不是历史事件", "阻断", "反向"],
    ["T07", "非参与关系填写角色", "阻断", "反向"],
    ["T08", "非法角色值", "阻断", "反向"],
    ["T09", "缺少证据", "阻断", "反向"],
    ["T10", "多主体参与同一事件", "允许", "正向"],
    ["T11", "V1.1旧数据", "保持兼容", "兼容"],
    ["T12", "事件时间与关系时间不同", "分别保留", "边界"],
]

with tests.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["测试编号", "测试场景", "预期结果", "测试类型"])
    writer.writerows(test_rows)

print("===== V1.2设计规格初稿生成 =====")
print("设计规格:", spec)
print("修改清单:", changes)
print("测试用例:", tests)
print("修改项目:", len(change_rows))
print("测试用例:", len(test_rows))
print("V1.1未修改")
print("训练数据未修改")
print("正式知识图谱未修改")
print("状态: 待验证")
