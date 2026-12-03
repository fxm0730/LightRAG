# BAC-GNN-CRF 独立复现与实验进度

本目录记录本研究第二阶段的 BAC-GNN-CRF 算法复现、领域适配和实验进度。算法复现工作区与 LightRAG/吉林通志知识图谱项目独立，避免影响既有发布成果。

## 当前状态（2026-12-03）

- 独立工作区：`~/bac_gnn_crf_research`
- 计算环境：PyTorch 2.5.1+cu121；CUDA 可用；NVIDIA RTX 3060 Laptop GPU
- 派生数据：Train 1,521、Dev 189、Test 190
- 全量 Token/子词位置映射审计：1,900 条，发现问题 0
- BERT-CRF 小样本拟合验证：8 条样本，F1=1.0；仅为学习能力检查，不是泛化指标
- NER-01 BERT-CRF 正式基线：Epoch 01 已完成训练（761 batches、191 optimizer updates），训练 Loss=0.6662069
- 当前检查点：`pending_epoch_01.pt`，状态 `TRAINED_PENDING_EVALUATION`
- 当前阻塞：Epoch 01 Dev 评价尚未完成；正式检查点尚未完成验收

## 下一步

1. 只读检查评价函数。
2. 从待评价检查点恢复模型并独立完成 Dev 评价。
3. 验收 BERT-CRF 基线。
4. 继续 BAC-CRF 与 BAC-GNN-CRF 复现，再开展领域知识增强实验。

## 数据与模型保护

本仓库不存放原始语料、派生数据集、预训练模型、模型权重、训练检查点或 WSL 虚拟磁盘镜像。请勿将这些大文件或任何凭据提交到 Git。
