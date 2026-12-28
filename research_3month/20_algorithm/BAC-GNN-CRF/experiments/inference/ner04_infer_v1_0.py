"""NER-04 独立古文实体识别推理接口。"""

import sys
import json
import argparse
import hashlib
from pathlib import Path
from datetime import datetime

import numpy as np
import torch
from transformers import AutoTokenizer

ROOT = Path(__file__).resolve().parents[2]

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments"))

from train_ner04_bac_gnn_crf_external_v1_1 import (
    BacGnnCrfExternal
)
from bac_gnn_graph_v1_0 import build_sentence_graph
from bac_gnn_lexicon_v1_0 import FullLexiconMatcher
from bac_gnn_batch_v1_0 import batch_sentence_graphs
from src.ner_training_utils import constrained_decode

FROOT = Path("/mnt/f/BAC+LightRAG")

RUN = (
    FROOT
    / "bac_gnn_crf_research/experiments"
    / "NER_04_bac_gnn_crf_external_v1_1"
)

CHECKPOINT = RUN / "epoch_03.pt"

EXPECTED_SHA = (
    "d5cc9cb29eefc915ffbd6d1d69d6a39dc"
    "756e678ffdc07558cd1bf59e18df83c"
)

VECTOR_SHA = (
    "5515923c7e67cdc7eb42996546e0bad273"
    "c8452f3bfad6db0794e51c848d151b"
)

DATA = ROOT / (
    "datasets/derived/cclue_ner_bac_aligned_v1_0"
)


def sha256(path):
    h = hashlib.sha256()

    with path.open("rb") as f:
        for chunk in iter(
            lambda: f.read(8 * 1024 * 1024), b""
        ):
            h.update(chunk)

    return h.hexdigest()


def load_external_resource():
    filename = (
        "light_Tencent_AILab_ChineseEmbedding.bin"
    )

    candidates = [
        FROOT / "bac_embedding_resources"
        / "tencent_light_143613_200d" / filename,
        Path("/mnt/f/bac_embedding_resources")
        / "tencent_light_143613_200d" / filename,
    ]

    existing = [p for p in candidates if p.is_file()]

    if not existing:
        existing = list(FROOT.rglob(filename))

    valid = [
        p for p in existing
        if sha256(p) == VECTOR_SHA
    ]

    if not valid:
        raise FileNotFoundError(
            "未找到SHA256一致的正式外部词向量资源"
        )

    path = valid[0]

    mapping = {}

    with path.open("rb") as f:
        count, dim = map(
            int, f.readline().split()
        )

        assert (count, dim) == (143613, 200)

        vectors = np.empty(
            (count, dim), dtype=np.float32
        )

        for i in range(count):
            chars = bytearray()

            while True:
                ch = f.read(1)

                if not ch:
                    raise EOFError("词向量读取中断")

                if ch in (b"\r", b"\n") and not chars:
                    continue

                if ch == b" ":
                    break

                chars.extend(ch)

            word = chars.decode("utf-8")

            assert word not in mapping

            raw = f.read(dim * 4)

            assert len(raw) == dim * 4

            vectors[i] = np.frombuffer(
                raw, dtype="<f4"
            )

            mapping[word] = i

        assert not f.read().strip(b" \r\n\t")

    assert np.isfinite(vectors).all()

    print("外部词向量资源:", path)
    print("完整轻量词表:", len(mapping))

    return mapping, vectors


def encode_tokens(tokens, tokenizer):
    ids = [tokenizer.cls_token_id]
    positions = []

    for token in tokens:
        positions.append(len(ids))

        pieces = tokenizer.encode(
            token,
            add_special_tokens=False
        )

        ids.extend(
            pieces or [tokenizer.unk_token_id]
        )

    ids.append(tokenizer.sep_token_id)

    if len(ids) > 130:
        raise ValueError(
            "文本超过原训练样本编码长度范围，请先分段"
        )

    return ids, positions


def decode_entities(text, tags):
    entities = []
    start = None
    entity_type = None

    for i, tag in enumerate(tags + ["O"]):

        if tag.startswith("B-") or tag == "O":

            if start is not None:
                entities.append({
                    "name": text[start:i],
                    "type": entity_type,
                    "start": start,
                    "end": i
                })

            start = None
            entity_type = None

            if tag.startswith("B-"):
                start = i
                entity_type = tag[2:]

        elif tag.startswith("I-"):
            assert start is not None
            assert entity_type == tag[2:]

    return entities


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--text", required=True)

    args = parser.parse_args()

    text = args.text

    assert text.strip()

    print("========== 1. 初始化推理接口 ==========")

    manifest = json.loads(
        (DATA / "encoding_manifest.json")
        .read_text(encoding="utf-8")
    )

    model_path = Path(manifest["model_path"])

    tokenizer = AutoTokenizer.from_pretrained(
        str(model_path),
        local_files_only=True,
        trust_remote_code=False
    )

    labels = [
        tag for tag, index in sorted(
            manifest["label_to_id"].items(),
            key=lambda x: x[1]
        )
    ]

    # 用一条已有开发集记录检查推理编码是否
    # 与正式训练时的字符对齐方式一致。
    with (DATA / "dev.jsonl").open(
        encoding="utf-8"
    ) as f:
        reference = json.loads(next(f))

    ref_ids, ref_positions = encode_tokens(
        reference["tokens"], tokenizer
    )

    assert ref_ids == reference["input_ids"]
    assert ref_positions == (
        reference["first_subword_positions"]
    )

    print("PASS：训练与推理字符编码一致")

    print("\n========== 2. 外部词典与图构建 ==========")

    mapping, vectors = load_external_resource()

    # 使用与正式训练相同的外部词典过滤规则。
    terms = [
        w for w in mapping
        if len(w) >= 2
        and not any(c.isspace() for c in w)
    ]

    matcher = FullLexiconMatcher(terms)

    tokens = list(text)

    matches = matcher.match(tokens)

    graph = build_sentence_graph(
        tokens,
        matches,
        chapter_title=None,
        chapter_verified=False
    )

    graph_batch = batch_sentence_graphs([graph])

    print("字符节点:", graph.num_characters)
    print("词语节点:", graph.num_lexical)
    print("图边数量:", len(graph.edges))

    print("\n========== 3. 加载正式模型 ==========")

    assert sha256(CHECKPOINT) == EXPECTED_SHA

    allowed = [
        np.core.multiarray._reconstruct,
        np.ndarray,
        np.dtype,
        type(np.dtype(np.uint32))
    ]

    with torch.serialization.safe_globals(allowed):
        state = torch.load(
            CHECKPOINT,
            map_location="cpu",
            weights_only=True
        )

    assert state["epoch"] == 3

    weights = state.pop("model_state_dict")

    del state

    model = BacGnnCrfExternal(
        model_path=str(model_path),
        word_to_id=mapping,
        word_vectors=vectors,
        num_labels=len(labels),
        dropout=0.1,
        graph_dim=128,
        heads=4
    )

    model.load_state_dict(weights, strict=True)

    del weights

    device = torch.device(
        "cuda" if torch.cuda.is_available()
        else "cpu"
    )

    model = model.to(device)
    model.eval()

    print("PASS：正式模型权重严格匹配")
    print("推理设备:", device)

    print("\n========== 4. 古文实体识别 ==========")

    ids, positions = encode_tokens(
        tokens, tokenizer
    )

    input_ids = torch.tensor(
        [ids], dtype=torch.long, device=device
    )

    mask = torch.ones(
        (1, len(tokens)),
        dtype=torch.bool,
        device=device
    )

    with torch.inference_mode():

        emissions = model.emissions(
            input_ids=input_ids,
            attention_mask=torch.ones_like(input_ids),
            token_type_ids=torch.zeros_like(input_ids),
            first_positions=torch.tensor(
                [positions],
                dtype=torch.long,
                device=device
            ),
            token_mask=mask,
            graph_batch=graph_batch
        )

        assert torch.isfinite(emissions).all()

        predicted = constrained_decode(
            model.crf,
            emissions,
            mask,
            labels
        )[0]

    tags = [labels[i] for i in predicted]

    assert len(tokens) == len(tags)

    entities = decode_entities(text, tags)

    for entity in entities:
        assert text[
            entity["start"]:entity["end"]
        ] == entity["name"]

    result = {
        "task": "ALG-13",
        "model": "NER-04",
        "checkpoint": str(CHECKPOINT),
        "checkpoint_sha256": EXPECTED_SHA,
        "validation": "SMOKE_PASS",
        "text": text,
        "tokens": tokens,
        "bio_tags": tags,
        "entities": entities,
        "lexical_nodes": graph.num_lexical,
        "chapter_nodes_enabled": False,
        "test_set_used": False,
        "training_performed": False,
        "offset_convention": "0-based, end-exclusive"
    }

    print(json.dumps(
        result, ensure_ascii=False, indent=2
    ))

    print("\n========== 5. 保存推理结果 ==========")

    output_dir = ROOT / "experiments/inference_results"

    output_dir.mkdir(
        parents=True, exist_ok=True
    )

    output = output_dir / (
        "ner04_smoke_"
        + datetime.now().strftime(
            "%Y%m%d_%H%M%S_%f"
        )
        + ".json"
    )

    with output.open("x", encoding="utf-8") as f:
        json.dump(
            result, f,
            ensure_ascii=False,
            indent=2
        )

    print("结果路径:", output)
    print("RESULT: NER04_INFERENCE_SMOKE_PASS")


if __name__ == "__main__":
    main()
