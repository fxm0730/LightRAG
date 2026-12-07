
from pathlib import Path
import sys
import json
import torch
from torchcrf import CRF

from ner_dataset import (
    PAD, UNK, LABEL2ID, ID2LABEL,
    build_vocab, NERDataset, make_loader
)

base = Path(sys.argv[1])
out = Path(__file__).parent

vocab = build_vocab(base / "train.jsonl")

assert vocab[PAD] == 0
assert vocab[UNK] == 1
assert len(LABEL2ID) == 13

dataset = NERDataset(
    base / "train.jsonl", vocab
)

assert len(dataset) == 1521

loader = make_loader(
    dataset,
    batch_size=16,
    shuffle=False
)

seen = set()
total_tokens = 0
max_length = 0
batch_count = 0

for batch in loader:

    x = batch["input_ids"]
    y = batch["labels"]
    mask = batch["mask"]
    lengths = batch["lengths"]

    assert x.shape == y.shape == mask.shape

    assert x.dtype == torch.long
    assert y.dtype == torch.long
    assert mask.dtype == torch.bool

    assert torch.equal(
        mask.sum(dim=1), lengths
    )

    assert mask[:, 0].all()

    assert (x[~mask] == vocab[PAD]).all()

    assert (y >= 0).all()
    assert (y < len(LABEL2ID)).all()

    for i, sid in enumerate(
        batch["sample_ids"]
    ):

        assert sid not in seen
        seen.add(sid)

        n = int(lengths[i])

        decoded = [
            ID2LABEL[int(label)]
            for label in y[i, :n]
        ]

        assert decoded == batch["tags"][i]

        expected_ids = [
            vocab.get(token, vocab[UNK])
            for token in batch["tokens"][i]
        ]

        assert x[i, :n].tolist() == expected_ids

        max_length = max(max_length, n)

    total_tokens += int(mask.sum())
    batch_count += 1

assert len(seen) == 1521
assert total_tokens == 131042

# 使用训练集批次验证CRF输入接口。
# 随机发射分数仅用于技术测试，
# 不属于模型训练或性能评价。

batch = next(iter(loader))

devices = ["cpu"]

if torch.cuda.is_available():
    devices.append("cuda")

device_results = {}

for device in devices:

    labels = batch["labels"].to(device)
    mask = batch["mask"].to(device)

    crf = CRF(
        len(LABEL2ID),
        batch_first=True
    ).to(device)

    emissions = torch.randn(
        *labels.shape,
        len(LABEL2ID),
        device=device,
        requires_grad=True
    )

    loss = -crf(
        emissions,
        labels,
        mask=mask,
        reduction="mean"
    )

    assert torch.isfinite(loss)

    loss.backward()

    assert emissions.grad is not None
    assert torch.isfinite(emissions.grad).all()

    decoded = crf.decode(
        emissions.detach(),
        mask=mask
    )

    assert [
        len(seq) for seq in decoded
    ] == batch["lengths"].tolist()

    device_results[device] = {
        "CRF前向计算": "通过",
        "CRF反向传播": "通过",
        "CRF解码长度": "通过"
    }

summary = {
    "任务编号": "ALG-04.1",
    "模块": "PyTorch NER数据加载器",
    "词表来源": "仅训练集",
    "词表大小": len(vocab),
    "标签数量": len(LABEL2ID),
    "训练集样本数量": len(seen),
    "训练集Token数量": total_tokens,
    "最大序列长度": max_length,
    "批次数量": batch_count,
    "批大小": 16,
    "设备接口测试": device_results,
    "验证集及测试集样本读取": False,
    "模型训练": False,
    "正式实验": False
}

outputs = {
    "vocab.json": vocab,
    "label2id.json": LABEL2ID,
    "loader_test_summary.json": summary
}

for name, obj in outputs.items():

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

print(json.dumps(
    summary,
    ensure_ascii=False,
    indent=2
))

print("数据加载器技术测试：通过")
