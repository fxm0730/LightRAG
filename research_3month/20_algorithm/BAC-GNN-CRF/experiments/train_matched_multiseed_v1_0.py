
"""Fixed multi-seed matched comparison of NER-04 and NER-05."""

from pathlib import Path
import sys
import argparse
import shutil
import fcntl
import os

ROOT = Path(__file__).resolve().parents[1]

for p in (ROOT, ROOT / "src", ROOT / "experiments"):
    sys.path.insert(0, str(p))

import torch

import train_ner05_bac_gnn_crf_gated_v1_1 as gated

upstream = gated.upstream
base = gated.base

DIR = ROOT / "experiments/model_validation"

P04 = DIR / (
    "alg_10_3_ner02_ner03_ner04_error_analysis_v1_0.json"
)

P05 = DIR / (
    "alg_11_4_ner05_formal_analysis_v1_0.json"
)

EXPECTED = {
    P04: (
        "eb65964a3596156436b5517d1dd63f00f"
        "85513c306482c1484dcdeea8752bb56"
    ),
    P05: (
        "36f59e3838d267e396b19cbcabff0d234"
        "b1afe16ead3ffadc8f74a69da81bf69"
    ),
    gated.VALIDATION: (
        "3ec93e8b54c0370c709be7e1ee3b2b"
        "76046f399a1c82b54c24b7193caeeb21da"
    )
}

SEEDS = (20261203, 20261204, 20261205)

NEW_SEEDS = SEEDS[1:]

MODELS = ("NER-04", "NER-05")

ALLOWED_CONFIG_DIFFERENCES = {
    "experiment_id",
    "variant",
    "adaptive_gate",
    "gate_initial_value"
}

# Fixed protocol:
# No architecture or hyperparameter tuning.
# Select each checkpoint by best development micro-F1.
# Report all seeds, mean, sample standard deviation,
# and paired NER-05 minus NER-04 differences.
# Do not access the independent test set.


def validate_previous():

    assert base.sha256(Path(gated.__file__)) == (
        "9e91330db917142d4248d77535c7d570"
        "6945d6d9a121c008bdfed2f0a35c78a5"
    )

    assert base.sha256(Path(upstream.__file__)) == (
        "2ad04590950f77c9324ca6400c4f7496"
        "0f1336a65fbe68e86ece59f2785a8d59"
    )

    protected = {}

    for path, expected in EXPECTED.items():

        receipt = upstream.validate_artifact(path)

        assert receipt["sha256"] == expected, path

        report = base.read_json(path)

        assert report["validation"] == "PASS"
        assert report["test_set_used"] is False

        protected[str(path)] = expected

    manifest04 = upstream.OUT / "run_manifest.json"
    manifest05 = gated.OUT / "run_manifest.json"

    for path in (manifest04, manifest05):

        receipt = upstream.validate_artifact(path)
        protected[str(path)] = receipt["sha256"]

    m04 = base.read_json(manifest04)
    m05 = base.read_json(manifest05)

    assert m04["config"] == upstream.CONFIG
    assert m05["config"] == gated.CONFIG

    changes = {
        key
        for key in set(upstream.CONFIG) | set(gated.CONFIG)
        if upstream.CONFIG.get(key) != gated.CONFIG.get(key)
    }

    assert changes == ALLOWED_CONFIG_DIFFERENCES, changes

    for key in (
        "dev_data_sha256",
        "dev_graph_sha256",
        "label_order",
        "steps_per_epoch",
        "total_steps"
    ):

        assert m04[key] == m05[key], key

    assert m04["steps_per_epoch"] == 191
    assert m04["total_steps"] == 1910

    print("历史匹配实验配置：PASS")

    return protected


def run(model_id, seed):

    assert model_id in MODELS
    assert seed in NEW_SEEDS

    protected_history = validate_previous()

    gated.configure_engine()

    protected, graph_summary, model_path, labels = (
        gated.load_provenance()
    )

    smoke = base.read_json(gated.VALIDATION)

    assert protected == smoke["protected_input_sha256"]

    protected = dict(protected)
    protected.update(protected_history)

    runner = Path(__file__).resolve()

    protected[str(runner)] = base.sha256(runner)

    # Preserve all original configuration values.
    # Only replace the registered random seed.

    original_config = (
        upstream.CONFIG
        if model_id == "NER-04"
        else gated.CONFIG
    )

    config = dict(original_config)
    config["seed"] = seed

    assert {
        k for k in config
        if config[k] != original_config[k]
    } == {"seed"}

    output = gated.OUT.parent / (
        f"{model_id.replace('-', '_')}"
        f"_matched_seed_{seed}_v1_0"
    )

    assert not os.path.lexists(output), (
        "实验目录已存在，禁止覆盖",
        str(output)
    )

    def load_provenance():

        for path, digest in protected.items():

            assert base.sha256(Path(path)) == (
                digest
            ), path

        return (
            dict(protected),
            graph_summary,
            model_path,
            labels
        )

    def make_model(path, device):

        if model_id == "NER-04":

            model = upstream.make_external_model(
                path, device
            )

            expected = 115700432

        else:

            model = gated.make_model(
                path, device
            )

            expected = 115701329

        actual = sum(
            p.numel()
            for p in model.parameters()
            if p.requires_grad
        )

        assert actual == expected

        print("可训练参数量：", actual)

        return model

    base.CONFIG = config
    base.OUT = output
    base.GRAPHS = upstream.GRAPHS

    base.load_provenance = load_provenance
    base.make_model = make_model

    base.save_checkpoint = upstream.safe_save_checkpoint
    base.save_json = upstream.safe_save_json

    # Reuse validated D/F drive safety checks.

    gated.storage_check()

    assert torch.cuda.is_available()

    reference_sizes = [
        (upstream.OUT / "epoch_03.pt").stat().st_size,
        (gated.OUT / "epoch_03.pt").stat().st_size
    ]

    # Conservative capacity estimate for one run.
    required = max(
        20 * 1024**3,
        10 * max(reference_sizes) + 5 * 1024**3
    )

    free = shutil.disk_usage("/mnt/f").free

    print("F盘可用GiB：", round(free / 1024**3, 2))
    print("单次训练要求GiB：", round(required / 1024**3, 2))

    assert free >= required, "F盘剩余空间不足"

    print("实验模型：", model_id)
    print("固定随机种子：", seed)
    print("输出路径：", output)
    print("匹配配置及启动安全检查：PASS")

    # Start from the original pretrained encoder.
    # Do not load a previous fine-tuned checkpoint.

    base.run_training(resume=False)

    final = output / "final_summary.json"

    upstream.validate_artifact(final)

    summary = base.read_json(final)

    assert summary["experiment_id"] == model_id
    assert summary["test_set_used"] is False

    manifest = base.read_json(
        output / "run_manifest.json"
    )

    upstream.validate_artifact(
        output / "run_manifest.json"
    )

    assert manifest["config"] == config

    for path, digest in protected.items():

        assert base.sha256(Path(path)) == (
            digest
        ), path

    print("\n========== 匹配实验完成 ==========")
    print("模型：", model_id)
    print("随机种子：", seed)
    print("最佳轮次：", summary["best_epoch"])
    print("最佳Dev F1：", summary["best_dev"]["f1"])
    print("历史成果保护：PASS")
    print("独立测试集使用：False")
    print("当前匹配训练：COMPLETED")


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--model",
        required=True,
        choices=MODELS
    )

    parser.add_argument(
        "--seed",
        required=True,
        type=int,
        choices=NEW_SEEDS
    )

    args = parser.parse_args()

    with Path(__file__).open("rb") as lock:

        fcntl.flock(
            lock,
            fcntl.LOCK_EX | fcntl.LOCK_NB
        )

        run(args.model, args.seed)


if __name__ == "__main__":
    main()
