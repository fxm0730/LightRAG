# V1.2真实Schema兼容性审计

- V1.1实体类型：17类
- V1.1关系类型：22类
- V1.1关系事实模板字段：10项

## 一、参与主体核验

- 参与主体实体类型 | EthnicGroup | 存在 | 通过
- 参与主体实体类型 | Organization | 存在 | 通过
- 参与主体实体类型 | Person | 存在 | 通过
- 参与主体实体类型 | PoliticalEntity | 存在 | 通过
- 参与关系客体 | HistoricalEvent | 存在 | 通过
- 参与关系定义域 | 人物 | 人物 | 需要版本扩展
- 事件角色字段 | event_participant_role | 不存在 | 需要版本扩展

## 二、V1.1参与关系原始定义

- 主体：人物
- 客体：历史事件
- 语义：人物参与某历史事件
- 使用限制：不能因同段出现推断参与

## 三、V1.1关系事实模板字段

1. relation_id
2. subject_id
3. predicate
4. object_id
5. valid_time
6. spatial_scope
7. 陈述类别
8. claim_status
9. evidence_id
10. notes

## 四、审计结论

- 实体类型与关系类型读取实际数据行。
- 关系事实模板直接读取字段表头。
- 不将空数据模板误判为缺失工作表。
- V1.1原文件未修改。
- 训练数据未修改。
- 知识图谱未修改。
- V1.2仍为候选设计。

- 明细文件：v12_schema_alignment.csv
