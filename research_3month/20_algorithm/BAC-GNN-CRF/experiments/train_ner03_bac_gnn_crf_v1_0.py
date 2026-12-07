"""NER-03: experimental train-derived lexicon BAC-GNN-CRF."""

from pathlib import Path
import argparse
import hashlib
import json
import math
import os
import random
import shutil
import sys
import tempfile

import numpy as np
import torch

from transformers import get_linear_schedule_with_warmup

from seqeval.metrics import precision_score
from seqeval.metrics import recall_score
from seqeval.metrics import f1_score
from seqeval.scheme import IOB2

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from bac_gnn_crf_model_v1_0 import (
    BacGnnCRF,
    collate_graph_batch,
    move_joint_batch,
    sha256
)

from bac_gnn_batch_v1_0 import load_jsonl
from src.ner_training_utils import constrained_decode

DATA = ROOT / (
    "datasets/derived/cclue_ner_bac_aligned_v1_0"
)

GRAPHS = ROOT / (
    "datasets/derived/"
    "cclue_sentence_graph_experimental_v1_0"
)

JOINT_REPORT = ROOT / (
    "experiments/model_validation/"
    "alg_07_6_7_joint_model_validation_v1_0.json"
)

OUT = ROOT / (
    "experiments/NER_03_bac_gnn_crf_contextual_v1_0"
)

CONFIG = {
    "experiment_id": "NER-03",
    "variant": "TRAIN_DERIVED_LEXICON_CONTEXTUAL",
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
    "patience": 3,
    "graph_dim": 128,
    "heads": 4,
    "num_labels": 13,
    "selection_metric": "dev_entity_micro_f1",
    "external_embeddings": False,
    "chapter_nodes": False,
    "test_set_used": False
}


def seed_all(seed):

    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


def read_json(path):

    return json.loads(
        path.read_text(encoding="utf-8")
    )


# ==================================================
# 1. Immutable input provenance
# ==================================================

def load_provenance():

    report = read_json(JOINT_REPORT)

    assert report["validation"] == "PASS"
    assert report["end_to_end_backward"] == "PASS"

    protected = {}

    for name, digest in (
        report["protected_input_sha256"].items()
    ):

        path = Path(name)

        if not path.is_absolute():
            path = ROOT / path

        assert sha256(path) == digest, path
        protected[str(path)] = digest

    joint_source = (
        ROOT / "src/bac_gnn_crf_model_v1_0.py"
    )

    assert sha256(joint_source) == (
        report["module_sha256"]
    )

    protected[str(joint_source)] = (
        report["module_sha256"]
    )

    protected[str(JOINT_REPORT)] = sha256(
        JOINT_REPORT
    )

    graph_summary = read_json(
        GRAPHS / "graph_build_summary.json"
    )

    assert graph_summary["validation"] == "PASS"
    assert graph_summary["chapter_nodes_enabled"] == 0
    assert graph_summary["train_group_exclusion"] is True
    assert graph_summary["dev_lexicon_source"] == "train_only"

    manifest = read_json(
        DATA / "encoding_manifest.json"
    )

    assert manifest["model_id"] == (
        "Jihuai/bert-ancient-chinese"
    )

    model_path = Path(manifest["model_path"])

    assert model_path == Path(
        "/mnt/d/bac_model_downloads/"
        "bert-ancient-chinese-safetensors"
    )

    label_mapping = manifest["label_to_id"]

    assert sorted(label_mapping.values()) == list(range(13))

    id_to_label = [
        name
        for name, index in sorted(
            label_mapping.items(),
            key=lambda item: item[1]
        )
    ]

    return (
        protected,
        graph_summary,
        model_path,
        id_to_label
    )


# ==================================================
# 2. Paired sequence and graph dataset
# ==================================================

def load_split(split, graph_summary):

    if split not in ("train", "dev"):
        raise ValueError("Unsupported split")

    row_path = DATA / f"{split}.jsonl"
    graph_path = GRAPHS / f"{split}_graphs.jsonl"

    expected_rows = 1521 if split == "train" else 189

    assert sha256(row_path) == (
        graph_summary["input_sha256"][
            str(row_path.relative_to(ROOT))
        ]
    )

    assert sha256(graph_path) == (
        graph_summary["output_sha256"][
            graph_path.name
        ]
    )

    rows = load_jsonl(row_path)
    records = load_jsonl(graph_path)

    assert len(rows) == len(records) == expected_rows

    row_ids = {r["sample_id"] for r in rows}

    graph_map = {
        r["sample_id"]: r
        for r in records
    }

    assert len(row_ids) == expected_rows
    assert len(graph_map) == expected_rows
    assert row_ids == set(graph_map)

    pairs = []

    for row in rows:

        record = graph_map[row["sample_id"]]

        assert row["split"] == record["split"] == split

        assert row["source_group"] == record["source_group"]

        assert row["tokens"] == record["tokens"]

        assert record["chapter_node_enabled"] is False

        assert len(row["tokens"]) == len(row["label_ids"])

        pairs.append((row, record))

    return pairs


def make_batch(pairs, device):

    rows = [item[0] for item in pairs]
    records = [item[1] for item in pairs]

    return move_joint_batch(
        collate_graph_batch(rows, records),
        device
    )


def make_model(model_path, device):

    return BacGnnCRF(
        model_path=str(model_path),
        num_labels=CONFIG["num_labels"],
        dropout=CONFIG["dropout"],
        graph_dim=CONFIG["graph_dim"],
        heads=CONFIG["heads"]
    ).to(device)


# ==================================================
# 3. Optimizer and scheduler
# ==================================================

def build_optimizer(model):

    encoder = []
    head = []

    for name, parameter in model.named_parameters():

        if not parameter.requires_grad:
            continue

        if name.startswith("bert."):
            encoder.append(parameter)
        else:
            head.append(parameter)

    assert encoder and head

    selected = encoder + head

    expected = [
        p for p in model.parameters()
        if p.requires_grad
    ]

    assert len(selected) == len(expected)

    assert len({id(p) for p in selected}) == len(expected)

    return torch.optim.AdamW(
        [
            {
                "params": encoder,
                "lr": CONFIG["encoder_lr"]
            },
            {
                "params": head,
                "lr": CONFIG["head_lr"]
            }
        ],
        weight_decay=CONFIG["weight_decay"]
    )


# ==================================================
# 4. Token-weighted gradient accumulation
# ==================================================

def train_window(
    model,
    optimizer,
    scheduler,
    microbatches,
    device
):

    assert microbatches

    total_tokens = sum(
        len(row["label_ids"])
        for pairs in microbatches
        for row, record in pairs
    )

    assert total_tokens > 0

    optimizer.zero_grad(set_to_none=True)

    loss_sum = 0.0
    lexical_nodes = 0

    for pairs in microbatches:

        batch = make_batch(pairs, device)

        tokens = int(
            batch["token_mask"].sum().item()
        )

        lexical_nodes += (
            batch["graph_batch"][
                "lexical_node_index"
            ].numel()
        )

        loss = model(**batch)

        if not torch.isfinite(loss):
            raise RuntimeError("Non-finite training loss")

        # CRF already returns token_mean loss.
        # Normalize once using the entire window.

        (
            loss * (tokens / total_tokens)
        ).backward()

        loss_sum += float(loss.detach().item()) * tokens

    missing = []

    for name, parameter in model.named_parameters():

        if not parameter.requires_grad:
            continue

        if parameter.grad is None:

            if (
                lexical_nodes == 0
                and name.startswith(
                    "graph_encoder.lexical_projection."
                )
            ):
                missing.append(name)
                continue

            raise RuntimeError(
                "Unexpected missing gradient: " + name
            )

    if lexical_nodes == 0:

        assert len(missing) == len(list(
            model.graph_encoder
            .lexical_projection.parameters()
        ))

    grad_norm = torch.nn.utils.clip_grad_norm_(
        model.parameters(),
        CONFIG["max_grad_norm"],
        error_if_nonfinite=True
    )

    optimizer.step()
    scheduler.step()

    optimizer.zero_grad(set_to_none=True)

    return {
        "loss_sum": loss_sum,
        "tokens": total_tokens,
        "lexical_nodes": lexical_nodes,
        "gradient_norm": float(grad_norm.item()),
        "expected_missing_gradients": missing
    }


# ==================================================
# 5. Entity-level development evaluation
# ==================================================

@torch.no_grad()
def evaluate(model, pairs, id_to_label, device):

    model.eval()

    all_gold = []
    all_pred = []

    loss_sum = 0.0
    total_tokens = 0

    for start in range(
        0, len(pairs), CONFIG["batch_size"]
    ):

        batch = make_batch(
            pairs[start:start + CONFIG["batch_size"]],
            device
        )

        labels = batch.pop("labels")
        mask = batch["token_mask"]

        emissions = model.emissions(**batch)

        assert torch.isfinite(emissions).all()

        loss = -model.crf(
            emissions,
            labels,
            mask=mask,
            reduction="sum"
        )

        assert torch.isfinite(loss)

        loss_sum += float(loss.item())
        total_tokens += int(mask.sum().item())

        predictions = constrained_decode(
            model.crf,
            emissions,
            mask,
            id_to_label
        )

        assert len(predictions) == len(labels)

        for i, prediction in enumerate(predictions):

            gold = labels[i][mask[i]].tolist()

            assert len(gold) == len(prediction)

            all_gold.append([
                id_to_label[int(x)] for x in gold
            ])

            all_pred.append([
                id_to_label[int(x)] for x in prediction
            ])

    assert len(all_gold) == len(pairs)

    for sequence in all_pred:

        previous = "O"

        for tag in sequence:

            if tag.startswith("I-"):

                assert previous in (
                    "B-" + tag[2:],
                    tag
                )

            previous = tag

    kwargs = {
        "average": "micro",
        "mode": "strict",
        "scheme": IOB2,
        "zero_division": 0
    }

    return {
        "loss": loss_sum / total_tokens,
        "precision": float(
            precision_score(all_gold, all_pred, **kwargs)
        ),
        "recall": float(
            recall_score(all_gold, all_pred, **kwargs)
        ),
        "f1": float(
            f1_score(all_gold, all_pred, **kwargs)
        ),
        "samples": len(all_gold),
        "tokens": total_tokens
    }


# ==================================================
# 6. Safe immutable checkpoint creation
# ==================================================

def atomic_new(path, writer):

    path = Path(path)

    if path.exists():
        raise FileExistsError(path)

    fd, tmp_name = tempfile.mkstemp(
        prefix="." + path.name + ".",
        suffix=".tmp",
        dir=path.parent
    )

    tmp = Path(tmp_name)

    try:

        with os.fdopen(fd, "wb") as f:

            writer(f)

            f.flush()
            os.fsync(f.fileno())

        # Atomic publication without overwriting.
        os.link(tmp, path)

    finally:

        if tmp.exists():
            tmp.unlink()


def save_checkpoint(path, state):

    atomic_new(
        path,
        lambda f: torch.save(state, f)
    )


def save_json(path, data):

    content = json.dumps(
        data,
        ensure_ascii=False,
        indent=2,
        allow_nan=False
    ).encode("utf-8")

    atomic_new(
        path,
        lambda f: f.write(content)
    )


def rng_state():

    return {
        "python": random.getstate(),
        "numpy": np.random.get_state(),
        "torch": torch.get_rng_state(),
        "cuda": torch.cuda.get_rng_state_all()
    }


def restore_rng(state):

    random.setstate(state["python"])
    np.random.set_state(state["numpy"])
    torch.set_rng_state(state["torch"])
    torch.cuda.set_rng_state_all(state["cuda"])


def checkpoint_state(
    model,
    optimizer,
    scheduler,
    epoch,
    global_step,
    history,
    fingerprint
):

    return {
        "epoch": epoch,
        "global_step": global_step,
        "model_state_dict": model.state_dict(),
        "optimizer_state_dict": optimizer.state_dict(),
        "scheduler_state_dict": scheduler.state_dict(),
        "history": history,
        "fingerprint": fingerprint,
        "rng_state": rng_state()
    }


def restore_checkpoint(
    path,
    model,
    optimizer,
    scheduler,
    fingerprint
):

    # Only load checkpoints generated locally
    # by this trusted training program.

    state = torch.load(
        path,
        map_location="cpu",
        weights_only=False
    )

    assert state["fingerprint"] == fingerprint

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

    restore_rng(state["rng_state"])

    return (
        state["epoch"],
        state["global_step"],
        state["history"]
    )


# ==================================================
# 7. Checkpoint restoration unit test
# ==================================================

def test_checkpoint():

    seed_all(CONFIG["seed"])

    model = torch.nn.Linear(3, 2)

    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=0.01
    )

    scheduler = get_linear_schedule_with_warmup(
        optimizer, 0, 4
    )

    def step(m, opt, sch):

        opt.zero_grad(set_to_none=True)

        x = torch.randn(4, 3)

        loss = m(x).square().mean()

        loss.backward()
        opt.step()
        sch.step()

    step(model, optimizer, scheduler)

    fingerprint = {"test": "checkpoint_roundtrip"}

    with tempfile.TemporaryDirectory() as directory:

        path = Path(directory) / "epoch_01.pt"

        save_checkpoint(
            path,
            checkpoint_state(
                model, optimizer, scheduler,
                1, 1, [{"epoch": 1}],
                fingerprint
            )
        )

        try:

            save_checkpoint(path, {})

        except FileExistsError:

            pass

        else:

            raise AssertionError(
                "Checkpoint overwrite accepted"
            )

        # Uninterrupted second update.

        step(model, optimizer, scheduler)

        expected = {
            name: value.detach().clone()
            for name, value in model.state_dict().items()
        }

        # Restore and repeat second update.

        restored = torch.nn.Linear(3, 2)

        restored_optimizer = torch.optim.AdamW(
            restored.parameters(),
            lr=0.01
        )

        restored_scheduler = (
            get_linear_schedule_with_warmup(
                restored_optimizer, 0, 4
            )
        )

        epoch, global_step, history = restore_checkpoint(
            path,
            restored,
            restored_optimizer,
            restored_scheduler,
            fingerprint
        )

        assert epoch == 1
        assert global_step == 1
        assert history == [{"epoch": 1}]

        step(
            restored,
            restored_optimizer,
            restored_scheduler
        )

        for name, value in restored.state_dict().items():

            assert torch.equal(
                value, expected[name]
            ), name

        assert (
            restored_scheduler.last_epoch
            == scheduler.last_epoch
        )

    print("检查点防覆盖与断点恢复等价测试：PASS")


# ==================================================
# 8. Real model optimizer smoke test
# ==================================================

def smoke_test():

    assert torch.cuda.is_available()

    device = torch.device("cuda")

    seed_all(CONFIG["seed"])

    protected, summary, model_path, labels = (
        load_provenance()
    )

    test_checkpoint()

    train = load_split("train", summary)

    mixed = max(
        train,
        key=lambda pair: pair[1]["num_nodes"]
    )

    empty = next(
        pair for pair in train
        if pair[1]["num_lexical"] == 0
    )

    assert mixed[1]["num_lexical"] > 0

    seed_all(CONFIG["seed"])

    torch.cuda.empty_cache()
    torch.cuda.reset_peak_memory_stats()

    model = make_model(model_path, device)
    model.train()

    optimizer = build_optimizer(model)

    scheduler = get_linear_schedule_with_warmup(
        optimizer,
        num_warmup_steps=0,
        num_training_steps=2
    )

    encoder_parameter = (
        model.bert.encoder.layer[0]
        .attention.self.query.weight
    )

    encoder_before = (
        encoder_parameter.detach().clone()
    )

    fusion_before = (
        model.fusion.W2.weight.detach().clone()
    )

    # Two microbatches in one accumulation window.

    first = train_window(
        model,
        optimizer,
        scheduler,
        [[mixed], [empty]],
        device
    )

    assert first["lexical_nodes"] > 0

    assert first["expected_missing_gradients"] == []

    assert not torch.equal(
        encoder_before,
        encoder_parameter.detach()
    )

    assert not torch.equal(
        fusion_before,
        model.fusion.W2.weight.detach()
    )

    print("真实BAC与融合层优化器更新：PASS")
    print("Token加权梯度累积：PASS")

    lexical_before = {
        name: p.detach().clone()
        for name, p in (
            model.graph_encoder
            .lexical_projection.named_parameters()
        )
    }

    # Second update contains no lexical nodes.

    second = train_window(
        model,
        optimizer,
        scheduler,
        [[empty]],
        device
    )

    assert second["lexical_nodes"] == 0

    assert second["expected_missing_gradients"]

    for name, p in (
        model.graph_encoder
        .lexical_projection.named_parameters()
    ):

        assert torch.equal(
            p.detach(), lexical_before[name]
        )

    print("纯字符批次梯度处理：PASS")
    print("未参与计算的词语投影参数保持不变：PASS")

    # Reuse train samples only to verify evaluation.

    metrics = evaluate(
        model,
        [mixed, empty],
        labels,
        device
    )

    assert metrics["samples"] == 2

    assert all(
        math.isfinite(metrics[k])
        for k in (
            "loss", "precision", "recall", "f1"
        )
    )

    print("实体级评价与BIO约束解码接口：PASS")

    torch.cuda.synchronize()

    peak = round(
        torch.cuda.max_memory_allocated()
        / 1024**2,
        2
    )

    for name, digest in protected.items():

        assert sha256(Path(name)) == digest, name

    print("已有成果及预训练权重保护：PASS")

    result = {
        "task": "ALG-08.1",
        "experiment_id": "NER-03",
        "config": CONFIG,
        "checkpoint_roundtrip": "PASS",
        "token_weighted_accumulation": "PASS",
        "optimizer_updates": 2,
        "optimizer_updates_scope": "disposable_smoke_model",
        "mixed_batch": first,
        "empty_lexical_batch": second,
        "evaluation_interface": "PASS",
        "smoke_metrics_not_benchmark_results": metrics,
        "peak_gpu_memory_mb": peak,
        "model_checkpoint_saved": False,
        "formal_training_started": False,
        "dev_set_used": False,
        "test_set_used": False,
        "validation": "PASS"
    }

    print("第一次更新:", first)
    print("第二次更新:", second)
    print("测试峰值显存MB:", peak)

    return result


# ==================================================
# 9. Formal training entry point
# ==================================================

def run_training(resume=False):

    assert torch.cuda.is_available()

    device = torch.device("cuda")

    seed_all(CONFIG["seed"])

    protected, graph_summary, model_path, labels = (
        load_provenance()
    )

    train = load_split("train", graph_summary)
    dev = load_split("dev", graph_summary)

    train_groups = {
        row["source_group"] for row, _ in train
    }

    dev_groups = {
        row["source_group"] for row, _ in dev
    }

    assert train_groups.isdisjoint(dev_groups)

    steps_per_epoch = math.ceil(
        math.ceil(
            len(train) / CONFIG["batch_size"]
        ) / CONFIG["gradient_accumulation_steps"]
    )

    total_steps = (
        steps_per_epoch * CONFIG["epochs"]
    )

    assert steps_per_epoch == 191
    assert total_steps == 1910

    fingerprint = {
        "config": CONFIG,
        "trainer_sha256": sha256(Path(__file__)),
        "protected_inputs": protected,
        "dev_data_sha256": sha256(DATA / "dev.jsonl"),
        "dev_graph_sha256": sha256(
            GRAPHS / "dev_graphs.jsonl"
        ),
        "label_order": labels,
        "steps_per_epoch": steps_per_epoch,
        "total_steps": total_steps
    }

    run_manifest = OUT / "run_manifest.json"
    final_path = OUT / "final_summary.json"

    if resume:

        assert OUT.is_dir()
        assert read_json(run_manifest) == fingerprint

        if final_path.exists():

            print("实验已完成，禁止重复训练")

            print(json.dumps(
                read_json(final_path),
                ensure_ascii=False,
                indent=2
            ))

            return

    else:

        OUT.mkdir(parents=True, exist_ok=False)

        save_json(run_manifest, fingerprint)

    model = make_model(model_path, device)

    optimizer = build_optimizer(model)

    scheduler = get_linear_schedule_with_warmup(
        optimizer,
        num_warmup_steps=int(
            total_steps * CONFIG["warmup_ratio"]
        ),
        num_training_steps=total_steps
    )

    start_epoch = 1
    global_step = 0
    history = []

    if resume:

        files = sorted(OUT.glob("epoch_*.pt"))

        if files:

            expected_names = [
                f"epoch_{i:02d}.pt"
                for i in range(1, len(files) + 1)
            ]

            assert [
                p.name for p in files
            ] == expected_names

            last_epoch, global_step, history = (
                restore_checkpoint(
                    files[-1],
                    model,
                    optimizer,
                    scheduler,
                    fingerprint
                )
            )

            assert last_epoch == len(files)

            assert len(history) == last_epoch

            assert global_step == (
                last_epoch * steps_per_epoch
            )

            start_epoch = last_epoch + 1

            print("从已完成轮次恢复:", last_epoch)

    def best_result():

        if not history:
            return None

        return max(
            history,
            key=lambda r: r["dev"]["f1"]
        )

    for epoch in range(
        start_epoch, CONFIG["epochs"] + 1
    ):

        best = best_result()

        if best is not None and (
            epoch - 1 - best["epoch"]
            >= CONFIG["patience"]
        ):
            break

        # Reserve space for model, AdamW moments,
        # and checkpoint overhead.

        model_bytes = sum(
            p.numel() * p.element_size()
            for p in model.parameters()
        )

        required = (
            3 * model_bytes + 256 * 1024**2
        )

        if shutil.disk_usage(OUT).free < required:

            raise RuntimeError(
                "Insufficient disk space; "
                "existing checkpoints preserved"
            )

        model.train()

        indices = list(range(len(train)))

        random.Random(
            CONFIG["seed"] + epoch
        ).shuffle(indices)

        microbatches = [
            [
                train[i]
                for i in indices[
                    start:start + CONFIG["batch_size"]
                ]
            ]
            for start in range(
                0, len(indices), CONFIG["batch_size"]
            )
        ]

        train_loss_sum = 0.0
        train_tokens = 0

        torch.cuda.reset_peak_memory_stats()

        for start in range(
            0,
            len(microbatches),
            CONFIG["gradient_accumulation_steps"]
        ):

            window = microbatches[
                start:
                start + CONFIG["gradient_accumulation_steps"]
            ]

            result = train_window(
                model,
                optimizer,
                scheduler,
                window,
                device
            )

            global_step += 1

            train_loss_sum += result["loss_sum"]
            train_tokens += result["tokens"]

            if global_step % 25 == 0:

                print(
                    "epoch", epoch,
                    "| step", global_step,
                    "| train_loss",
                    round(
                        train_loss_sum / train_tokens, 6
                    ),
                    flush=True
                )

        assert train_tokens == 131042

        assert global_step == epoch * steps_per_epoch

        dev_metrics = evaluate(
            model, dev, labels, device
        )

        assert dev_metrics["samples"] == 189
        assert dev_metrics["tokens"] == 15820

        record = {
            "epoch": epoch,
            "global_step": global_step,
            "train_loss": (
                train_loss_sum / train_tokens
            ),
            "dev": dev_metrics,
            "peak_gpu_memory_mb": round(
                torch.cuda.max_memory_allocated()
                / 1024**2,
                2
            )
        }

        history.append(record)

        checkpoint = OUT / f"epoch_{epoch:02d}.pt"

        save_checkpoint(
            checkpoint,
            checkpoint_state(
                model,
                optimizer,
                scheduler,
                epoch,
                global_step,
                history,
                fingerprint
            )
        )

        print(json.dumps(
            record,
            ensure_ascii=False,
            allow_nan=False
        ), flush=True)

        print("检查点已保存:", checkpoint, flush=True)

    assert history

    best = best_result()

    final_summary = {
        "experiment_id": CONFIG["experiment_id"],
        "variant": CONFIG["variant"],
        "completed_epochs": len(history),
        "global_step": global_step,
        "best_epoch": best["epoch"],
        "best_dev": best["dev"],
        "best_checkpoint": str(
            OUT / f'epoch_{best["epoch"]:02d}.pt'
        ),
        "history": history,
        "test_set_used": False
    }

    save_json(final_path, final_summary)

    print(json.dumps(
        final_summary,
        ensure_ascii=False,
        indent=2,
        allow_nan=False
    ))


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    mode = parser.add_mutually_exclusive_group(
        required=True
    )

    mode.add_argument("--smoke", action="store_true")
    mode.add_argument("--train", action="store_true")
    mode.add_argument("--resume", action="store_true")

    args = parser.parse_args()

    if args.smoke:

        print(json.dumps(
            smoke_test(),
            ensure_ascii=False,
            indent=2,
            allow_nan=False
        ))

    else:

        run_training(resume=args.resume)
