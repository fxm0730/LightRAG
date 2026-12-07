
from pathlib import Path
import json
import sys
import torch

from torch.nn import functional as F

from model import BiLSTMCRF

root = Path(sys.argv[1])
out = Path(__file__).parent

loader_dir = root / "src/ner_data_v1"

sys.path.insert(0, str(loader_dir))

from ner_dataset import (
    NERDataset,
    make_loader,
    LABEL2ID
)

torch.manual_seed(20261203)

if torch.cuda.is_available():
    torch.cuda.manual_seed_all(20261203)

base = root / "datasets/derived/cclue_ner_split_v1_0"

vocab = json.loads(
    (loader_dir / "vocab.json").read_text(
        encoding="utf-8"
    )
)

label2id = json.loads(
    (loader_dir / "label2id.json").read_text(
        encoding="utf-8"
    )
)

assert len(vocab) == 3360
assert len(label2id) == 13
assert label2id == LABEL2ID

# 只复用训练集进行接口测试

dataset = NERDataset(
    base / "train.jsonl",
    vocab
)

loader = make_loader(
    dataset,
    batch_size=16,
    shuffle=False
)

batch = next(iter(loader))

config = {
    "vocab_size": len(vocab),
    "num_labels": len(label2id),
    "embedding_dim": 128,
    "hidden_dim": 128,
    "dropout": 0.2,
    "padding_idx": 0
}

devices = ["cpu"]

if torch.cuda.is_available():
    devices.append("cuda")

results = {}

for device in devices:

    print("\n测试设备：", device)

    model = BiLSTMCRF(
        **config
    ).to(device)

    x = batch["input_ids"].to(device)
    y = batch["labels"].to(device)
    mask = batch["mask"].to(device)

    lengths = batch["lengths"].tolist()

    # 1. 检查输出维度

    model.eval()

    with torch.no_grad():

        scores = model.emissions(x, mask)

        assert scores.shape == (
            x.shape[0],
            x.shape[1],
            len(label2id)
        )

        assert torch.isfinite(scores).all()

        decoded = model.decode(x, mask)

        assert [
            len(seq) for seq in decoded
        ] == lengths

        assert all(
            0 <= label < len(label2id)
            for seq in decoded
            for label in seq
        )

        # 2. 检查额外Padding是否影响有效位置

        padded_x = F.pad(
            x, (0, 8), value=0
        )

        padded_mask = F.pad(
            mask, (0, 8), value=False
        )

        padded_scores = model.emissions(
            padded_x, padded_mask
        )

        assert torch.allclose(
            scores[mask],
            padded_scores[:, :x.shape[1]][mask],
            atol=1e-5,
            rtol=1e-4
        )

        assert model.decode(
            padded_x,
            padded_mask
        ) == decoded

        # 3. 检查填充标签是否影响CRF损失

        altered_y = y.clone()

        altered_y[~mask] = (
            len(label2id) - 1
        )

        loss_a = model(x, mask, y)

        loss_b = model(
            x, mask, altered_y
        )

        assert torch.allclose(
            loss_a,
            loss_b,
            atol=1e-6,
            rtol=1e-5
        )

    # 4. 检查完整模型梯度传播
    # 不创建优化器，不更新模型参数

    model.train()

    model.zero_grad(set_to_none=True)

    loss = model(x, mask, y)

    assert torch.isfinite(loss)

    loss.backward()

    gradients = {}

    for name, parameter in model.named_parameters():

        if not parameter.requires_grad:
            continue

        assert parameter.grad is not None, name

        assert torch.isfinite(
            parameter.grad
        ).all(), name

        gradients[name] = float(
            parameter.grad.norm().item()
        )

    assert any(
        value > 0
        for value in gradients.values()
    )

    assert (
        model.embedding.weight.grad[0] == 0
    ).all()

    parameter_count = sum(
        p.numel()
        for p in model.parameters()
    )

    results[device] = {
        "输入张量形状": list(x.shape),
        "输出张量形状": list(scores.shape),
        "模型参数数量": parameter_count,
        "技术测试损失": float(loss.item()),
        "前向计算": "通过",
        "反向传播": "通过",
        "序列解码长度": "通过",
        "Padding隔离": "通过",
        "填充标签损失隔离": "通过",
        "梯度有限性": "通过",
        "Padding嵌入梯度保护": "通过",
        "梯度范数": gradients
    }

    print(json.dumps(
        results[device],
        ensure_ascii=False,
        indent=2
    ))

summary = {
    "任务编号": "ALG-05.1",
    "模型名称": "BiLSTM-CRF",
    "模型定位": "轻量级补充对照模型",
    "模型配置": config,
    "随机种子": 20261203,
    "技术测试结果": results,
    "使用训练集": True,
    "读取验证集样本": False,
    "读取测试集样本": False,
    "执行反向传播技术测试": True,
    "优化器参数更新次数": 0,
    "正式模型训练": False,
    "正式性能评价": False,
    "BAC-GNN-CRF完整模型": False
}

for name, obj in {
    "model_config.json": config,
    "model_test_summary.json": summary
}.items():

    p = out / name

    p.write_text(
        json.dumps(
            obj,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    assert json.loads(
        p.read_text(encoding="utf-8")
    ) == obj

print("\n基础对照模型技术测试：通过")
