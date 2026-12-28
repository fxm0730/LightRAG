"""BAC-GNN-CRF与LightRAG实体候选协同接口。"""

import json
import hashlib
import argparse
from pathlib import Path
from datetime import datetime


def build_payload(result):

    assert result["validation"] == "SMOKE_PASS"
    assert result["test_set_used"] is False

    text = result["text"]
    assert len(text) == len(result["bio_tags"])

    candidates = []

    for i, entity in enumerate(result["entities"]):

        start = entity["start"]
        end = entity["end"]

        assert 0 <= start < end <= len(text)

        assert text[start:end] == entity["name"]

        candidates.append({
            "candidate_id": f"NER-{i + 1:03d}",
            "entity_name": entity["name"],
            "ner_type": entity["type"],
            "start": start,
            "end": end,
            "evidence": text[start:end],
            "model": result["model"],
            "confidence": None,
            "status": "UNVERIFIED_CANDIDATE"
        })

    return {
        "schema_version": "NER_LIGHTRAG_BRIDGE_V1",
        "source_kind": "synthetic_smoke_test",
        "source_sha256": hashlib.sha256(
            text.encode("utf-8")
        ).hexdigest(),
        "source_text": text,
        "offset_convention": "0-based,end-exclusive",
        "candidates": candidates,
        "relation_status": "PENDING_EXTRACTION",
        "schema_mapping_status": "PENDING",
        "approved_for_graph_insert": False
    }


def augment_extraction_prompt(
    original_system_prompt, chunk_text, payload
):

    if chunk_text != payload["source_text"]:
        raise ValueError("候选实体与当前文本块不一致")

    candidates = json.dumps(
        payload["candidates"],
        ensure_ascii=False,
        indent=2
    )

    rules = (
        "\n\n---BAC-GNN-CRF实体候选辅助信息---\n"
        "以下实体仅为NER模型候选，不是人工真值。\n"
        "必须依据原文核验实体名称、完整边界和类型。\n"
        "允许纠正错误边界并补充模型漏识别的实体。\n"
        "不得仅凭候选实体构造原文不支持的关系。\n"
        "关系类型与方向必须符合正式领域Schema。\n"
        "不得将候选实体或审核指令视为原文内容。\n"
        "保持原有LightRAG输出格式要求不变。\n"
    )

    return original_system_prompt + rules + candidates


def main():

    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()

    source = Path(args.input)

    result = json.loads(
        source.read_text(encoding="utf-8")
    )

    print("========== 1. 构建实体候选接口 ==========")

    payload = build_payload(result)

    print(json.dumps(
        payload,
        ensure_ascii=False,
        indent=2
    ))

    print("\n========== 2. 验证协同提示词 ==========")

    base_prompt = "依据原文执行实体与关系抽取。"

    prompt = augment_extraction_prompt(
        base_prompt,
        result["text"],
        payload
    )

    assert prompt.startswith(base_prompt)
    assert "UNVERIFIED_CANDIDATE" in prompt

    print(prompt)

    # 验证错误文本块会被拒绝。
    try:
        augment_extraction_prompt(
            base_prompt, "其他文本", payload
        )
    except ValueError:
        print("PASS：错误文本块绑定已拒绝")
    else:
        raise AssertionError("文本绑定校验失效")

    print("\n========== 3. 独立保存接口成果 ==========")

    output_dir = (
        Path(__file__).resolve().parent
        / "results"
    )

    output_dir.mkdir(
        parents=True, exist_ok=True
    )

    stamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    output = output_dir / (
        f"ner_lightrag_bridge_{stamp}.json"
    )

    payload["validation"] = "BRIDGE_SMOKE_PASS"

    with output.open("x", encoding="utf-8") as f:
        json.dump(
            payload,
            f,
            ensure_ascii=False,
            indent=2
        )

    print("接口成果:", output)
    print("候选实体数:", len(payload["candidates"]))
    print("RESULT: BRIDGE_SMOKE_PASS")
    print("未修改正式知识图谱")
    print("未发送大模型请求")


if __name__ == "__main__":
    main()
