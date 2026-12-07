from pathlib import Path
from functools import partial
from datetime import datetime, timezone
from collections import Counter
import hashlib
import json
import math
import random
import sys

import numpy as np
import torch

from torch.utils.data import DataLoader
from transformers import AutoTokenizer

root = Path.cwd()

sys.path.insert(0, str(root / "src"))

from bert_crf_baseline import BertCRF, collate_batch
from ner_training_utils import (
    set_seed,
    build_optimizer,
    build_scheduler,
    train_epoch,
    move_batch,
    constrained_decode,
    invalid_bio_count,
    entity_metrics
)

# ==================================================
# 1. 固定路径与安全检查
# ==================================================

data_dir = (
    root / "datasets/derived"
    / "cclue_ner_bert_aligned_v1_0"
)

model_dir = Path(
    "/mnt/d/bac_model_downloads/bert-base-chinese"
)

baseline_path = root / "src/bert_crf_baseline.py"
utils_path = root / "src/ner_training_utils.py"

smoke_path = (
    root / "experiments/model_validation"
    / "bert_crf_training_smoke_v1_0.json"
)

model_smoke_path = (
    root / "experiments/model_validation"
    / "bert_crf_smoke_test_v1_0.json"
)

utils_report_path = (
    root / "experiments/model_validation"
    / "ner_training_utils_validation_v1_0.json"
)

bert_report_path = (
    root / "experiments/model_validation"
    / "bert_base_chinese_validation.json"
)

report_path = (
    root / "experiments/model_validation"
    / "bert_crf_training_utils_integration_v1_0.json"
)

assert Path(sys.prefix).resolve() == (
    root / ".venv"
).resolve()

assert not report_path.exists(), (
    "本轮报告已存在，禁止覆盖"
)

for p in [
    data_dir,
    model_dir,
    baseline_path,
    utils_path,
    smoke_path,
    model_smoke_path,
    utils_report_path,
    bert_report_path
]:
    assert p.exists(), f"缺少必要成果：{p}"

def sha(p):
    return hashlib.sha256(
        p.read_bytes()
    ).hexdigest()

def read_json(p):
    return json.loads(
        p.read_text(encoding="utf-8-sig")
    )

def read_jsonl(p):
    with p.open(encoding="utf-8") as f:
        return [
            json.loads(line)
            for line in f
            if line.strip()
        ]

# ==================================================
# 2. 复用已验收成果并保护文件
# ==================================================

smoke = read_json(smoke_path)
model_smoke = read_json(model_smoke_path)
utils_report = read_json(utils_report_path)
bert_report = read_json(bert_report_path)

assert smoke["technical_validation"] == "PASS"
assert model_smoke["technical_validation"] == "PASS"
assert isinstance(model_smoke.get("total_parameters"), int)
assert utils_report["technical_validation"] == "PASS"
assert bert_report["technical_validation"] == "PASS"

assert sha(baseline_path) == (
    smoke["source_code_sha256"]
)

assert sha(utils_path) == (
    utils_report["source_code_sha256"]
)

assert smoke["local_weight_sha256"] == sha(
    model_dir / "model.safetensors"
)

assert Path(smoke["dataset_manifest_sha256"] and data_dir / "dataset_manifest.json").is_file()

manifest_path = data_dir / "dataset_manifest.json"
manifest = read_json(manifest_path)

protected = {
    baseline_path: sha(baseline_path),
    utils_path: sha(utils_path),
    smoke_path: sha(smoke_path),
    model_smoke_path: sha(model_smoke_path),
    utils_report_path: sha(utils_report_path),
    bert_report_path: sha(bert_report_path),
    manifest_path: sha(manifest_path),
    model_dir / "model.safetensors":
        sha(model_dir / "model.safetensors")
}

assert protected[manifest_path] == (
    smoke["dataset_manifest_sha256"]
)

for item in manifest["files"]:
    p = data_dir / item["filename"]

    assert p.is_file()
    assert p.stat().st_size == item["bytes"]
    assert sha(p) == item["sha256"]

    protected[p] = sha(p)

mapping_path = data_dir / "label_mapping.json"
alignment_path = data_dir / "alignment_summary.json"

mapping = read_json(mapping_path)
alignment = read_json(alignment_path)

protected[mapping_path] = sha(mapping_path)
protected[alignment_path] = sha(alignment_path)

assert alignment["alignment_validation"] == "PASS"
assert alignment["sample_count"] == 1900
assert alignment["alignment_error_count"] == 0

label_to_id = mapping["label_to_id"]
id_to_label = mapping["id_to_label"]

assert len(id_to_label) == 13
assert label_to_id["O"] == 0

assert all(
    label_to_id[label] == i
    for i, label in enumerate(id_to_label)
)

print("=" * 70)
print("ALG-05.3.4 BERT-CRF真实模型集成验证")
print("=" * 70)

print("原始模型代码：保护通过")
print("统一训练工具：保护通过")
print("预训练权重：完整性通过")
print("对齐数据集：完整性通过")
print("标签映射：通过")

# ==================================================
# 3. 固定实验参数
# ==================================================

seed = 20261203

set_seed(seed)

assert torch.cuda.is_available()

device = torch.device("cuda:0")

torch.cuda.empty_cache()
torch.cuda.reset_peak_memory_stats()

config = {
    "seed": seed,
    "train_samples": 32,
    "dev_samples": 16,
    "batch_size": 2,
    "accumulation_steps": 4,
    "epochs": 1,
    "encoder_lr": 2e-5,
    "head_lr": 1e-3,
    "weight_decay": 0.01,
    "warmup_ratio": 0.1,
    "max_grad_norm": 1.0,
    "dropout": 0.1,
    "decoding": "BIO_constrained_Viterbi",
    "test_set_used": False
}

print("\n实验配置：")
print(json.dumps(config, ensure_ascii=False, indent=2))

# ==================================================
# 4. 只加载训练集和验证集
# ==================================================

train_rows = read_jsonl(data_dir / "train.jsonl")
dev_rows = read_jsonl(data_dir / "dev.jsonl")

assert len(train_rows) == 1521
assert len(dev_rows) == 189

rng = random.Random(seed)

train_selected = rng.sample(
    train_rows, config["train_samples"]
)

dev_selected = rng.sample(
    dev_rows, config["dev_samples"]
)

train_ids = {
    r["sample_id"] for r in train_selected
}

dev_ids = {
    r["sample_id"] for r in dev_selected
}

assert len(train_ids) == 32
assert len(dev_ids) == 16
assert not train_ids.intersection(dev_ids)

for row in train_selected + dev_selected:
    assert len(row["tokens"]) == len(row["label_ids"])
    assert len(row["labels"]) == len(row["label_ids"])

    assert invalid_bio_count(row["labels"]) == 0

print("\n样本抽取：通过")
print("训练样本：32")
print("验证样本：16")
print("训练验证样本交叉：0")
print("Gold BIO合法性：通过")

# ==================================================
# 5. Tokenizer与DataLoader
# ==================================================

tokenizer = AutoTokenizer.from_pretrained(
    str(model_dir),
    local_files_only=True,
    trust_remote_code=False,
    use_fast=True
)

assert tokenizer.pad_token_id is not None

collator = partial(
    collate_batch,
    pad_token_id=tokenizer.pad_token_id
)

generator = torch.Generator()
generator.manual_seed(seed)

train_loader = DataLoader(
    train_selected,
    batch_size=config["batch_size"],
    shuffle=True,
    collate_fn=collator,
    generator=generator,
    num_workers=0
)

dev_loader = DataLoader(
    dev_selected,
    batch_size=config["batch_size"],
    shuffle=False,
    collate_fn=collator,
    num_workers=0
)

assert len(train_loader) == 16
assert len(dev_loader) == 8

print("\nDataLoader：通过")
print("训练批次：", len(train_loader))
print("验证批次：", len(dev_loader))

# ==================================================
# 6. 加载真实BERT-CRF模型
# ==================================================

model = BertCRF(
    model_path=str(model_dir),
    num_labels=len(id_to_label),
    dropout=config["dropout"]
).to(device)

parameter_count = sum(
    p.numel() for p in model.parameters()
)

assert parameter_count == model_smoke["total_parameters"]

assert hasattr(model, "emissions")
assert hasattr(model, "crf")
assert hasattr(model, "classifier")
assert hasattr(model, "bert")

print("\n真实模型加载：通过")
print("模型参数量：", parameter_count)

# ==================================================
# 7. 使用统一训练工具构建优化器
# ==================================================

optimizer = build_optimizer(
    model,
    encoder_lr=config["encoder_lr"],
    head_lr=config["head_lr"],
    weight_decay=config["weight_decay"]
)

scheduler, planned_updates = build_scheduler(
    optimizer,
    batches_per_epoch=len(train_loader),
    accumulation_steps=config["accumulation_steps"],
    epochs=config["epochs"],
    warmup_ratio=config["warmup_ratio"]
)

assert planned_updates == 4

print("\n统一优化器：通过")
print("计划更新次数：", planned_updates)

# ==================================================
# 8. 记录三个关键模块的初始参数
# ==================================================

bert_parameter = next(
    p for name, p in model.bert.named_parameters()
    if "encoder.layer.0.attention.self.query.weight"
    in name
)

tracked = {
    "BERT": bert_parameter,
    "Linear": model.classifier.weight,
    "CRF": model.crf.transitions
}

before_parameters = {
    name: p.detach().cpu().clone()
    for name, p in tracked.items()
}

# ==================================================
# 9. 调用ALG-05.3.3统一训练器
# ==================================================

print("\n开始真实BERT-CRF集成训练")

training_result = train_epoch(
    model=model,
    loader=train_loader,
    optimizer=optimizer,
    scheduler=scheduler,
    device=device,
    accumulation_steps=config["accumulation_steps"],
    max_grad_norm=config["max_grad_norm"]
)

torch.cuda.synchronize()

assert training_result["updates"] == planned_updates
assert training_result["tokens"] > 0
assert math.isfinite(training_result["loss"])

assert len(
    training_result["update_history"]
) == planned_updates

print("\n训练结果：")
print(json.dumps(
    training_result,
    ensure_ascii=False,
    indent=2
))

# ==================================================
# 10. 验证真实模型参数是否发生更新
# ==================================================

parameter_changes = {}

for name, parameter in tracked.items():

    after = parameter.detach().cpu()

    assert torch.isfinite(after).all().item()

    delta = (
        after - before_parameters[name]
    ).abs()

    max_change = float(delta.max())

    assert max_change > 0, (
        f"{name}参数没有发生更新"
    )

    parameter_changes[name] = {
        "updated": True,
        "max_absolute_change": max_change
    }

    print(
        name,
        "真实参数更新：通过",
        max_change
    )

# ==================================================
# 11. 真实模型验证集评价
# ==================================================

model.eval()

gold_sequences = []
pred_sequences = []

dev_loss_sum = 0.0
dev_token_count = 0

for raw_batch in dev_loader:

    batch = move_batch(raw_batch, device)

    with torch.no_grad():

        loss = model(**batch)

        assert torch.isfinite(loss).item()

        token_count = int(
            batch["token_mask"].sum().item()
        )

        dev_loss_sum += (
            float(loss.detach().cpu()) * token_count
        )

        dev_token_count += token_count

        inputs = {
            k: v
            for k, v in batch.items()
            if k != "labels"
        }

        emissions = model.emissions(**inputs)

        assert emissions.shape[:2] == (
            batch["token_mask"].shape
        )

        assert emissions.shape[-1] == len(id_to_label)

        assert torch.isfinite(emissions).all().item()

        decoded = constrained_decode(
            model.crf,
            emissions,
            batch["token_mask"],
            id_to_label
        )

    lengths = (
        batch["token_mask"].sum(dim=1).tolist()
    )

    assert len(decoded) == len(lengths)

    for i, length in enumerate(lengths):

        gold_ids = batch["labels"][i, :length].tolist()

        gold_tags = [
            id_to_label[x] for x in gold_ids
        ]

        pred_tags = [
            id_to_label[x] for x in decoded[i]
        ]

        assert len(gold_tags) == len(pred_tags) == length

        assert invalid_bio_count(gold_tags) == 0
        assert invalid_bio_count(pred_tags) == 0

        gold_sequences.append(gold_tags)
        pred_sequences.append(pred_tags)

assert len(gold_sequences) == 16
assert dev_token_count > 0

def to_jsonable(value):
    """递归转换NumPy/PyTorch对象为标准JSON类型"""

    if isinstance(value, dict):
        return {
            str(to_jsonable(k)): to_jsonable(v)
            for k, v in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [to_jsonable(v) for v in value]

    if hasattr(value, "detach") and hasattr(value, "cpu"):
        return to_jsonable(value.detach().cpu().tolist())

    if type(value).__module__.startswith("numpy"):

        if hasattr(value, "tolist"):
            return value.tolist()

        if hasattr(value, "item"):
            return value.item()

    return value


metrics = entity_metrics(
    gold_sequences,
    pred_sequences
)

metrics["loss"] = dev_loss_sum / dev_token_count

metrics = to_jsonable(metrics)

assert all(
    math.isfinite(float(metrics[k]))
    for k in ["loss", "precision", "recall", "f1"]
)

assert metrics["invalid_bio_transitions"] == 0

print("\n验证集实体级评价：")

print(json.dumps(
    metrics,
    ensure_ascii=False,
    indent=2
))

# ==================================================

# ==================================================
# 11.5 BERT-CRF模型权重持久化与重新加载验证
# ==================================================

checkpoint_dir = root / "checkpoints"

checkpoint_dir.mkdir(
    parents=True,
    exist_ok=True
)

checkpoint_path = (
    checkpoint_dir
    / "ALG_05_3_6_bert_crf.pt"
)

temporary_checkpoint = (
    checkpoint_dir
    / ".ALG_05_3_6_bert_crf.pt.tmp"
)

assert not checkpoint_path.exists(), (
    "检查点已存在，禁止覆盖"
)

assert not temporary_checkpoint.exists(), (
    "临时检查点已存在，禁止覆盖"
)

print("\n开始模型权重持久化")

# 将训练后的模型参数复制到CPU
checkpoint_state = {
    name: parameter.detach().cpu().contiguous()
    for name, parameter in model.state_dict().items()
}

checkpoint_payload = {
    "task": "ALG-05.3.6",
    "model": "BERT-CRF",
    "total_parameters": int(parameter_count),
    "state_dict": checkpoint_state,
    "training_samples": int(len(train_selected)),
    "validation_samples": int(len(dev_selected)),
    "optimizer_updates": int(training_result["updates"]),
    "training_loss": float(training_result["loss"]),
    "test_set_used": False
}

try:

    # 临时文件写入，避免直接生成不完整正式文件
    torch.save(
        checkpoint_payload,
        temporary_checkpoint
    )

    assert temporary_checkpoint.is_file()
    assert temporary_checkpoint.stat().st_size > 0

    # 重新读取检查点
    loaded_checkpoint = torch.load(
        temporary_checkpoint,
        map_location="cpu",
        weights_only=True
    )

    assert loaded_checkpoint["task"] == "ALG-05.3.6"
    assert loaded_checkpoint["model"] == "BERT-CRF"

    loaded_state = loaded_checkpoint["state_dict"]

    assert set(loaded_state) == set(model.state_dict())

    # 严格重新加载模型参数
    model.load_state_dict(
        loaded_state,
        strict=True
    )

    # 逐参数核验重新加载后的模型
    for name, parameter in model.state_dict().items():

        expected = loaded_state[name]

        actual = parameter.detach().cpu()

        assert torch.equal(actual, expected), (
            f"模型参数重新加载不一致：{name}"
        )

    # 所有验证通过后才正式归档
    temporary_checkpoint.replace(checkpoint_path)

except BaseException:

    temporary_checkpoint.unlink(missing_ok=True)

    raise

assert checkpoint_path.is_file()

checkpoint_sha256 = sha(checkpoint_path)

assert checkpoint_path.stat().st_size > 0

print("模型权重保存：通过")
print("模型参数重新加载：通过")
print("逐参数一致性检查：通过")
print("检查点SHA256：", checkpoint_sha256)
print("检查点大小：",
      round(checkpoint_path.stat().st_size / 1024**2, 2),
      "MB")

# 12. GPU显存及文件保护
# ==================================================

peak_memory_mb = round(
    torch.cuda.max_memory_allocated() / 1024**2,
    2
)

torch.cuda.synchronize()

for path, digest in protected.items():

    assert sha(path) == digest, (
        f"受保护文件发生变化：{path}"
    )

print("\nGPU：", torch.cuda.get_device_name(0))
print("峰值已分配显存：", peak_memory_mb, "MB")
print("已有文件SHA256保护：通过")

# ==================================================
# 13. 生成本轮独立验收报告
# ==================================================

report = {
    "task": "ALG-05.3.6",
    "created_at": datetime.now(
        timezone.utc
    ).isoformat(),

    "experiment_type": "real_bert_crf_training_with_checkpoint_persistence",

    "configuration": config,

    "model": "BERT-CRF",
    "model_path": str(model_dir),
    "total_parameters": parameter_count,

    "train_sample_count": len(train_selected),
    "dev_sample_count": len(dev_selected),

    "train_sample_ids": sorted(train_ids),
    "dev_sample_ids": sorted(dev_ids),

    "optimizer_updates": training_result["updates"],
    "training_loss": training_result["loss"],
    "training_tokens": training_result["tokens"],

    "update_history": training_result["update_history"],

    "parameter_changes": parameter_changes,

    "validation_metrics": metrics,

    "bio_constrained_decoding": True,
    "invalid_predicted_bio_transitions": 0,

    "gpu": torch.cuda.get_device_name(0),
    "peak_allocated_gpu_mb": peak_memory_mb,

    "baseline_source_sha256": sha(baseline_path),
    "training_utils_sha256": sha(utils_path),
    "pretrained_weight_sha256": sha(
        model_dir / "model.safetensors"
    ),
    "dataset_manifest_sha256": sha(manifest_path),

    "protected_files_unchanged": True,

    "test_set_used": False,
    "formal_training_executed": False,
    "model_weights_saved": True,
    "checkpoint_path": str(checkpoint_path),
    "checkpoint_sha256": checkpoint_sha256,
    "checkpoint_reload_verified": True,
    "checkpoint_format": "state_dict",
    "dataset_modified": False,
    "baseline_source_modified": False,
    "utility_source_modified": False,

    "technical_validation": "PASS"
}

report = to_jsonable(report)

report_path.parent.mkdir(
    parents=True,
    exist_ok=True
)

created = False

try:

    with report_path.open("x", encoding="utf-8") as f:

        created = True

        json.dump(
            report,
            f,
            ensure_ascii=False,
            indent=2,
            allow_nan=False
        )

    saved = read_json(report_path)

    assert saved == report

except BaseException:

    if created:
        report_path.unlink(missing_ok=True)

    raise

# ==================================================
# 14. 最终质量验收
# ==================================================

print("\n" + "=" * 70)
print("ALG-05.3.4 最终质量验收")
print("=" * 70)

print("真实BERT模型加载：通过")
print("真实CRF模型加载：通过")
print("统一训练器集成：通过")
print("AdamW参数分组：通过")
print("真实BERT参数更新：通过")
print("真实Linear参数更新：通过")
print("真实CRF参数更新：通过")
print("训练器梯度累积：通过")
print("BIO约束Viterbi解码：通过")
print("验证集实体级评价：通过")
print("非法BIO预测转移：0")
print("GPU计算：通过")
print("原始数据保护：通过")
print("模型代码保护：通过")
print("验收报告归档：通过")

print("\n正式全量训练：尚未执行")
print("测试集评价：尚未执行")
print("模型权重保存：尚未执行")

print("\n验收报告：")
print(report_path.resolve())

print("\nALG-05.3.4 完成")
