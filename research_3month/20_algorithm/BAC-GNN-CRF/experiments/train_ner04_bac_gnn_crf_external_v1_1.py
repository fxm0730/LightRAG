"""NER-04: BAC-GNN-CRF with fixed external Tencent vectors."""

from pathlib import Path
import argparse
import json
import os
import math
import shutil
import subprocess
import sys

import numpy as np
import torch
from torch import nn

from transformers import get_linear_schedule_with_warmup

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments"))

import train_ner03_bac_gnn_crf_v1_0 as base

from bac_gnn_crf_model_v1_0 import BacGnnCRF

DATA = ROOT / (
    "datasets/derived/cclue_ner_bac_aligned_v1_0"
)

GRAPHS = ROOT / (
    "datasets/derived/"
    "cclue_sentence_graph_tencent_light_v1_0"
)

OUT = Path(
    "/mnt/f/bac_gnn_crf_research/"
    "experiments/NER_04_bac_gnn_crf_external_v1_1"
)

VALIDATION = ROOT / (
    "experiments/model_validation/"
    "alg_09_4_13_external_model_validation_v1_1.json"
)

JOINT_REPORT = ROOT / (
    "experiments/model_validation/"
    "alg_07_6_7_joint_model_validation_v1_0.json"
)

BASE_TRAINER = Path(base.__file__).resolve()

EXPECTED_BASE_SHA = (
    "0783f95fc4dd6b295cd3f7ed6116302ec"
    "2723f89ff7ad6a63fd1dcd579b10006"
)

EXPECTED_RESOURCE_SHA = (
    "5515923c7e67cdc7eb42996546e0bad273"
    "c8452f3bfad6db0794e51c848d151b"
)

CONFIG = dict(base.CONFIG)

CONFIG.update({
    "experiment_id": "NER-04",
    "variant": "TENCENT_LIGHT_EXTERNAL_200D",
    "external_embeddings": True,
    "external_word_dim": 200,
    "external_embeddings_trainable": False,
    "chapter_nodes": False
})


# ==================================================
# 1. External word vector resource
# ==================================================

def load_word_bank():

    mapping = base.read_json(
        GRAPHS / "word_to_id.json"
    )

    vectors = np.load(
        GRAPHS / "word_vectors.npy",
        allow_pickle=False
    )

    assert len(mapping) == 4807

    assert all(
        isinstance(word, str)
        and len(word) >= 2
        for word in mapping
    )

    assert all(
        type(index) is int
        for index in mapping.values()
    )

    assert sorted(
        mapping.values()
    ) == list(range(4807))

    assert vectors.shape == (4807, 200)

    assert vectors.dtype == np.float32

    assert np.isfinite(vectors).all()

    return mapping, vectors


# ==================================================
# 2. Independent external semantic model
# ==================================================

class BacGnnCrfExternal(BacGnnCRF):

    def __init__(
        self,
        model_path,
        word_to_id,
        word_vectors,
        num_labels=13,
        dropout=0.1,
        graph_dim=128,
        heads=4
    ):

        super().__init__(
            model_path=model_path,
            num_labels=num_labels,
            dropout=dropout,
            graph_dim=graph_dim,
            heads=heads
        )

        # Reuse the validated GAT implementation.
        # Replace only the lexical input projection.

        self.graph_encoder.lexical_mode = "external"

        self.graph_encoder.lexical_projection = (
            nn.Linear(200, graph_dim)
        )

        self.word_to_id = dict(word_to_id)

        bank = torch.from_numpy(
            word_vectors.copy()
        )

        assert bank.shape == (
            len(word_to_id), 200
        )

        # Fixed external vectors are not trainable.
        # Their identity is pinned separately by SHA256.
        # No need to duplicate them in every checkpoint.

        self.register_buffer(
            "external_word_bank",
            bank,
            persistent=False
        )

    def lookup_words(self, words):

        ids = []

        for word in words:

            if word not in self.word_to_id:

                raise KeyError(
                    "Missing external vector: " + word
                )

            ids.append(
                self.word_to_id[word]
            )

        indices = torch.tensor(
            ids,
            dtype=torch.long,
            device=self.external_word_bank.device
        )

        return self.external_word_bank.index_select(
            0, indices
        )

    def emissions(
        self,
        input_ids,
        attention_mask,
        token_type_ids,
        first_positions,
        token_mask,
        graph_batch
    ):

        H = self.encode_tokens(
            input_ids,
            attention_mask,
            token_type_ids,
            first_positions,
            token_mask
        )

        words = graph_batch["lexical_words"]

        vectors = self.lookup_words(words)

        assert vectors.shape == (
            len(words), 200
        )

        Q = self.graph_encoder(
            H,
            token_mask,
            graph_batch,
            external_word_features=vectors
        )

        R = self.fusion(
            H,
            Q,
            token_mask
        )

        emissions = self.classifier(
            self.dropout(R)
        )

        return emissions.masked_fill(
            ~token_mask.unsqueeze(-1), 0.0
        )


# ==================================================
# 3. Immutable resource provenance
# ==================================================

def load_external_provenance():

    assert base.sha256(BASE_TRAINER) == (
        EXPECTED_BASE_SHA
    )

    joint = base.read_json(JOINT_REPORT)

    assert joint["validation"] == "PASS"

    protected = {}

    def protect(path, expected=None):

        path = Path(path)

        if not path.is_absolute():
            path = ROOT / path

        digest = base.sha256(path)

        if expected is not None:
            assert digest == expected, path

        protected[str(path)] = digest

    for name, digest in (
        joint["protected_input_sha256"].items()
    ):

        protect(name, digest)

    protect(
        ROOT / "src/bac_gnn_crf_model_v1_0.py",
        joint["module_sha256"]
    )

    protect(JOINT_REPORT)

    protect(BASE_TRAINER, EXPECTED_BASE_SHA)

    protect(Path(__file__).resolve())

    protect(
        ROOT / "src/ner_training_utils.py"
    )

    summary_path = (
        GRAPHS / "graph_build_summary.json"
    )

    summary = base.read_json(summary_path)

    assert summary["validation"] == "PASS"

    assert summary["resource_sha256"] == (
        EXPECTED_RESOURCE_SHA
    )

    assert summary["source_vocabulary_size"] == 143613

    assert summary["embedding_dimension"] == 200

    assert summary["matched_vocabulary_size"] == 4807

    assert summary["matching_vocabulary_size"] == 129306

    assert summary[
        "dictionary_derived_from_gold_labels"
    ] is False

    assert summary[
        "dev_labels_used_for_dictionary"
    ] is False

    assert summary[
        "full_external_dictionary_frozen"
    ] is True

    assert summary["chapter_nodes_enabled"] == 0

    assert summary["test_set_used"] is False

    assert summary[
        "graph_statistics"
    ]["train"]["lexical_nodes"] == 16030

    assert summary[
        "graph_statistics"
    ]["dev"]["lexical_nodes"] == 1840

    protect(summary_path)

    protect(
        ROOT / (
            "experiments/"
            "build_external_lexicon_graphs_v1_0.py"
        ),
        summary["builder_sha256"]
    )

    for name, digest in (
        summary["output_sha256"].items()
    ):

        protect(GRAPHS / name, digest)

    # Translate the external builder's provenance
    # format into the existing trainer interface.

    normalized = dict(summary)

    normalized["input_sha256"] = {}

    for split in ("train", "dev"):

        path = DATA / f"{split}.jsonl"

        digest = summary[
            "protected_input_sha256"
        ][str(path)]

        protect(path, digest)

        normalized["input_sha256"][
            str(path.relative_to(ROOT))
        ] = digest

    manifest = base.read_json(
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

    mapping = manifest["label_to_id"]

    assert sorted(mapping.values()) == list(range(13))

    labels = [
        tag
        for tag, index in sorted(
            mapping.items(),
            key=lambda item: item[1]
        )
    ]

    return (
        protected,
        normalized,
        model_path,
        labels
    )


def make_external_model(model_path, device):

    word_to_id, vectors = load_word_bank()

    return BacGnnCrfExternal(
        model_path=str(model_path),
        word_to_id=word_to_id,
        word_vectors=vectors,
        num_labels=CONFIG["num_labels"],
        dropout=CONFIG["dropout"],
        graph_dim=CONFIG["graph_dim"],
        heads=CONFIG["heads"]
    ).to(device)


# ==================================================
# 4. Reuse the existing training engine
# ==================================================

# These bindings only affect this Python process.
# The accepted NER-03 source file is not modified.

base.CONFIG = CONFIG
base.GRAPHS = GRAPHS
base.OUT = OUT
base.load_provenance = load_external_provenance
base.make_model = make_external_model


# ==================================================
# 5. Targeted external model smoke test
# ==================================================

def smoke_test():

    assert not VALIDATION.exists(), (
        "验收报告已存在，禁止重复执行"
    )

    assert not OUT.exists(), (
        "正式实验目录已存在，停止测试"
    )

    assert torch.cuda.is_available()

    device = torch.device("cuda")

    print("=" * 70)
    print("ALG-09.2 NER-04外部语义增强模型")
    print("=" * 70)

    protected, summary, model_path, labels = (
        load_external_provenance()
    )

    mapping, vectors = load_word_bank()

    print("外部资源及模型版本：PASS")

    train = base.load_split("train", summary)

    assert len(train) == 1521

    assert sum(
        r["num_lexical"]
        for _, r in train
    ) == 16030

    assert sum(
        r["num_lexical"] == 0
        for _, r in train
    ) == 7

    assert all(
        match["word"] in mapping
        for _, graph in train
        for match in graph["lexical_matches"]
    )

    mixed = max(
        train,
        key=lambda pair: pair[1]["num_nodes"]
    )

    empty = next(
        pair for pair in train
        if pair[1]["num_lexical"] == 0
    )

    assert mixed[1]["num_lexical"] > 0

    print("全部训练图词语向量可查询：PASS")

    base.seed_all(CONFIG["seed"])

    torch.cuda.empty_cache()
    torch.cuda.reset_peak_memory_stats()

    model = make_external_model(
        model_path, device
    )

    assert not model.external_word_bank.requires_grad

    assert model.graph_encoder.lexical_mode == "external"

    assert (
        model.graph_encoder.lexical_projection
        .in_features == 200
    )

    assert (
        model.graph_encoder.lexical_projection
        .out_features == 128
    )

    assert "external_word_bank" not in (
        model.state_dict()
    )

    bank_before = (
        model.external_word_bank.detach().clone()
    )

    # --------------------------------------------------
    # Real mixed batch: verify lexical node ordering.
    # --------------------------------------------------

    print("\n========== 1. 真实外部向量对齐 ==========")

    pairs = [mixed, empty]

    batch = base.make_batch(
        pairs, device
    )

    words = batch[
        "graph_batch"
    ]["lexical_words"]

    expected_words = tuple(
        match["word"]
        for _, graph in pairs
        for match in graph["lexical_matches"]
    )

    assert words == expected_words

    actual = model.lookup_words(words)

    expected = torch.from_numpy(
        vectors[
            [mapping[word] for word in words]
        ]
    ).to(device)

    assert torch.equal(actual, expected)

    assert model.lookup_words(()).shape == (
        0, 200
    )

    try:

        model.lookup_words((
            "__MISSING_VECTOR_TEST__",
        ))

    except KeyError:

        pass

    else:

        raise AssertionError(
            "Unknown word accepted"
        )

    print("真实词语出现位置与向量顺序：PASS")
    print("200维向量查询：PASS")
    print("缺失词向量拒绝：PASS")
    print("空词语向量兼容：PASS")

    print("词语向量输入:", tuple(actual.shape))

    # --------------------------------------------------
    # Actual external projection and CRF forward.
    # --------------------------------------------------

    print("\n========== 2. 联合前向传播 ==========")

    observed = []

    def capture_projection_input(module, args):

        observed.append(
            args[0].detach().clone()
        )

    hook = (
        model.graph_encoder.lexical_projection
        .register_forward_pre_hook(
            capture_projection_input
        )
    )

    model.eval()

    inputs = {
        k: v
        for k, v in batch.items()
        if k != "labels"
    }

    try:

        with torch.no_grad():

            emissions = model.emissions(**inputs)

            assert torch.isfinite(emissions).all()

            assert emissions.shape == (
                *batch["token_mask"].shape, 13
            )

            assert torch.count_nonzero(
                emissions[~batch["token_mask"]]
            ).item() == 0

    finally:

        hook.remove()

    assert len(observed) == 1

    assert torch.equal(
        observed[0], expected
    )

    print("真实外部向量进入词语投影层：PASS")

    print("CRF发射分数:", tuple(emissions.shape))

    print("完整联合模型前向传播：PASS")

    # --------------------------------------------------
    # Real optimizer updates.
    # --------------------------------------------------

    print("\n========== 3. 实际参数更新 ==========")

    model.train()

    optimizer = base.build_optimizer(model)

    scheduler = get_linear_schedule_with_warmup(
        optimizer,
        num_warmup_steps=0,
        num_training_steps=2
    )

    watched = {
        "BAC": (
            model.bert.encoder.layer[0]
            .attention.self.query.weight
        ),
        "external_projection": (
            model.graph_encoder
            .lexical_projection.weight
        ),
        "fusion_W2": model.fusion.W2.weight,
        "CRF": model.crf.transitions
    }

    before = {
        name: parameter.detach().clone()
        for name, parameter in watched.items()
    }

    first = base.train_window(
        model,
        optimizer,
        scheduler,
        [[mixed, empty]],
        device
    )

    assert first["lexical_nodes"] == len(words)

    assert not first[
        "expected_missing_gradients"
    ]

    for name, parameter in watched.items():

        assert not torch.equal(
            parameter.detach(),
            before[name]
        ), name

        print(name, "参数更新：PASS")

    assert torch.equal(
        model.external_word_bank,
        bank_before
    )

    lexical_before = {
        name: p.detach().clone()
        for name, p in (
            model.graph_encoder
            .lexical_projection.named_parameters()
        )
    }

    second = base.train_window(
        model,
        optimizer,
        scheduler,
        [[empty]],
        device
    )

    assert second["lexical_nodes"] == 0

    assert len(second[
        "expected_missing_gradients"
    ]) == 2

    for name, parameter in (
        model.graph_encoder
        .lexical_projection.named_parameters()
    ):

        assert torch.equal(
            parameter.detach(),
            lexical_before[name]
        )

    assert torch.equal(
        model.external_word_bank,
        bank_before
    )

    assert model.external_word_bank.grad is None

    print("纯字符批次：PASS")

    print("固定外部词向量保护：PASS")

    # Only two training samples are used for
    # checking the existing evaluation interface.

    metrics = base.evaluate(
        model,
        pairs,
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

    print("统一实体评价接口：PASS")

    torch.cuda.synchronize()

    peak = round(
        torch.cuda.max_memory_allocated()
        / 1024**2,
        2
    )

    parameters = sum(
        p.numel()
        for p in model.parameters()
        if p.requires_grad
    )

    for name, digest in protected.items():

        assert base.sha256(
            Path(name)
        ) == digest, name

    report = {
        "task": "ALG-09.2",
        "version": "1.0",
        "experiment_id": "NER-04",
        "config": CONFIG,
        "trainer_sha256": base.sha256(
            Path(__file__).resolve()
        ),
        "base_trainer_sha256": EXPECTED_BASE_SHA,
        "resource_sha256": EXPECTED_RESOURCE_SHA,
        "protected_input_sha256": protected,
        "external_bank_shape": [4807, 200],
        "external_vectors_frozen": True,
        "external_vector_cache_uses_dev_text": True,
        "train_graph_lookup": "PASS",
        "external_projection_input": "PASS",
        "joint_forward": "PASS",
        "optimizer_updates": 2,
        "optimizer_updates_scope": "smoke_test_only",
        "mixed_batch": first,
        "empty_batch": second,
        "smoke_metrics_not_benchmark_results": metrics,
        "trainable_parameters": parameters,
        "peak_gpu_memory_mib": peak,
        "formal_training_started": False,
        "dev_evaluation_performed": False,
        "test_set_used": False,
        "checkpoint_saved": False,
        "validation": "PASS"
    }

    base.save_json(
        VALIDATION, report
    )

    assert base.read_json(
        VALIDATION
    ) == report

    print("\n========== 4. 最终验收 ==========")

    print("真实外部词向量接入：PASS")
    print("完整BAC-GNN-CRF前向传播：PASS")
    print("端到端优化器更新：PASS")
    print("纯字符图训练：PASS")
    print("固定外部向量保护：PASS")
    print("已有成果及输入文件保护：PASS")

    print("可训练参数:", parameters)
    print("GPU峰值显存MiB:", peak)
    print("第一次更新:", first)
    print("第二次更新:", second)

    print("源码:", Path(__file__).resolve())
    print("源码SHA256:", report["trainer_sha256"])
    print("验收报告:", VALIDATION)

    print("\nALG-09.2：PASS")

    print("\n保护检查:")
    print("仅执行临时模型测试")
    print("未启动NER-04正式训练")
    print("未保存临时模型权重")
    print("未使用验证集标签训练或评价")
    print("仅核验验证集文件哈希与共享缓存")
    print("未读取独立测试集")
    print("未修改NER-01/02/03实验成果")
    print("未修改吉林通志知识图谱主项目")


# ==================================================
# 6. Protected formal training entry
# ==================================================

# ==================================================
# 6. Durable no-overwrite persistence
# ==================================================

def assert_storage():

    result = subprocess.run(
        ["findmnt", "-rn", "-M", "/mnt/f",
         "-o", "SOURCE,FSTYPE"],
        capture_output=True,
        text=True
    )

    assert result.returncode == 0

    parts = result.stdout.split()

    assert parts == ["F:", "9p"]

    for location in (ROOT, Path("/mnt/f")):

        if shutil.disk_usage(
            location
        ).free < 3 * 1024**3:

            raise RuntimeError(
                "实际存储空间不足，停止保存"
            )


def safe_create(path, writer, artifact_type, metadata=None):

    path = Path(path)

    assert path.parent.is_dir()

    assert_storage()

    # 独占创建，禁止覆盖历史文件
    fd = os.open(
        path,
        os.O_CREAT | os.O_EXCL | os.O_WRONLY,
        0o600
    )

    # 如果写入中断，保留不完整文件，
    # 后续恢复检查会拒绝使用它。
    with os.fdopen(fd, "wb") as f:

        writer(f)

        f.flush()
        os.fsync(f.fileno())

    digest = base.sha256(path)

    receipt = Path(
        str(path) + ".complete.json"
    )

    record = {
        "schema": "NER04_COMPLETE_V1",
        "artifact": path.name,
        "artifact_type": artifact_type,
        "size_bytes": path.stat().st_size,
        "sha256": digest,
        "complete": True,
        "metadata": metadata or {}
    }

    content = json.dumps(
        record,
        ensure_ascii=False,
        indent=2,
        allow_nan=False
    ).encode("utf-8")

    # 完成凭证同样独占创建
    fd = os.open(
        receipt,
        os.O_CREAT | os.O_EXCL | os.O_WRONLY,
        0o600
    )

    with os.fdopen(fd, "wb") as f:

        f.write(content)

        f.flush()
        os.fsync(f.fileno())

    # 同步父目录
    directory_fd = os.open(
        path.parent,
        os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
    )

    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)

    return digest


def validate_artifact(path):

    path = Path(path)

    receipt = Path(
        str(path) + ".complete.json"
    )

    assert path.is_file(), path
    assert receipt.is_file(), receipt

    record = json.loads(
        receipt.read_text(encoding="utf-8")
    )

    assert record["schema"] == "NER04_COMPLETE_V1"
    assert record["artifact"] == path.name
    assert record["complete"] is True

    assert record["size_bytes"] == path.stat().st_size

    assert record["sha256"] == base.sha256(path)

    return record


def validate_training_output():

    assert OUT.is_dir()

    manifest = OUT / "run_manifest.json"

    validate_artifact(manifest)

    checkpoints = sorted(
        OUT.glob("epoch_*.pt")
    )

    expected = [
        f"epoch_{i:02d}.pt"
        for i in range(1, len(checkpoints) + 1)
    ]

    assert [
        p.name for p in checkpoints
    ] == expected, "检查点轮次不连续"

    for path in checkpoints:
        validate_artifact(path)

    final = OUT / "final_summary.json"

    if final.exists():
        validate_artifact(final)

    allowed = {
        "run_manifest.json",
        "final_summary.json"
    }

    allowed.update(p.name for p in checkpoints)

    # 拒绝孤立凭证、无凭证文件和未知文件
    for item in OUT.iterdir():

        if item.name.endswith(".complete.json"):

            artifact = Path(
                str(item)[:-len(".complete.json")]
            )

            assert artifact.is_file(), item

        elif item.is_file():

            assert item.name in allowed, item

        else:

            raise RuntimeError(
                f"发现未知输出项目：{item}"
            )

    print("已有检查点数量：", len(checkpoints))
    print("检查点及凭证完整性：PASS")


def safe_save_checkpoint(path, state):

    return safe_create(
        path,
        lambda f: torch.save(state, f),
        "pytorch_checkpoint",
        {
            "epoch": state["epoch"],
            "global_step": state["global_step"]
        }
    )


def safe_save_json(path, data):

    content = json.dumps(
        data,
        ensure_ascii=False,
        indent=2,
        allow_nan=False
    ).encode("utf-8")

    return safe_create(
        path,
        lambda f: f.write(content),
        "json"
    )


# 接管原训练引擎的全部关键保存接口
base.save_checkpoint = safe_save_checkpoint
base.save_json = safe_save_json



def formal_training(resume=False):

    validate_artifact(VALIDATION)

    report = base.read_json(VALIDATION)

    assert report["validation"] == "PASS"

    assert report["trainer_sha256"] == (
        base.sha256(Path(__file__).resolve())
    )

    assert report["config"] == CONFIG

    for name, digest in (
        report["protected_input_sha256"].items()
    ):

        assert base.sha256(
            Path(name)
        ) == digest, name

    assert subprocess.run(
        ["mountpoint", "-q", "/mnt/f"]
    ).returncode == 0

    if resume:

        assert OUT.is_dir()

        # 恢复之前验证所有文件及完成凭证
        validate_training_output()

        if (
            OUT / "final_summary.json"
        ).is_file():

            base.run_training(resume=True)
            return

        completed = len(
            list(OUT.glob("epoch_*.pt"))
        )

    else:

        assert not OUT.exists()

        completed = 0

    remaining = max(
        0, CONFIG["epochs"] - completed
    )

    # Conservative capacity reserve:
    # allow up to 1.4 GiB per remaining epoch
    # plus 3 GiB physical safety margin.

    required = 1.4 * remaining + 3

    for location in (ROOT, Path("/mnt/f")):

        available = (
            shutil.disk_usage(location).free
            / 1024**3
        )

        print(
            "磁盘:", location,
            "| 剩余GiB:", round(available, 2),
            "| 要求GiB:", round(required, 2)
        )

        assert available >= required, (
            "磁盘空间不足，禁止启动正式训练"
        )

    # The original training engine is reused.
    # The NER-04 model, configuration, resources,
    # output directory and source hashes are separate.

    base.run_training(resume=resume)


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    mode = parser.add_mutually_exclusive_group(
        required=True
    )

    mode.add_argument(
        "--smoke", action="store_true"
    )

    mode.add_argument(
        "--train", action="store_true"
    )

    mode.add_argument(
        "--resume", action="store_true"
    )

    args = parser.parse_args()

    if args.smoke:

        smoke_test()

    else:

        formal_training(
            resume=args.resume
        )
