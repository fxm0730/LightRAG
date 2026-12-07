
from pathlib import Path
from collections import Counter
from datetime import datetime
import sys
import json
import hashlib
import random
import math
import os
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
import torch

from transformers import get_linear_schedule_with_warmup

sys.path.insert(0, str(ROOT / "src"))
from bac_crf_model import BacCRF, collate_batch
from src.ner_training_utils import (
    constrained_decode,
    entity_metrics
)

DATA = ROOT / "datasets/derived/cclue_ner_bac_aligned_v1_0"
MODEL = Path("/mnt/d/bac_model_downloads/bert-ancient-chinese-safetensors")
OUT = ROOT / "experiments/NER_02_bac_crf_v1_0"

CONFIG = {
    "experiment_id": "NER-02",
    "model": "BAC-CRF",
    "seed": 20261203,
    "epochs": 10,
    "batch_size": 2,
    "gradient_accumulation_steps": 4,
    "encoder_lr": 2e-5,
    "head_lr": 1e-3,
    "weight_decay": 0.01,
    "warmup_ratio": 0.1,
    "dropout": 0.1,
    "max_grad_norm": 1.0,
    "early_stopping_patience": 3,
    "train_samples": 1521,
    "dev_samples": 189,
    "selection_metric": "dev_entity_micro_f1",
    "initialization": str(MODEL),
    "test_set_used": False
}

def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024**2), b""):
            h.update(block)
    return h.hexdigest()

def normal(x):
    if isinstance(x, dict):
        return {str(k): normal(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [normal(v) for v in x]
    if isinstance(x, np.ndarray):
        return normal(x.tolist())
    if isinstance(x, np.generic):
        return x.item()
    return x

def atomic_json(path, obj):
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(
            normal(obj), f,
            ensure_ascii=False,
            indent=2,
            allow_nan=False
        )
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)

def atomic_checkpoint(path, obj):
    assert not path.exists(), f"禁止覆盖检查点: {path}"
    tmp = path.with_suffix(".pt.tmp")
    with tmp.open("wb") as f:
        torch.save(obj, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)

def read_rows(path, split, expected):
    rows = [
        json.loads(line)
        for line in path.read_text(
            encoding="utf-8"
        ).splitlines()
        if line.strip()
    ]
    assert len(rows) == expected
    assert all(r["split"] == split for r in rows)
    assert len({r["sample_id"] for r in rows}) == expected
    return rows

def main():

    print("=" * 70)
    print("ALG-06.5.3 NER-02 BAC-CRF正式基线训练")
    print("=" * 70)

    # 1. 固定数据与代码版本

    expected_hashes = {'train.jsonl': '0ff049b9fc46711a57b33b784947f6de9f39579ccf7af73ffd46e6bb3094a169', 'dev.jsonl': 'c4e76b6182021ca5855d74ac55d65186cf40b59e4cbc3878526cd171864617e9', 'encoding_manifest.json': '38d5b46d5000090597dbd5cfcfcb00af9be81293a7d915b8b68f354011df128f'}

    for name, digest in expected_hashes.items():
        assert sha(DATA / name) == digest, name

    protected_paths = [
        DATA / "train.jsonl",
        DATA / "dev.jsonl",
        DATA / "encoding_manifest.json",
        MODEL / "model.safetensors",
        MODEL / "config.json",
        ROOT / "src/bert_crf_baseline.py",
        ROOT / "src/ner_training_utils.py",
        ROOT / "src/bac_crf_model.py",
        ROOT / "experiments/train_ner01_bert_crf_v1_1.py",
        ROOT / "experiments/model_validation/bac_crf_model_validation_v1_0.json",
        Path(__file__).resolve()
    ]

    protected = {
        str(p): sha(p) for p in protected_paths
    }

    # 2. 初始化随机种子

    seed = CONFIG["seed"]

    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)

    assert torch.cuda.is_available(), "CUDA不可用"

    torch.cuda.manual_seed_all(seed)

    device = torch.device("cuda")

    torch.backends.cudnn.benchmark = False

    print("GPU:", torch.cuda.get_device_name(0))

    # 3. 加载Train和Dev，不读取Test

    train_rows = read_rows(
        DATA / "train.jsonl", "train", 1521
    )

    dev_rows = read_rows(
        DATA / "dev.jsonl", "dev", 189
    )

    train_ids = {r["sample_id"] for r in train_rows}
    dev_ids = {r["sample_id"] for r in dev_rows}

    assert train_ids.isdisjoint(dev_ids)

    train_groups = {r["source_group"] for r in train_rows}
    dev_groups = {r["source_group"] for r in dev_rows}

    assert train_groups.isdisjoint(dev_groups)

    mapping = json.loads(
        (DATA / "encoding_manifest.json").read_text(
            encoding="utf-8"
        )
    )["label_to_id"]

    assert len(mapping) == 13

    id_to_label = {
        int(index): label
        for label, index in mapping.items()
    }

    assert set(id_to_label) == set(range(13))

    id_to_label = [
        id_to_label[i] for i in range(13)
    ]

    assert len(id_to_label) == 13
    assert len(set(id_to_label)) == 13
    assert id_to_label[0] == "O"
    assert "O" in id_to_label

    print("BIO标签列表:", id_to_label)

    print("Train:", len(train_rows))
    print("Dev:", len(dev_rows))
    print("Train/Dev章节组互斥：通过")
    print("Test：未读取")

    # 4. 从原始预训练模型初始化

    model = BacCRF(
        model_path=str(MODEL),
        num_labels=13,
        dropout=CONFIG["dropout"]
    ).to(device)

    encoder_params = []
    head_params = []

    for name, param in model.named_parameters():
        if not param.requires_grad:
            continue

        if name.startswith("bert."):
            encoder_params.append(param)
        else:
            head_params.append(param)

    assert encoder_params
    assert head_params

    grouped_ids = [
        id(p)
        for p in encoder_params + head_params
    ]

    expected_ids = {
        id(p)
        for p in model.parameters()
        if p.requires_grad
    }

    assert len(grouped_ids) == len(set(grouped_ids))
    assert set(grouped_ids) == expected_ids

    print("优化器参数分组：PASS")
    print("BAC参数量:",
          sum(p.numel() for p in encoder_params))
    print("Head参数量:",
          sum(p.numel() for p in head_params))

    optimizer = torch.optim.AdamW(
        [
            {
                "params": encoder_params,
                "lr": CONFIG["encoder_lr"]
            },
            {
                "params": head_params,
                "lr": CONFIG["head_lr"]
            }
        ],
        weight_decay=CONFIG["weight_decay"]
    )

    batch_size = CONFIG["batch_size"]
    accumulation = CONFIG["gradient_accumulation_steps"]

    batches_per_epoch = math.ceil(
        len(train_rows) / batch_size
    )

    updates_per_epoch = math.ceil(
        batches_per_epoch / accumulation
    )

    total_updates = updates_per_epoch * CONFIG["epochs"]

    scheduler = get_linear_schedule_with_warmup(
        optimizer,
        num_warmup_steps=int(
            total_updates * CONFIG["warmup_ratio"]
        ),
        num_training_steps=total_updates
    )

    # 5. 实验目录与版本锁定

    OUT.mkdir(parents=True, exist_ok=True)

    config_path = OUT / "experiment_config.json"

    manifest = {
        "config": CONFIG,
        "protected_sha256": protected,
        "torch_version": str(torch.__version__),
        "cuda_version": torch.version.cuda,
        "updates_per_epoch": updates_per_epoch,
        "total_planned_updates": total_updates,
        "data_status": "chapter_group_development_baseline"
    }

    if config_path.exists():
        old = json.loads(
            config_path.read_text(encoding="utf-8")
        )
        assert old == manifest, "实验版本发生变化，停止恢复"
    else:
        atomic_json(config_path, manifest)

    final_path = OUT / "final_summary.json"

    if final_path.exists():
        print("正式训练结果已存在，禁止重复训练")
        print(final_path.read_text(encoding="utf-8"))
        return

    # 6. 断点恢复

    history = []
    best_f1 = -1.0
    best_epoch = 0
    stale_epochs = 0
    global_step = 0
    start_epoch = 1

    saved = sorted(OUT.glob("epoch_*.pt"))

    if saved:

        latest = saved[-1]

        state = torch.load(
            latest,
            map_location="cpu",
            weights_only=True
        )

        assert state["manifest"] == manifest

        model.load_state_dict(
            state["model_state_dict"],
            strict=True
        )

        optimizer.load_state_dict(
            state["optimizer_state_dict"]
        )

        scheduler.load_state_dict(
            state["scheduler_state_dict"]
        )

        history = state["history"]
        best_f1 = state["best_f1"]
        best_epoch = state["best_epoch"]
        stale_epochs = state["stale_epochs"]
        global_step = state["global_step"]
        start_epoch = state["epoch"] + 1

        random.setstate(state["python_rng"])

        n = state["numpy_rng"]

        np.random.set_state((
            n[0],
            np.array(n[1], dtype=np.uint32),
            n[2], n[3], n[4]
        ))

        torch.set_rng_state(state["torch_rng"])
        torch.cuda.set_rng_state_all(state["cuda_rng"])

        del state

        print("断点恢复:", latest.name)
        print("下一训练轮次:", start_epoch)

    else:
        print("首次正式训练：原始BAC权重初始化")

    pending_files = sorted(
        OUT.glob("pending_epoch_*.pt")
    )

    unresolved = [
        p for p in pending_files
        if not (
            OUT / p.name.replace("pending_", "", 1)
        ).exists()
    ]

    assert len(unresolved) <= 1, (
        "存在多个未完成评价检查点"
    )

    resume_pending = None

    if unresolved:

        pending = unresolved[0]

        state = torch.load(
            pending,
            map_location="cpu",
            weights_only=True
        )

        assert state["manifest"] == manifest
        assert state["status"] == (
            "TRAINED_PENDING_EVALUATION"
        )
        assert state["epoch"] == start_epoch
        assert state["global_step"] == (
            start_epoch * updates_per_epoch
        )
        assert state["train_samples_seen"] == len(train_rows)
        assert state["history"] == history
        assert state["best_epoch"] == best_epoch
        assert state["best_f1"] == best_f1
        assert state["stale_epochs"] == stale_epochs

        model.load_state_dict(
            state["model_state_dict"],
            strict=True
        )

        optimizer.load_state_dict(
            state["optimizer_state_dict"]
        )

        scheduler.load_state_dict(
            state["scheduler_state_dict"]
        )

        global_step = state["global_step"]

        random.setstate(state["python_rng"])

        n = state["numpy_rng"]

        np.random.set_state((
            n[0],
            np.array(n[1], dtype=np.uint32),
            n[2], n[3], n[4]
        ))

        torch.set_rng_state(state["torch_rng"])
        torch.cuda.set_rng_state_all(state["cuda_rng"])

        resume_pending = {
            "epoch": state["epoch"],
            "train_loss": state["train_loss"],
            "train_samples_seen": state["train_samples_seen"],
            "elapsed_seconds": state["elapsed_seconds"],
            "peak_gpu_memory_mb": state["peak_gpu_memory_mb"]
        }

        del state

        print("待评价检查点恢复:", pending.name)
        print("已完成训练的轮次不会重复训练")

    def make_batch(rows):
        batch = collate_batch(rows, pad_token_id=0)
        return {
            k: v.to(device)
            if torch.is_tensor(v) else v
            for k, v in batch.items()
        }

    # 7. 完整Dev集评价

    def evaluate():

        model.eval()

        gold_sequences = []
        pred_sequences = []
        pred_counts = Counter()

        total_loss = 0.0
        total_tokens = 0

        with torch.inference_mode():

            for start in range(0, len(dev_rows), batch_size):

                rows = dev_rows[start:start + batch_size]
                batch = make_batch(rows)

                emissions = model.emissions(
                    batch["input_ids"],
                    batch["attention_mask"],
                    batch["token_type_ids"],
                    batch["first_positions"],
                    batch["token_mask"]
                )

                assert torch.isfinite(emissions).all()

                loss = -model.crf(
                    emissions,
                    batch["labels"],
                    mask=batch["token_mask"].bool(),
                    reduction="sum"
                )

                total_loss += float(loss.item())

                total_tokens += int(
                    batch["token_mask"].sum().item()
                )

                decoded = constrained_decode(
                    model.crf,
                    emissions,
                    batch["token_mask"],
                    id_to_label
                )

                for row, ids in zip(rows, decoded):

                    gold = row["labels"]

                    pred = [
                        id_to_label[int(x)] for x in ids
                    ]

                    assert len(gold) == len(pred)

                    gold_sequences.append(gold)
                    pred_sequences.append(pred)
                    pred_counts.update(pred)

        assert len(gold_sequences) == len(dev_rows)

        metrics = normal(
            entity_metrics(gold_sequences, pred_sequences)
        )

        metrics["loss"] = total_loss / total_tokens
        metrics["prediction_distribution"] = dict(pred_counts)

        assert metrics["invalid_bio_transitions"] == 0

        for key in ["loss", "precision", "recall", "f1"]:
            assert math.isfinite(float(metrics[key]))

        return metrics

    # 8. 正式训练前评价接口验证

    if not saved and resume_pending is None:

        print("\n正式训练前Dev评价接口验证")

        preflight = evaluate()

        atomic_json(
            OUT / "preflight_evaluation.json",
            {
                "status": "PASS",
                "dev_samples": len(dev_rows),
                "test_set_used": False,
                "metrics": preflight
            }
        )

        print("完整Dev评价接口：通过")
        print("初始Dev F1:", preflight["f1"])
        print("初始Dev Loss:", preflight["loss"])
        print("BIO非法转移:",
              preflight["invalid_bio_transitions"])

    # 8. 正式全量训练

    for epoch in range(start_epoch, CONFIG["epochs"] + 1):

        if stale_epochs >= CONFIG["early_stopping_patience"]:
            break

        if (
            resume_pending is not None
            and resume_pending["epoch"] == epoch
        ):

            pending_path = OUT / f"pending_epoch_{epoch:02d}.pt"

            assert pending_path.is_file()

            train_loss = resume_pending["train_loss"]
            seen_samples = resume_pending["train_samples_seen"]
            prior_elapsed = resume_pending["elapsed_seconds"]
            prior_peak = resume_pending["peak_gpu_memory_mb"]

            epoch_start = time.time()

            torch.cuda.reset_peak_memory_stats()

            print("跳过已完成训练，恢复Dev评价:", epoch)

            resume_pending = None

        else:

            model.train()

            order = list(range(len(train_rows)))
            random.shuffle(order)

            assert len(set(order)) == len(train_rows)

            epoch_start = time.time()

            loss_sum = 0.0
            token_sum = 0
            window_tokens = 0
            seen_samples = 0

            torch.cuda.reset_peak_memory_stats()

            optimizer.zero_grad(set_to_none=True)

            for batch_index, start in enumerate(
                range(0, len(order), batch_size), start=1
            ):

                rows = [
                    train_rows[i]
                    for i in order[start:start + batch_size]
                ]

                batch = make_batch(rows)

                tokens = int(
                    batch["token_mask"].sum().item()
                )

                assert tokens > 0

                loss = model(**batch)

                assert loss.ndim == 0
                assert torch.isfinite(loss).item()

                # 按有效Token数量进行梯度累积，
                # 避免最后不足4个批次时梯度缩放错误。
                (loss * tokens).backward()

                loss_sum += float(loss.item()) * tokens
                token_sum += tokens
                window_tokens += tokens
                seen_samples += len(rows)

                should_update = (
                    batch_index % accumulation == 0
                    or batch_index == batches_per_epoch
                )

                if should_update:

                    for param in model.parameters():
                        if param.grad is not None:
                            param.grad.div_(window_tokens)

                    torch.nn.utils.clip_grad_norm_(
                        model.parameters(),
                        max_norm=CONFIG["max_grad_norm"],
                        error_if_nonfinite=True
                    )

                    optimizer.step()
                    scheduler.step()

                    optimizer.zero_grad(set_to_none=True)

                    window_tokens = 0
                    global_step += 1

                if (
                    batch_index % 100 == 0
                    or batch_index == batches_per_epoch
                ):
                    print(
                        f"Epoch {epoch:02d} | "
                        f"Batch {batch_index}/{batches_per_epoch} | "
                        f"Loss={loss_sum/token_sum:.6f} | "
                        f"GlobalStep={global_step}",
                        flush=True
                    )

            assert seen_samples == len(train_rows)
            assert window_tokens == 0
            assert global_step == epoch * updates_per_epoch

            # 9. 每轮完整验证前保存训练状态

            pending_path = OUT / f"pending_epoch_{epoch:02d}.pt"

            if not pending_path.exists():

                n = np.random.get_state()

                pending_state = {
                    "manifest": manifest,
                    "epoch": epoch,
                    "global_step": global_step,
                    "model_state_dict": model.state_dict(),
                    "optimizer_state_dict": optimizer.state_dict(),
                    "scheduler_state_dict": scheduler.state_dict(),
                    "history": history,
                    "best_f1": best_f1,
                    "best_epoch": best_epoch,
                    "stale_epochs": stale_epochs,
                    "python_rng": random.getstate(),
                    "numpy_rng": (
                        n[0], n[1].tolist(),
                        n[2], n[3], n[4]
                    ),
                    "torch_rng": torch.get_rng_state(),
                    "cuda_rng": torch.cuda.get_rng_state_all(),
                    "train_loss": loss_sum / token_sum,
                    "train_samples_seen": seen_samples,
                    "elapsed_seconds": round(
                        time.time() - epoch_start, 2
                    ),
                    "peak_gpu_memory_mb": round(
                        torch.cuda.max_memory_allocated() / 1024**2, 2
                    ),
                    "status": "TRAINED_PENDING_EVALUATION"
                }

                atomic_checkpoint(
                    pending_path,
                    pending_state
                )

                del pending_state

                print("评价前训练状态已保存:",
                      pending_path.name, flush=True)

            else:
                raise RuntimeError(
                    f"存在待评价检查点，请先恢复评价: {pending_path}"
                )


            train_loss = loss_sum / token_sum
            prior_elapsed = 0.0
            prior_peak = 0.0

        metrics = evaluate()

        f1 = float(metrics["f1"])

        improved = f1 > best_f1

        if improved:
            best_f1 = f1
            best_epoch = epoch
            stale_epochs = 0
        else:
            stale_epochs += 1

        item = {
            "epoch": epoch,
            "global_step": global_step,
            "train_loss": train_loss,
            "train_samples_seen": seen_samples,
            "dev_metrics": metrics,
            "best_f1": best_f1,
            "best_epoch": best_epoch,
            "stale_epochs": stale_epochs,
            "elapsed_seconds": round(
                prior_elapsed + time.time() - epoch_start, 2
            ),
            "peak_gpu_memory_mb": round(
                max(prior_peak, torch.cuda.max_memory_allocated() / 1024**2), 2
            )
        }

        history.append(item)

        # 10. 保存完整可恢复检查点

        n = np.random.get_state()

        state = {
            "manifest": manifest,
            "epoch": epoch,
            "global_step": global_step,
            "model_state_dict": model.state_dict(),
            "optimizer_state_dict": optimizer.state_dict(),
            "scheduler_state_dict": scheduler.state_dict(),
            "history": history,
            "best_f1": best_f1,
            "best_epoch": best_epoch,
            "stale_epochs": stale_epochs,
            "python_rng": random.getstate(),
            "numpy_rng": (
                n[0], n[1].tolist(), n[2], n[3], n[4]
            ),
            "torch_rng": torch.get_rng_state(),
            "cuda_rng": torch.cuda.get_rng_state_all()
        }

        checkpoint_path = OUT / f"epoch_{epoch:02d}.pt"

        atomic_checkpoint(checkpoint_path, state)

        del state

        assert checkpoint_path.is_file()
        assert checkpoint_path.stat().st_size > 0

        pending_path.unlink()

        print("正式检查点已保存，临时状态已清理")

        atomic_json(OUT / "training_history.json", history)

        atomic_json(
            OUT / "best_model.json",
            {
                "epoch": best_epoch,
                "dev_f1": best_f1,
                "checkpoint": f"epoch_{best_epoch:02d}.pt"
            }
        )

        print("\n" + "=" * 65)
        print("Epoch:", epoch)
        print("Train Loss:", item["train_loss"])
        print("Dev Loss:", metrics["loss"])
        print("Dev Precision:", metrics["precision"])
        print("Dev Recall:", metrics["recall"])
        print("Dev F1:", metrics["f1"])
        print("Best F1:", best_f1)
        print("Best Epoch:", best_epoch)
        print("检查点:", checkpoint_path.name)
        print("断点保存：完成")
        print("=" * 65, flush=True)

    # 11. 原始文件保护与最终报告

    for path, digest in protected.items():
        assert sha(Path(path)) == digest, path

    assert history
    assert best_epoch > 0

    best_path = OUT / f"epoch_{best_epoch:02d}.pt"

    assert best_path.is_file()

    summary = {
        "task": "ALG-06.5.3",
        "experiment_id": "NER-02",
        "execution_status": "COMPLETED",
        "completed_at": datetime.now().isoformat(),
        "completed_epochs": len(history),
        "global_step": global_step,
        "best_epoch": best_epoch,
        "best_dev_f1": best_f1,
        "best_checkpoint": str(best_path),
        "best_checkpoint_sha256": sha(best_path),
        "best_dev_metrics": history[best_epoch-1]["dev_metrics"],
        "early_stopped": len(history) < CONFIG["epochs"],
        "protected_files_verified": True,
        "test_set_used": False,
        "data_status": "chapter_group_development_baseline",
        "history": history
    }

    atomic_json(final_path, summary)

    assert json.loads(
        final_path.read_text(encoding="utf-8")
    ) == normal(summary)

    print("\n" + "=" * 70)
    print("NER-02正式基线训练完成")
    print("=" * 70)

    print("完成Epoch:", len(history))
    print("最佳Epoch:", best_epoch)
    print("最佳Dev F1:", best_f1)
    print("最佳模型:", best_path)
    print("最终报告:", final_path)
    print("原始文件保护：通过")
    print("Test集：未使用")

if __name__ == "__main__":
    main()
