
"""NER-05 matched training with adaptive gated semantic fusion."""

from pathlib import Path
import sys
import argparse
import shutil
import subprocess
import fcntl

ROOT = Path(__file__).resolve().parents[1]

for p in (ROOT, ROOT / "src", ROOT / "experiments"):
    sys.path.insert(0, str(p))

import torch

import train_ner04_bac_gnn_crf_external_v1_1 as upstream

from bac_gnn_gated_fusion_v1_0 import (
    attach_adaptive_gate
)

base = upstream.base

DIR = ROOT / "experiments/model_validation"

GATE = ROOT / "src/bac_gnn_gated_fusion_v1_0.py"

PREVIOUS = DIR / (
    "alg_11_1_gated_fusion_validation_v1_0.json"
)

VALIDATION = DIR / (
    "alg_11_2_ner05_trainer_validation_v1_1.json"
)

OUT = Path(
    "/mnt/f/bac_gnn_crf_research/experiments/"
    "NER_05_bac_gnn_crf_gated_v1_1"
)

SOURCE_SHA = (
    "2ad04590950f77c9324ca6400c4f7496"
    "0f1336a65fbe68e86ece59f2785a8d59"
)

GATE_SHA = (
    "5bd1351fab0808af08e102005743ebe8e"
    "9aae506fb65688c5d5dfbcbdbb3f538"
)

PREVIOUS_SHA = (
    "72a228c9ca2e1dcefa341eb64977e762"
    "e2f169ffc4f6c4ecba1f3995e7d40ecb"
)

CONFIG = dict(upstream.CONFIG)

CONFIG.update({
    "experiment_id": "NER-05",
    "variant": "TENCENT_LIGHT_EXTERNAL_200D_ADAPTIVE_GATE",
    "adaptive_gate": True,
    "gate_initial_value": 1.0
})

ORIGINAL_STORAGE_CHECK = upstream.assert_storage


def load_provenance():

    assert base.sha256(
        Path(upstream.__file__)
    ) == SOURCE_SHA

    assert base.sha256(GATE) == GATE_SHA

    receipt = upstream.validate_artifact(PREVIOUS)

    assert receipt["sha256"] == PREVIOUS_SHA

    protected, graph_summary, model_path, labels = (
        upstream.load_external_provenance()
    )

    protected = dict(protected)

    for path in (
        Path(__file__).resolve(),
        GATE,
        PREVIOUS
    ):

        protected[str(path)] = base.sha256(path)

    return protected, graph_summary, model_path, labels


def make_model(model_path, device):

    model = upstream.make_external_model(
        model_path,
        torch.device("cpu")
    )

    rng = torch.get_rng_state().clone()

    model = attach_adaptive_gate(model)

    assert torch.equal(
        rng,
        torch.get_rng_state()
    )

    assert sum(
        p.numel()
        for p in model.parameters()
        if p.requires_grad
    ) == 115701329

    return model.to(device)


def storage_check():

    import re

    ORIGINAL_STORAGE_CHECK()

    def decode_mount(value):

        return re.sub(
            r"\\([0-7]{3})",
            lambda m: chr(int(m.group(1), 8)),
            value
        )

    records = []

    with open(
        "/proc/self/mountinfo",
        encoding="utf-8"
    ) as f:

        for line in f:

            left, right = line.rstrip("\n").split(
                " - ", 1
            )

            fields = left.split()
            details = right.split()

            target = decode_mount(fields[4])

            if target != "/mnt/d":
                continue

            records.append({
                "target": target,
                "root": decode_mount(fields[3]),
                "fstype": details[0],
                "source": decode_mount(details[1]),
                "options": decode_mount(details[2])
            })

    assert len(records) == 1, (
        "D盘挂载不存在或存在重复挂载",
        records
    )

    record = records[0]

    assert record["fstype"] == "9p", record

    assert record["root"] == "/", record

    def normalize_drive(value):

        return value.rstrip("\\/").upper()

    source = normalize_drive(record["source"])

    paths = re.findall(
        r"(?:^|[,;])path=([^,;]+)",
        record["options"]
    )

    paths = [
        normalize_drive(p) for p in paths
    ]

    # Accept the explicit D drive source.
    # For generic drvfs sources, require the
    # explicit Windows drive path.

    confirmed = (
        source == "D:"
        and all(p == "D:" for p in paths)
    ) or (
        source.lower() in {
            "drvfs", "none", "9p"
        }
        and paths == ["D:"]
    )

    if not confirmed:

        raise RuntimeError(
            f"无法确认D盘真实挂载来源：{record}"
        )

    d_free = shutil.disk_usage(
        "/mnt/d"
    ).free

    f_free = shutil.disk_usage(
        "/mnt/f"
    ).free

    assert d_free >= 3 * 1024**3, (
        "D盘剩余空间不足3GiB"
    )

    assert f_free >= 5 * 1024**3, (
        "F盘剩余空间不足5GiB"
    )


def configure_engine():

    # Bind only in this process.
    # Never modify the original trainer files.

    base.CONFIG = CONFIG
    base.GRAPHS = upstream.GRAPHS
    base.OUT = OUT

    base.load_provenance = load_provenance
    base.make_model = make_model

    base.save_checkpoint = upstream.safe_save_checkpoint
    base.save_json = upstream.safe_save_json

    upstream.assert_storage = storage_check


def smoke_test():

    assert not OUT.exists()

    assert not VALIDATION.exists()

    assert not Path(
        str(VALIDATION) + ".complete.json"
    ).exists()

    storage_check()

    protected, graph_summary, model_path, labels = (
        load_provenance()
    )

    base.seed_all(CONFIG["seed"])

    device = torch.device("cuda")

    assert torch.cuda.is_available()

    model = make_model(model_path, device)

    optimizer = base.build_optimizer(model)

    gate = model.fusion.gate

    head_params = {
        id(p)
        for group in optimizer.param_groups
        if group["lr"] == CONFIG["head_lr"]
        for p in group["params"]
    }

    assert all(
        id(p) in head_params
        for p in gate.parameters()
    )

    print("门控参数纳入正式AdamW优化器：PASS")

    scheduler = base.get_linear_schedule_with_warmup(
        optimizer,
        num_warmup_steps=191,
        num_training_steps=1910
    )

    train = base.load_split("train", graph_summary)

    assert len(train) == 1521

    mixed = [
        next(
            pair for pair in train
            if pair[1]["num_lexical"] > 0
        ),
        next(
            pair for pair in train
            if pair[1]["num_lexical"] == 0
        )
    ]

    pure = [
        pair for pair in train
        if pair[1]["num_lexical"] == 0
    ][:2]

    assert len(pure) == 2

    model.train()

    before = gate.weight.detach().clone()

    torch.cuda.reset_peak_memory_stats()

    first = base.train_window(
        model,
        optimizer,
        scheduler,
        [mixed],
        device
    )

    # The first warmup step can use LR=0.
    # A second update verifies actual gate learning.

    second = base.train_window(
        model,
        optimizer,
        scheduler,
        [pure],
        device
    )

    assert not torch.equal(
        before,
        gate.weight.detach()
    )

    assert torch.isfinite(
        gate.weight
    ).all()

    assert first["lexical_nodes"] > 0
    assert second["lexical_nodes"] == 0

    assert torch.isfinite(
        torch.tensor(first["gradient_norm"])
    )

    assert torch.isfinite(
        torch.tensor(second["gradient_norm"])
    )

    peak = (
        torch.cuda.max_memory_allocated()
        / 1024**2
    )

    print("真实训练引擎优化器更新：PASS")
    print("纯字符批次训练：PASS")
    print("门控参数实际更新：PASS")
    print("第一次更新：", first)
    print("第二次更新：", second)
    print("GPU峰值显存MiB：", round(peak, 2))

    for path, digest in protected.items():

        assert base.sha256(
            Path(path)
        ) == digest, path

    report = {
        "task": "ALG-11.2",
        "version": "1.1",
        "experiment_id": "NER-05",
        "config": CONFIG,
        "trainer_sha256": base.sha256(
            Path(__file__).resolve()
        ),
        "protected_input_sha256": protected,
        "trainable_parameters": 115701329,
        "optimizer_gate_inclusion": "PASS",
        "mixed_graph_training": first,
        "pure_character_training": second,
        "gate_parameter_update": "PASS",
        "smoke_optimizer_steps": 2,
        "peak_gpu_memory_mb": peak,
        "formal_training_started": False,
        "dev_evaluation_performed": False,
        "test_set_used": False,
        "validation": "PASS"
    }

    upstream.safe_save_json(
        VALIDATION, report
    )

    receipt = upstream.validate_artifact(
        VALIDATION
    )

    assert base.read_json(
        VALIDATION
    ) == report

    assert not OUT.exists()

    print("报告：", VALIDATION)
    print("报告SHA256：", receipt["sha256"])
    print("未启动正式训练")
    print("未读取独立测试集")
    print("ALG-11.2：PASS")


def formal_training():

    # Only fresh training is enabled in this version.
    # Resume must receive its own validation.

    assert not OUT.exists()

    receipt = upstream.validate_artifact(
        VALIDATION
    )

    report = base.read_json(VALIDATION)

    assert report["validation"] == "PASS"
    assert report["config"] == CONFIG
    assert report["test_set_used"] is False

    assert report["trainer_sha256"] == (
        base.sha256(Path(__file__).resolve())
    )

    protected, _, _, _ = load_provenance()

    assert protected == (
        report["protected_input_sha256"]
    )

    def training_provenance():

        inputs, graphs, model_path, labels = (
            load_provenance()
        )

        assert inputs == protected

        assert base.sha256(VALIDATION) == (
            receipt["sha256"]
        )

        inputs[str(VALIDATION)] = (
            receipt["sha256"]
        )

        return inputs, graphs, model_path, labels

    base.load_provenance = training_provenance

    storage_check()

    old_checkpoint = upstream.OUT / "epoch_03.pt"

    upstream.validate_artifact(old_checkpoint)

    required = max(
        20 * 1024**3,
        10 * old_checkpoint.stat().st_size
        + 5 * 1024**3
    )

    assert shutil.disk_usage(
        "/mnt/f"
    ).free >= required

    print("正式训练前安全验收：PASS")

    base.run_training(resume=False)


def main():

    parser = argparse.ArgumentParser()

    group = parser.add_mutually_exclusive_group(
        required=True
    )

    group.add_argument(
        "--smoke", action="store_true"
    )

    group.add_argument(
        "--train", action="store_true"
    )

    args = parser.parse_args()

    with Path(__file__).open("rb") as lock:

        fcntl.flock(
            lock,
            fcntl.LOCK_EX | fcntl.LOCK_NB
        )

        configure_engine()

        if args.smoke:
            smoke_test()
        else:
            formal_training()


if __name__ == "__main__":

    main()
