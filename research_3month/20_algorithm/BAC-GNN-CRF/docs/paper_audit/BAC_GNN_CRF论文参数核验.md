# BAC-GNN-CRF论文参数核验档案

论文：
Semantic-enhanced graph neural network for named
entity recognition in ancient Chinese books

期刊：Scientific Reports
年份：2024
DOI：10.1038/s41598-024-68561-x

## 一、模型结构

1. 输入：古汉语句子、词典匹配结果、篇章标题
2. 编码：Bert-Ancient-Chinese
3. 图节点：字符、词语、篇章全局节点
4. 图连接：词语与其包含的字符连接；
   篇章节点与全部字符节点连接
5. 图网络：多头GAT
6. 融合：R = W1H + W2Q
7. 输出：CRF
8. 解码：Viterbi

## 二、待核验参数

| 参数 | 论文记录 | 状态 |
|---|---|---|
| 学习率正文 | 2e-5 | 待核验 |
| 学习率表2 | 0.015 | 待核验 |
| Batch size | 32 | 已提取 |
| 优化器 | SGD | 已提取 |
| Momentum | 0.9 | 已提取 |
| Word embedding | 300 | 待核验适用范围 |
| Word hidden | 400 | 待核验适用范围 |
| Dropout | 0.5 | 待核验 |
| Learning rate decay | 0.05 | 待核验 |
| Gradient clipping | 5.0 | 待核验 |

## 三、待核验的训练细节

1. CRF训练目标及L2正则化。
2. GAT层数。
3. GAT注意力头数。
4. 节点特征初始化。
5. BAC模型具体版本及权重。
6. 词典来源和构建方式。
7. 篇章标题输入方式。
8. 序列截断与Padding。
9. 训练轮数及早停策略。
10. 五次随机种子实验的具体设置。

## 四、数据集

C-CLUE。

论文实体类型：
PER、LOC、OFI、ORG。

本项目需要进一步核验：
JOB与OFI的映射关系。

不得自动修改原始标注。

## 五、实验基线

A0：BAC-CRF
A1：BAC-CRF + 词典
A2：BAC-CRF + 篇章信息
A3：BAC-GNN-CRF

评价指标：
Precision、Recall、Micro-F1。

## 六、数据保护

不修改原始C-CLUE。
不修改吉林通志知识图谱。
不修改V1.1 Schema。
不覆盖已有实验成果。
不将论文结果冒充本项目实验结果。

当前状态：论文技术参数初步提取，
等待逐项核验，尚未开始正式复现训练。
