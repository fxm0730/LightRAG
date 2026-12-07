"""Experimental BAC-GNN-CRF joint sequence labeling model."""

from pathlib import Path
import hashlib
import json

import torch
from torch import nn
from torch.nn import functional as F

from bac_crf_model import BacCRF, collate_batch

from bac_gnn_gat_v1_0 import BacGraphEncoder

from bac_gnn_batch_v1_0 import (
    graph_from_record,
    batch_sentence_graphs,
    load_jsonl
)


# ==================================================
# 1. BAC-GNN semantic fusion
# ==================================================

class SemanticFusion(nn.Module):

    def __init__(self, bac_dim=768, graph_dim=128):

        super().__init__()

        self.bac_dim = bac_dim
        self.graph_dim = graph_dim

        self.W1 = nn.Linear(
            bac_dim,
            bac_dim,
            bias=False
        )

        self.W2 = nn.Linear(
            graph_dim,
            bac_dim,
            bias=False
        )

    def forward(self, H, Q, token_mask):

        if H.ndim != 3 or Q.ndim != 3:
            raise ValueError("Invalid feature rank")

        if H.shape[:2] != Q.shape[:2]:
            raise ValueError("H/Q alignment mismatch")

        if H.shape[-1] != self.bac_dim:
            raise ValueError("Invalid BAC dimension")

        if Q.shape[-1] != self.graph_dim:
            raise ValueError("Invalid GNN dimension")

        if token_mask.shape != H.shape[:2]:
            raise ValueError("Invalid token mask")

        if token_mask.dtype != torch.bool:
            raise ValueError("Expected boolean mask")

        R = self.W1(H) + self.W2(Q)

        return R.masked_fill(
            ~token_mask.unsqueeze(-1), 0.0
        )


# ==================================================
# 2. Independent BAC-GNN-CRF model
# ==================================================

class BacGnnCRF(BacCRF):

    def __init__(
        self,
        model_path,
        num_labels=13,
        dropout=0.1,
        graph_dim=128,
        heads=4
    ):

        super().__init__(
            model_path=model_path,
            num_labels=num_labels,
            dropout=dropout
        )

        bac_dim = self.bert.config.hidden_size

        self.graph_encoder = BacGraphEncoder(
            bac_dim=bac_dim,
            word_dim=200,
            graph_dim=graph_dim,
            heads=heads,
            dropout=dropout,
            lexical_mode="contextual",
            enable_chapter=False
        )

        self.fusion = SemanticFusion(
            bac_dim=bac_dim,
            graph_dim=graph_dim
        )

    def encode_tokens(
        self,
        input_ids,
        attention_mask,
        token_type_ids,
        first_positions,
        token_mask
    ):

        encoded = self.bert(
            input_ids=input_ids,
            attention_mask=attention_mask,
            token_type_ids=token_type_ids
        ).last_hidden_state

        H = torch.gather(
            encoded,
            dim=1,
            index=first_positions.unsqueeze(-1).expand(
                -1, -1, encoded.shape[-1]
            )
        )

        return H.masked_fill(
            ~token_mask.unsqueeze(-1), 0.0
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

        # Do not detach H: CRF gradients must reach BAC.

        Q = self.graph_encoder(
            H,
            token_mask,
            graph_batch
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

    def forward(
        self,
        input_ids,
        attention_mask,
        token_type_ids,
        first_positions,
        token_mask,
        graph_batch,
        labels=None
    ):

        emissions = self.emissions(
            input_ids,
            attention_mask,
            token_type_ids,
            first_positions,
            token_mask,
            graph_batch
        )

        if labels is not None:

            return -self.crf(
                emissions,
                labels,
                mask=token_mask,
                reduction="token_mean"
            )

        return self.crf.decode(
            emissions,
            mask=token_mask
        )


# ==================================================
# 3. Joint sequence and graph batching
# ==================================================

def collate_graph_batch(
    rows,
    graph_records,
    pad_token_id=0
):

    if not rows or len(rows) != len(graph_records):
        raise ValueError("Invalid joint batch")

    graphs = []

    for row, record in zip(rows, graph_records):

        for field in (
            "sample_id",
            "split",
            "source_group"
        ):

            if row[field] != record[field]:
                raise ValueError(
                    "Graph sample mismatch: " + field
                )

        graph = graph_from_record(record)

        if tuple(row["tokens"]) != graph.tokens:
            raise ValueError("Graph text mismatch")

        if graph.chapter_index is not None:
            raise ValueError("Real chapter nodes disabled")

        if graph.num_characters != len(
            row["first_subword_positions"]
        ):
            raise ValueError("Graph position mismatch")

        graphs.append(graph)

    batch = collate_batch(
        rows,
        pad_token_id=pad_token_id
    )

    batch["graph_batch"] = batch_sentence_graphs(
        graphs
    )

    return batch


def move_joint_batch(batch, device):

    return {
        key: (
            value.to(device)
            if torch.is_tensor(value)
            else value
        )
        for key, value in batch.items()
    }


# ==================================================
# 4. Reproducible fusion unit test
# ==================================================

def test_fusion(device):

    torch.manual_seed(20261203)

    fusion = SemanticFusion().to(device)

    H = torch.randn(
        2, 5, 768,
        device=device,
        requires_grad=True
    )

    Q = torch.randn(
        2, 5, 128,
        device=device,
        requires_grad=True
    )

    mask = torch.tensor(
        [
            [True, True, True, True, True],
            [True, True, False, False, False]
        ],
        device=device
    )

    R = fusion(H, Q, mask)

    expected = (
        F.linear(H, fusion.W1.weight)
        + F.linear(Q, fusion.W2.weight)
    ).masked_fill(
        ~mask.unsqueeze(-1), 0.0
    )

    assert R.shape == (2, 5, 768)

    assert torch.allclose(
        R, expected,
        atol=1e-6,
        rtol=1e-5
    )

    assert torch.isfinite(R).all()

    assert torch.count_nonzero(
        R[~mask]
    ).item() == 0

    R[mask].square().mean().backward()

    for tensor in (
        H,
        Q,
        fusion.W1.weight,
        fusion.W2.weight
    ):

        assert tensor.grad is not None

        assert torch.isfinite(
            tensor.grad
        ).all()

        assert tensor.grad.abs().sum().item() > 0

    assert torch.count_nonzero(
        H.grad[~mask]
    ).item() == 0

    assert torch.count_nonzero(
        Q.grad[~mask]
    ).item() == 0

    try:
        fusion(H, Q[:, :4], mask)

    except ValueError:
        pass

    else:
        raise AssertionError(
            "Mismatched features accepted"
        )

    print(
        device,
        "| 融合公式、维度、掩码及双通道梯度：PASS"
    )


def sha256(path):

    digest = hashlib.sha256()

    with path.open("rb") as f:

        for block in iter(
            lambda: f.read(8 * 1024 * 1024), b""
        ):
            digest.update(block)

    return digest.hexdigest()


def validate_joint_model(root):

    from src.ner_training_utils import (
        constrained_decode
    )

    print("=" * 70)
    print("ALG-07.6-07.7 BAC-GNN-CRF联合模型验收")
    print("=" * 70)

    base = root / "datasets/derived"

    data_dir = (
        base / "cclue_ner_bac_aligned_v1_0"
    )

    graph_dir = (
        base / "cclue_sentence_graph_experimental_v1_0"
    )

    gat_report_path = root / (
        "experiments/model_validation/"
        "alg_07_5_1_gat_validation_v1_0.json"
    )

    gat_report = json.loads(
        gat_report_path.read_text(encoding="utf-8")
    )

    assert gat_report["validation"] == "PASS"

    protected = {}

    for relative, digest in (
        gat_report["protected_input_sha256"].items()
    ):

        path = root / relative

        assert sha256(path) == digest, path

        protected[path] = digest

    gat_source = root / "src/bac_gnn_gat_v1_0.py"

    assert sha256(gat_source) == (
        gat_report["module_sha256"]
    )

    protected[gat_source] = sha256(gat_source)

    protected[gat_report_path] = sha256(
        gat_report_path
    )

    manifest_path = data_dir / "encoding_manifest.json"

    manifest = json.loads(
        manifest_path.read_text(encoding="utf-8")
    )

    protected[manifest_path] = sha256(manifest_path)

    assert manifest["model_id"] == (
        "Jihuai/bert-ancient-chinese"
    )

    model_path = Path(manifest["model_path"])

    assert model_path == Path(
        "/mnt/d/bac_model_downloads/"
        "bert-ancient-chinese-safetensors"
    )

    # Pin the original pretrained model identity.

    expected_model_hashes = {
        "model.safetensors": (
            "59da4336cc3b3092f9edf107db0630a425"
            "aa5d342602ca50cb37d750b9f52d9c"
        ),
        "config.json": (
            "b682b1951cb40114661cfc5615bda83"
            "b2ea2cbfb0877d7f9551d95507a82b0c6"
        )
    }

    for name, digest in expected_model_hashes.items():

        path = model_path / name

        assert sha256(path) == digest, path

        protected[path] = digest

    print("既有模型及输入版本：PASS")

    # 1. Fusion tests

    print("\n========== 1. 双通道融合测试 ==========")

    test_fusion(torch.device("cpu"))

    assert torch.cuda.is_available()

    device = torch.device("cuda")

    test_fusion(device)

    print("GPU:", torch.cuda.get_device_name(0))

    # 2. Joint real-data batch

    print("\n========== 2. 真实数据联合批处理 ==========")

    train = load_jsonl(
        data_dir / "train.jsonl"
    )

    records = load_jsonl(
        graph_dir / "train_graphs.jsonl"
    )

    assert len(train) == len(records) == 1521

    row_map = {
        r["sample_id"]: r for r in train
    }

    record_map = {
        r["sample_id"]: r for r in records
    }

    assert len(row_map) == len(record_map) == 1521
    assert set(row_map) == set(record_map)

    selected_ids = [
        "CCLUE-NER-00856",
        "CCLUE-NER-00013"
    ]

    rows = [
        row_map[sid] for sid in selected_ids
    ]

    selected = [
        record_map[sid] for sid in selected_ids
    ]

    assert all(
        r["split"] == "train" for r in rows
    )

    assert selected[0]["num_lexical"] == 38
    assert selected[1]["num_lexical"] == 0

    try:

        collate_graph_batch(
            rows,
            list(reversed(selected))
        )

    except ValueError:

        print("错误图样本配对拒绝：PASS")

    else:

        raise AssertionError(
            "Misaligned graph batch accepted"
        )

    batch = move_joint_batch(
        collate_graph_batch(rows, selected),
        device
    )

    mask = batch["token_mask"]

    assert mask.sum().item() == 174

    assert tuple(mask.shape) == (2, 126)

    # 3. Full model initialization

    print("\n========== 3. 联合模型初始化 ==========")

    torch.manual_seed(20261203)
    torch.cuda.manual_seed_all(20261203)

    torch.cuda.empty_cache()
    torch.cuda.reset_peak_memory_stats()

    model = BacGnnCRF(
        model_path=str(model_path),
        num_labels=13,
        dropout=0.1,
        graph_dim=128,
        heads=4
    ).to(device)

    assert model.bert.config.hidden_size == 768

    assert model.bert.config.vocab_size == 38208

    total_parameters = sum(
        p.numel() for p in model.parameters()
        if p.requires_grad
    )

    print("联合模型可训练参数:", total_parameters)

    # 4. Emissions and CRF decoding

    print("\n========== 4. CRF发射分数与解码 ==========")

    model.eval()

    inputs = {
        k: v
        for k, v in batch.items()
        if k != "labels"
    }

    mapping = manifest["label_to_id"]

    id_to_label = [
        tag
        for tag, index in sorted(
            mapping.items(),
            key=lambda item: item[1]
        )
    ]

    assert len(id_to_label) == 13

    with torch.no_grad():

        emissions = model.emissions(**inputs)

        assert emissions.shape == (2, 126, 13)

        assert torch.isfinite(emissions).all()

        assert torch.count_nonzero(
            emissions[~mask]
        ).item() == 0

        decoded = model(**inputs)

        assert [len(x) for x in decoded] == [
            126, 48
        ]

        constrained = constrained_decode(
            model.crf,
            emissions,
            mask,
            id_to_label
        )

        assert [len(x) for x in constrained] == [
            126, 48
        ]

        for sequence in constrained:

            previous = "O"

            for idx in sequence:

                tag = id_to_label[int(idx)]

                if tag.startswith("I-"):

                    assert previous in (
                        "B-" + tag[2:],
                        tag
                    )

                previous = tag

        # Test a batch containing no lexical nodes.

        empty_batch = move_joint_batch(
            collate_graph_batch(
                [rows[1]],
                [selected[1]]
            ),
            device
        )

        empty_batch.pop("labels")

        empty_emissions = model.emissions(
            **empty_batch
        )

        assert empty_emissions.shape == (
            1, 48, 13
        )

        assert torch.isfinite(
            empty_emissions
        ).all()

    print("发射分数:", tuple(emissions.shape))
    print("CRF解码长度:", [len(x) for x in decoded])
    print("BIO约束解码：PASS")
    print("纯字符图完整模型：PASS")

    # 5. True end-to-end CRF backward

    print("\n========== 5. 端到端梯度验收 ==========")

    model.train()
    model.zero_grad(set_to_none=True)

    captured = {}

    def capture_features(module, args, output):

        H = args[0]

        H.retain_grad()
        output.retain_grad()

        captured["H"] = H
        captured["Q"] = output

    hook = model.graph_encoder.register_forward_hook(
        capture_features
    )

    try:

        loss = model(**batch)

    finally:

        hook.remove()

    assert loss.ndim == 0
    assert torch.isfinite(loss)
    assert loss.item() >= 0

    H = captured["H"]
    Q = captured["Q"]

    assert H.grad_fn is not None
    assert Q.grad_fn is not None

    assert H.shape == (2, 126, 768)
    assert Q.shape == (2, 126, 128)

    # Independently verify the graph path Q -> H.

    graph_grad = torch.autograd.grad(
        Q[mask].square().mean(),
        H,
        retain_graph=True
    )[0]

    assert torch.isfinite(graph_grad).all()

    assert graph_grad.abs().sum().item() > 0

    # True CRF loss backward, without optimizer updates.

    loss.backward()

    for name, tensor in (("H", H), ("Q", Q)):

        assert tensor.grad is not None

        assert torch.isfinite(
            tensor.grad
        ).all(), name

        assert tensor.grad.abs().sum().item() > 0

        assert torch.count_nonzero(
            tensor.grad[~mask]
        ).item() == 0

    gradient_groups = {
        "BAC": model.bert,
        "character_projection": (
            model.graph_encoder.character_projection
        ),
        "lexical_projection": (
            model.graph_encoder.lexical_projection
        ),
        "GAT_layer_1": model.graph_encoder.gat1,
        "GAT_layer_2": model.graph_encoder.gat2,
        "fusion_W1": model.fusion.W1,
        "fusion_W2": model.fusion.W2,
        "classifier": model.classifier,
        "CRF": model.crf
    }

    gradient_report = {}

    for name, layer in gradient_groups.items():

        gradients = [
            p.grad
            for p in layer.parameters()
            if p.requires_grad
        ]

        assert gradients

        assert all(
            g is not None
            for g in gradients
        ), name

        assert all(
            torch.isfinite(g).all()
            for g in gradients
        ), name

        magnitude = sum(
            float(g.abs().sum().item())
            for g in gradients
        )

        assert magnitude > 0, name

        gradient_report[name] = magnitude

        print(
            name,
            "| gradient_abs_sum:",
            magnitude,
            "| PASS"
        )

    torch.cuda.synchronize()

    peak_memory_mb = round(
        torch.cuda.max_memory_allocated()
        / 1024**2,
        2
    )

    print("CRF token_mean loss:", loss.item())
    print("GPU峰值显存MB:", peak_memory_mb)

    # 6. Existing artifact protection

    for path, digest in protected.items():

        assert sha256(path) == digest, path

    print("已有输入及预训练权重保护：PASS")

    print("端到端CRF梯度传播：PASS")

    return {
        "task": "ALG-07.6-07.7",
        "version": "1.0",
        "model": "BAC-GNN-CRF",
        "experiment_variant": (
            "TRAIN_DERIVED_LEXICON_CONTEXTUAL"
        ),
        "encoder_model": manifest["model_id"],
        "encoder_revision": manifest["model_revision"],
        "fusion_formula": "R=W1H+W2Q",
        "bac_dim": 768,
        "graph_dim": 128,
        "fusion_dim": 768,
        "gat_layers": 2,
        "attention_heads": 4,
        "num_labels": 13,
        "trainable_parameters": total_parameters,
        "real_samples": selected_ids,
        "valid_tokens": 174,
        "emission_shape": list(emissions.shape),
        "crf_loss": float(loss.item()),
        "gradient_absolute_sums": gradient_report,
        "graph_to_bac_feature_gradient": True,
        "peak_gpu_memory_mb": peak_memory_mb,
        "cpu_fusion_test": "PASS",
        "gpu_fusion_test": "PASS",
        "sample_alignment_test": "PASS",
        "empty_lexical_graph_test": "PASS",
        "constrained_crf_decode_test": "PASS",
        "end_to_end_backward": "PASS",
        "protected_input_sha256": {
            str(path): digest
            for path, digest in protected.items()
        },
        "external_embeddings_integrated": False,
        "chapter_nodes_enabled": False,
        "optimizer_updates": 0,
        "training_performed": False,
        "dev_set_used": False,
        "test_set_used": False,
        "validation": "PASS"
    }


if __name__ == "__main__":

    root = Path(__file__).resolve().parents[1]

    result = validate_joint_model(root)

    print(json.dumps(
        result,
        ensure_ascii=False,
        indent=2,
        allow_nan=False
    ))
