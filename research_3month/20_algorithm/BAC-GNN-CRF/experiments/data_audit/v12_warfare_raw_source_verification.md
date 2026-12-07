# V1.2战争关系原始JSON证据核验报告

- 来源交叉核验记录：23
- 原始战争审查记录：18
- 独立来源定位：12
- 跨复核编号共享来源：6

## 一、原始三元组核验结果

- 原始三元组匹配：23条

## 二、逐条来源核验

- R054 | 秦—作战—中山 | train_data.json:1774 | 原始三元组匹配
- R054 | 秦—作战—宋 | train_data.json:980 | 原始三元组匹配
- R054 | 秦—作战—赵 | train_data.json:2568 | 原始三元组匹配
- R054 | 秦—作战—魏 | train_data.json:1055 | 原始三元组匹配
- R054 | 韩—作战—秦 | train_data.json:1465 | 原始三元组匹配
- R054 | 魏—作战—秦 | train_data.json:1522 | 原始三元组匹配
- R089 | 秦—作战—中山 | train_data.json:1774 | 原始三元组匹配
- R089 | 秦—作战—宋 | train_data.json:980 | 原始三元组匹配
- R089 | 秦—作战—赵 | train_data.json:2568 | 原始三元组匹配
- R089 | 秦—作战—魏 | train_data.json:1055 | 原始三元组匹配
- R089 | 韩—作战—秦 | train_data.json:1465 | 原始三元组匹配
- R089 | 魏—作战—秦 | train_data.json:1522 | 原始三元组匹配
- R054 | 宋—作战—秦 | dev_data.json:51 | 原始三元组匹配
- R054 | 宋—作战—秦 | dev_data.json:51 | 原始三元组匹配
- R054 | 秦—作战—韩 | dev_data.json:191 | 原始三元组匹配
- R054 | 秦—作战—韩 | dev_data.json:191 | 原始三元组匹配
- R054 | 秦—作战—齐 | dev_data.json:761 | 原始三元组匹配
- R054 | 秦—作战—齐 | dev_data.json:761 | 原始三元组匹配
- R054 | 赵—作战—秦 | dev_data.json:732 | 原始三元组匹配
- R054 | 赵—作战—秦 | dev_data.json:732 | 原始三元组匹配
- R054 | 齐—作战—秦 | dev_data.json:717 | 原始三元组匹配
- R054 | 齐—作战—秦 | dev_data.json:717 | 原始三元组匹配
- R089 | 中山—作战—秦 | test_data.json:287 | 原始三元组匹配

## 三、跨复核编号共享来源

- train_data.json:1055 | R054;R089
- train_data.json:1465 | R054;R089
- train_data.json:1522 | R054;R089
- train_data.json:1774 | R054;R089
- train_data.json:2568 | R054;R089
- train_data.json:980 | R054;R089

## 四、数据保护

- 仅读取原始JSON。
- 未修改train_data.json。
- 未修改dev_data.json。
- 未修改战争关系原始审查表。
- 未修改V1.1。
- 未修改正式知识图谱。
- 未修改训练数据。

## 五、审核边界

- 原始三元组匹配不代表语义正确。
- ORG类型匹配不代表政治实体类型已经通过Schema审核。
- 同一来源定位不代表独立证据。
- 最终关系方向及事件参与角色仍需人工审核。
