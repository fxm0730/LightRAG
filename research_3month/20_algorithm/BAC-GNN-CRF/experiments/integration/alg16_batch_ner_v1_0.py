import json
import runpy
import time
import hashlib
from pathlib import Path
from collections import defaultdict

ROOT = Path("/home/fangx/bac_gnn_crf_research")
RESULT = ROOT / "experiments/integration/results"

INFER = ROOT / "experiments/inference/ner04_infer_v1_0.py"
INPUT = RESULT / "alg16_batch_ner_inputs_v1_0.json"
PAGES = RESULT / "alg16_source_pages_v1_0.json"
OUTPUT = RESULT / "alg16_batch_ner_results_v1_0.json"

def sha_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def main():

    if OUTPUT.exists():
        previous = json.loads(
            OUTPUT.read_text(encoding="utf-8")
        )
        assert previous["status"] == "BATCH_NER_PASS"
        print("已有完整批量推理成果，跳过重复推理")
        print(OUTPUT)
        return

    started = time.perf_counter()

    # 直接复用已验收代码，不执行其main函数。
    api = runpy.run_path(str(INFER))

    torch = api["torch"]
    np = api["np"]

    encode_tokens = api["encode_tokens"]
    decode_entities = api["decode_entities"]

    data = json.loads(INPUT.read_text(encoding="utf-8"))

    pages = json.loads(
        PAGES.read_text(encoding="utf-8")
    )["sources"]

    page_map = {p["source_id"]: p for p in pages}

    manifest = json.loads(
        (api["DATA"] / "encoding_manifest.json")
        .read_text(encoding="utf-8")
    )

    model_path = Path(manifest["model_path"])

    labels = [
        tag for tag, index in sorted(
            manifest["label_to_id"].items(),
            key=lambda x: x[1]
        )
    ]

    print("========== ALG-16.6 模型初始化 ==========")

    tokenizer = api["AutoTokenizer"].from_pretrained(
        str(model_path),
        local_files_only=True,
        trust_remote_code=False
    )

    # 一次性核验全部真实文本编码长度。
    encoded = []

    for window in data["windows"]:

        text = window["text"]

        page = page_map[window["source_id"]]

        assert page["text"][
            window["page_start"]:window["page_end"]
        ] == text

        assert sha_text(text) == window["text_sha256"]

        ids, positions = encode_tokens(
            list(text), tokenizer
        )

        encoded.append((window, ids, positions))

    print("推理窗口数:", len(encoded))
    print("最大编码长度:", max(
        len(ids) for _, ids, _ in encoded
    ))
    print("PASS：全部窗口未超过训练编码长度")

    # 外部资源只加载一次。
    mapping, vectors = api["load_external_resource"]()

    terms = [
        w for w in mapping
        if len(w) >= 2
        and not any(c.isspace() for c in w)
    ]

    matcher = api["FullLexiconMatcher"](terms)

    checkpoint = api["CHECKPOINT"]

    expected = (
        "d5cc9cb29eefc915ffbd6d1d69d6a39dc"
        "756e678ffdc07558cd1bf59e18df83c"
    )

    assert api["EXPECTED_SHA"] == expected
    assert api["sha256"](checkpoint) == expected

    allowed = [
        np.core.multiarray._reconstruct,
        np.ndarray,
        np.dtype,
        type(np.dtype(np.uint32))
    ]

    with torch.serialization.safe_globals(allowed):
        state = torch.load(
            checkpoint,
            map_location="cpu",
            weights_only=True
        )

    assert state["epoch"] == 3

    weights = state.pop("model_state_dict")
    del state

    model = api["BacGnnCrfExternal"](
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
        "cuda" if torch.cuda.is_available() else "cpu"
    )

    model = model.to(device)
    model.eval()

    print("推理设备:", device)
    print("外部词典词条:", len(mapping))
    print("PASS：正式模型单次加载完成")

    print("\n========== ALG-16.7 批量NER推理 ==========")

    window_results = []
    page_candidates = defaultdict(list)

    inference_started = time.perf_counter()

    with torch.inference_mode():

        for index, (window, ids, positions) in enumerate(
            encoded, 1
        ):

            text = window["text"]
            tokens = list(text)

            matches = matcher.match(tokens)

            graph = api["build_sentence_graph"](
                tokens,
                matches,
                chapter_title=None,
                chapter_verified=False
            )

            graph_batch = api["batch_sentence_graphs"](
                [graph]
            )

            input_ids = torch.tensor(
                [ids],
                dtype=torch.long,
                device=device
            )

            mask = torch.ones(
                (1, len(tokens)),
                dtype=torch.bool,
                device=device
            )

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

            prediction = api["constrained_decode"](
                model.crf,
                emissions,
                mask,
                labels
            )[0]

            tags = [labels[i] for i in prediction]

            assert len(tags) == len(text)

            entities = decode_entities(text, tags)

            page = page_map[window["source_id"]]

            for entity in entities:

                start = (
                    window["page_start"] + entity["start"]
                )

                end = (
                    window["page_start"] + entity["end"]
                )

                assert page["text"][start:end] == (
                    entity["name"]
                )

                boundary = (
                    (
                        entity["start"] == 0
                        and window["page_start"] > 0
                    )
                    or (
                        entity["end"] == len(text)
                        and window["page_end"]
                            < len(page["text"])
                    )
                )

                page_candidates[window["source_id"]].append({
                    "name": entity["name"],
                    "type": entity["type"],
                    "start": start,
                    "end": end,
                    "window_id": window["window_id"],
                    "internal_boundary": boundary
                })

            window_results.append({
                "window_id": window["window_id"],
                "source_id": window["source_id"],
                "text": text,
                "bio_tags": tags,
                "entities": entities,
                "lexical_nodes": graph.num_lexical
            })

            if index % 10 == 0 or index == len(encoded):
                print(
                    f"完成 {index}/{len(encoded)} 个窗口",
                    flush=True
                )

    if device.type == "cuda":
        torch.cuda.synchronize()

    inference_seconds = (
        time.perf_counter() - inference_started
    )

    print("\n========== ALG-16.8 实体合并审计 ==========")

    page_results = []

    for page_index, page in enumerate(pages, 1):

        predictions = page_candidates[page["source_id"]]

        groups = defaultdict(list)

        for entity in predictions:
            key = (
                entity["start"],
                entity["end"],
                entity["type"]
            )
            groups[key].append(entity)

        candidates = []

        for i, (key, items) in enumerate(
            sorted(groups.items()), 1
        ):

            start, end, kind = key

            candidates.append({
                "candidate_id": f"P{page_index:02d}-NER-{i:03d}",
                "entity_name": page["text"][start:end],
                "ner_type": kind,
                "start": start,
                "end": end,
                "support_windows": sorted({
                    x["window_id"] for x in items
                }),
                "boundary_only": all(
                    x["internal_boundary"] for x in items
                ),
                "conflicts": [],
                "confidence": None,
                "status": "UNVERIFIED_CANDIDATE"
            })

        # 不擅自裁定重叠实体或类型冲突。
        for i, a in enumerate(candidates):
            for b in candidates[i+1:]:

                overlap = (
                    max(a["start"], b["start"])
                    < min(a["end"], b["end"])
                )

                if overlap:
                    a["conflicts"].append(
                        b["candidate_id"]
                    )
                    b["conflicts"].append(
                        a["candidate_id"]
                    )

        guided = [
            c for c in candidates
            if not c["boundary_only"]
            and not c["conflicts"]
        ]

        payload = {
            "schema_version": "NER_LIGHTRAG_BRIDGE_V1",
            "source_kind": "jilin_tongzhi_pilot_page",
            "source_id": page["source_id"],
            "file_path": page["file_path"],
            "source_sha256": sha_text(page["text"]),
            "source_text": page["text"],
            "offset_convention": "0-based,end-exclusive",
            "candidates": [
                {
                    **c,
                    "evidence": c["entity_name"],
                    "model": "NER-04"
                }
                for c in guided
            ],
            "relation_status": "PENDING_EXTRACTION",
            "schema_mapping_status": "PENDING",
            "approved_for_graph_insert": False,
            "validation": "BATCH_NER_PASS"
        }

        page_results.append({
            "source_id": page["source_id"],
            "file_path": page["file_path"],
            "raw_prediction_count": len(predictions),
            "unique_candidate_count": len(candidates),
            "guided_candidate_count": len(guided),
            "all_candidates": candidates,
            "lightrag_payload": payload
        })

        print(
            page["file_path"],
            "| 原始预测:", len(predictions),
            "| 去重实体:", len(candidates),
            "| 协同候选:", len(guided)
        )

    print("\n========== ALG-16.9 成果保存 ==========")

    assert len(window_results) == len(data["windows"])

    result = {
        "task": "ALG-16.6-16.9",
        "status": "BATCH_NER_PASS",
        "model": "NER-04",
        "checkpoint_sha256": expected,
        "inference_source_sha256": api["sha256"](INFER),
        "input_sha256": api["sha256"](INPUT),
        "device": str(device),
        "window_count": len(window_results),
        "page_count": len(page_results),
        "inference_seconds": inference_seconds,
        "total_seconds": time.perf_counter() - started,
        "window_results": window_results,
        "page_results": page_results,
        "test_set_used": False,
        "training_performed": False,
        "formal_graph_modified": False,
        "performance_gain_proven": False
    }

    with OUTPUT.open("x", encoding="utf-8") as f:
        json.dump(
            result, f,
            ensure_ascii=False, indent=2
        )

    print("原文页数:", len(page_results))
    print("窗口数:", len(window_results))

    print("去重后候选实体总数:", sum(
        p["unique_candidate_count"]
        for p in page_results
    ))

    print("进入协同抽取的候选实体数:", sum(
        p["guided_candidate_count"]
        for p in page_results
    ))

    print("推理耗时:", round(inference_seconds, 2), "秒")
    print("成果路径:", OUTPUT)
    print("RESULT: BATCH_NER_PASS")

if __name__ == "__main__":
    main()
