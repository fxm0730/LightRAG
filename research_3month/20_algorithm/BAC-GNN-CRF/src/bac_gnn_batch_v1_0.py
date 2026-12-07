"""Experimental sentence graphs and PyG batching for BAC-GNN-CRF."""

from pathlib import Path
from collections import Counter
import hashlib
import json

import torch
from torch_geometric.data import Data, Batch

from bac_gnn_graph_v1_0 import (
    CHARACTER,
    LEXICAL,
    CHAPTER,
    LexicalMatch,
    build_sentence_graph
)

from bac_gnn_lexicon_v1_0 import (
    FullLexiconMatcher,
    training_group_terms
)


def sha256(path):
    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def load_jsonl(path):
    with path.open(encoding="utf-8") as f:
        return [
            json.loads(line)
            for line in f
            if line.strip()
        ]


# ==================================================
# 1. 单张图转换为PyG Data
# ==================================================

def to_pyg_data(graph):

    edge_index = torch.tensor(
        graph.edges,
        dtype=torch.long
    ).reshape(-1, 2).t().contiguous()

    node_type = torch.tensor(
        graph.node_types,
        dtype=torch.long
    )

    data = Data(
        edge_index=edge_index,
        node_type=node_type,
        num_nodes=graph.num_nodes
    )

    data.validate(raise_on_error=True)

    return data


# ==================================================
# 2. 多张图批处理
# ==================================================

def batch_sentence_graphs(graphs):

    graphs = tuple(graphs)

    if not graphs:
        raise ValueError("Empty graph batch")

    batch = Batch.from_data_list([
        to_pyg_data(graph)
        for graph in graphs
    ])

    char_idx = torch.where(
        batch.node_type == CHARACTER
    )[0]

    lexical_idx = torch.where(
        batch.node_type == LEXICAL
    )[0]

    chapter_idx = torch.where(
        batch.node_type == CHAPTER
    )[0]

    char_batch = batch.batch[char_idx]

    char_position = (
        char_idx - batch.ptr[char_batch]
    )

    lexical_words = tuple(
        match.word
        for graph in graphs
        for match in graph.lexical_matches
    )

    return {
        "edge_index": batch.edge_index,
        "node_type": batch.node_type,
        "node_batch": batch.batch,
        "graph_ptr": batch.ptr,
        "character_node_index": char_idx,
        "character_batch_index": char_batch,
        "character_token_index": char_position,
        "lexical_node_index": lexical_idx,
        "lexical_words": lexical_words,
        "chapter_node_index": chapter_idx,
        "chapter_batch_index": batch.batch[chapter_idx]
    }


# ==================================================
# 3. 批处理正确性检查
# ==================================================

def validate_batch(graphs, result):

    offset = 0
    expected_edges = []
    expected_types = []
    expected_chars = []
    expected_char_batch = []
    expected_positions = []
    expected_lexical = []
    expected_words = []
    expected_chapters = []
    expected_chapter_batch = []
    expected_node_batch = []
    expected_ptr = [0]

    for i, graph in enumerate(graphs):

        expected_types.extend(graph.node_types)

        expected_node_batch.extend(
            [i] * graph.num_nodes
        )

        expected_edges.extend(
            (a + offset, b + offset)
            for a, b in graph.edges
        )

        for j in range(graph.num_characters):

            expected_chars.append(offset + j)
            expected_char_batch.append(i)
            expected_positions.append(j)

        for j, match in enumerate(
            graph.lexical_matches
        ):
            expected_lexical.append(
                offset + graph.num_characters + j
            )
            expected_words.append(match.word)

        if graph.chapter_index is not None:

            expected_chapters.append(
                offset + graph.chapter_index
            )

            expected_chapter_batch.append(i)

        offset += graph.num_nodes
        expected_ptr.append(offset)

    expected_edge_tensor = torch.tensor(
        expected_edges,
        dtype=torch.long
    ).reshape(-1, 2).t().contiguous()

    assert torch.equal(
        result["edge_index"],
        expected_edge_tensor
    )

    expected = {
        "node_type": expected_types,
        "node_batch": expected_node_batch,
        "graph_ptr": expected_ptr,
        "character_node_index": expected_chars,
        "character_batch_index": expected_char_batch,
        "character_token_index": expected_positions,
        "lexical_node_index": expected_lexical,
        "chapter_node_index": expected_chapters,
        "chapter_batch_index": expected_chapter_batch
    }

    for key, values in expected.items():

        assert result[key].dtype == torch.long

        assert result[key].tolist() == values, key

    assert result["lexical_words"] == tuple(
        expected_words
    )

    edge_index = result["edge_index"]

    if edge_index.numel():

        assert edge_index.min().item() >= 0
        assert edge_index.max().item() < offset

        owners = result["node_batch"]

        assert torch.equal(
            owners[edge_index[0]],
            owners[edge_index[1]]
        ), "Cross-sentence edge detected"

    return True


# ==================================================
# 4. 图数据序列化与恢复
# ==================================================

def graph_record(row, graph):

    return {
        "sample_id": row["sample_id"],
        "split": row["split"],
        "source_group": row["source_group"],
        "tokens": list(graph.tokens),
        "lexical_matches": [
            {
                "start": m.start,
                "end": m.end,
                "word": m.word
            }
            for m in graph.lexical_matches
        ],
        "node_types": list(graph.node_types),
        "edges": [list(edge) for edge in graph.edges],
        "num_nodes": graph.num_nodes,
        "num_characters": graph.num_characters,
        "num_lexical": graph.num_lexical,
        "chapter_node_enabled": False
    }


def graph_from_record(record):

    assert record["chapter_node_enabled"] is False

    matches = [
        LexicalMatch(
            item["start"],
            item["end"],
            item["word"]
        )
        for item in record["lexical_matches"]
    ]

    graph = build_sentence_graph(
        record["tokens"],
        matches
    )

    assert list(graph.node_types) == record["node_types"]

    assert [list(e) for e in graph.edges] == record["edges"]

    assert graph.num_nodes == record["num_nodes"]

    assert graph.num_characters == record["num_characters"]

    assert graph.num_lexical == record["num_lexical"]

    return graph


# ==================================================
# 5. 合成数据单元测试
# ==================================================

def self_test():

    tokens = tuple("吉林将军署")

    matcher = FullLexiconMatcher([
        "吉林", "将军", "将军署"
    ])

    g1 = build_sentence_graph(
        tokens,
        matcher.match(tokens)
    )

    g2 = build_sentence_graph(
        tuple("山川")
    )

    g3 = build_sentence_graph(
        tuple("吉林"),
        [LexicalMatch(0, 2, "吉林")],
        chapter_title="合成测试章节",
        chapter_verified=True
    )

    data = to_pyg_data(g1)

    assert data.num_nodes == 8
    assert tuple(data.edge_index.shape) == (2, 14)
    print("单图PyG转换：PASS")

    empty_edges = to_pyg_data(g2)

    assert tuple(
        empty_edges.edge_index.shape
    ) == (2, 0)

    print("无词语节点及空边兼容：PASS")

    result = batch_sentence_graphs([g1, g2, g3])

    assert validate_batch(
        [g1, g2, g3],
        result
    )

    print("不同长度图的批处理与边偏移：PASS")
    print("字符位置和词语位置映射：PASS")
    print("无跨句子错误连接：PASS")

    assert len(
        result["chapter_node_index"]
    ) == 1

    print("合成章节节点接口：PASS")

    fake_row = {
        "sample_id": "SYNTHETIC",
        "split": "synthetic",
        "source_group": "SYNTHETIC"
    }

    assert graph_from_record(
        graph_record(fake_row, g1)
    ) == g1

    print("图数据序列化与恢复：PASS")

    try:
        batch_sentence_graphs([])
    except ValueError:
        print("拒绝空批次：PASS")
    else:
        raise AssertionError("Empty batch accepted")

    print("合成数据单元测试：8/8 PASS")


# ==================================================
# 6. 构建真实训练及验证图
# ==================================================

def main(root, module_content):

    print("=" * 70)
    print("ALG-07.4.4 真实文本图构建与PyG批处理")
    print("=" * 70)

    base = root / "datasets/derived"

    data_dir = base / "cclue_ner_bac_aligned_v1_0"

    review_dir = (
        base / "cclue_entity_lexicon_review_v1_0"
    )

    policy_path = base / (
        "cclue_chapter_knowledge_policy_v1_0/"
        "chapter_node_policy.jsonl"
    )

    out = base / "cclue_sentence_graph_experimental_v1_0"

    staging = out.with_name(out.name + ".tmp")

    target = root / "src/bac_gnn_batch_v1_0.py"

    assert not out.exists(), "禁止覆盖图成果"
    assert not staging.exists(), "临时目录已存在"

    if target.exists():
        assert target.read_bytes() == module_content

    review_path = (
        review_dir / "lexicon_review_queue.jsonl"
    )

    review_summary_path = (
        review_dir / "review_summary.json"
    )

    review_summary = json.loads(
        review_summary_path.read_text(encoding="utf-8")
    )

    protected_paths = [
        data_dir / "train.jsonl",
        data_dir / "dev.jsonl",
        policy_path,
        review_path,
        review_summary_path,
        root / "src/bac_gnn_graph_v1_0.py",
        root / "src/bac_gnn_lexicon_v1_0.py"
    ]

    protected = {
        p: sha256(p)
        for p in protected_paths
    }

    assert protected[protected_paths[0]] == (
        "0ff049b9fc46711a57b33b784947f6de9"
        "f39579ccf7af73ffd46e6bb3094a169"
    )

    assert protected[protected_paths[1]] == (
        "c4e76b6182021ca5855d74ac55d65186"
        "cf40b59e4cbc3878526cd171864617e9"
    )

    assert protected[review_path] == (
        review_summary["review_queue_sha256"]
    )

    assert protected[protected_paths[-1]] == (
        review_summary["module_sha256"]
    )

    assert protected[policy_path] == (
        "cab47eb99f1fc762013d0d37db0a7ce1153"
        "b2b9f42242d4e8d08c761a574ec93"
    )

    assert review_summary["dev_set_used"] is False
    assert review_summary["test_set_used"] is False

    print("\n========== 1. 合成测试 ==========")

    self_test()

    print("\n========== 2. 数据与词典加载 ==========")

    train = load_jsonl(data_dir / "train.jsonl")
    dev = load_jsonl(data_dir / "dev.jsonl")

    assert len(train) == 1521
    assert len(dev) == 189

    assert all(r["split"] == "train" for r in train)
    assert all(r["split"] == "dev" for r in dev)

    train_groups = {r["source_group"] for r in train}
    dev_groups = {r["source_group"] for r in dev}

    assert len(train_groups) == 27
    assert len(dev_groups) == 4
    assert train_groups.isdisjoint(dev_groups)

    all_ids = {
        r["sample_id"] for r in train + dev
    }

    assert len(all_ids) == 1710

    review = load_jsonl(review_path)

    assert len(review) == 4955

    term_groups = {
        r["term"]: set(r["source_groups"])
        for r in review
    }

    assert len(term_groups) == 4955

    assert all(
        groups and groups <= train_groups
        for groups in term_groups.values()
    )

    assert all(
        r["dictionary_approved"] is False
        for r in review
    )

    # 为每个训练组分别建立排除自身来源的词典

    matchers = {}

    for group in sorted(train_groups):

        terms = training_group_terms(
            term_groups,
            excluded_group=group,
            min_chars=2
        )

        assert len(terms) == (
            review_summary[
                "experimental_group_lexicon_sizes"
            ][group]
        )

        matchers[group] = FullLexiconMatcher(terms)

    # Dev只使用Train派生词典

    dev_terms = training_group_terms(
        term_groups,
        min_chars=2
    )

    assert len(dev_terms) == 4338

    dev_matcher = FullLexiconMatcher(dev_terms)

    print("训练组词典数量:", len(matchers))
    print("验证集候选词典大小:", len(dev_terms))

    # 章节安全政策

    policy_rows = load_jsonl(policy_path)

    policy = {
        r["sample_id"]: r
        for r in policy_rows
    }

    assert len(policy_rows) == len(policy) == 1710
    assert set(policy) == all_ids

    assert all(
        r["chapter_node_enabled"] is False
        and r["verified_chapter_title"] is None
        for r in policy_rows
    )

    print("真实章节节点保持全部禁用：PASS")

    # 实际文本匹配与图构建

    records = {}
    statistics = {}

    print("\n========== 3. 真实文本图构建 ==========")

    for split, rows in (
        ("train", train),
        ("dev", dev)
    ):

        result_rows = []
        graph_batch = []

        counts = Counter()

        max_nodes = 0
        max_edges = 0

        for row in rows:

            sid = row["sample_id"]
            group = row["source_group"]

            policy_row = policy[sid]

            assert policy_row["split"] == split
            assert policy_row["source_group"] == group
            assert policy_row["source_line"] == row["source_line"]

            tokens = tuple(row["tokens"])

            assert len(tokens) == len(
                row["first_subword_positions"]
            )

            if split == "train":

                matcher = matchers[group]

            else:

                matcher = dev_matcher

            matches = matcher.match(tokens)

            # 独立穷举核验Trie全匹配结果
            # 不读取实体标签

            terms_set = set(matcher.terms)

            max_length = max(
                map(len, terms_set),
                default=0
            )

            expected_matches = []

            for i in range(len(tokens)):

                for j in range(
                    i + 1,
                    min(len(tokens), i + max_length) + 1
                ):

                    word = "".join(tokens[i:j])

                    if word in terms_set:

                        expected_matches.append(
                            LexicalMatch(i, j, word)
                        )

            assert matches == tuple(expected_matches), sid

            for match in matches:

                assert match.word in term_groups

                if split == "train":

                    assert term_groups[
                        match.word
                    ] - {group}

            graph = build_sentence_graph(
                tokens,
                matches,
                chapter_title=None,
                chapter_verified=False
            )

            assert graph.num_characters == len(tokens)

            assert graph.num_nodes == (
                len(tokens) + len(matches)
            )

            assert graph.chapter_index is None

            # 独立计算应有的全部双向边

            expected_edges = set()

            for k, match in enumerate(matches):

                word_index = len(tokens) + k

                for i in range(match.start, match.end):

                    expected_edges.add((i, word_index))
                    expected_edges.add((word_index, i))

            assert tuple(sorted(expected_edges)) == graph.edges

            counts["graphs"] += 1
            counts["character_nodes"] += graph.num_characters
            counts["lexical_nodes"] += graph.num_lexical
            counts["total_nodes"] += graph.num_nodes
            counts["edges"] += len(graph.edges)

            counts["graphs_with_lexical_nodes"] += int(
                graph.num_lexical > 0
            )

            counts["graphs_without_lexical_nodes"] += int(
                graph.num_lexical == 0
            )

            counts["chapter_nodes"] += 0

            max_nodes = max(max_nodes, graph.num_nodes)

            max_edges = max(max_edges, len(graph.edges))

            record = graph_record(row, graph)

            assert graph_from_record(record) == graph

            result_rows.append(record)

            graph_batch.append(graph)

            # 验证全部真实图的批处理
            # 每批最多8张图，最后一批也必须检查

            if len(graph_batch) == 8:

                batch = batch_sentence_graphs(graph_batch)

                assert validate_batch(graph_batch, batch)

                counts["validated_batches"] += 1

                graph_batch.clear()

        if graph_batch:

            batch = batch_sentence_graphs(graph_batch)

            assert validate_batch(graph_batch, batch)

            counts["validated_batches"] += 1

        counts["max_nodes_per_graph"] = max_nodes
        counts["max_edges_per_graph"] = max_edges

        counts["lexical_graph_coverage"] = (
            counts["graphs_with_lexical_nodes"]
            / counts["graphs"]
        )

        assert counts["graphs"] == len(rows)

        assert counts["character_nodes"] == (
            131042 if split == "train" else 15820
        )

        assert counts["total_nodes"] == (
            counts["character_nodes"]
            + counts["lexical_nodes"]
        )

        assert counts["chapter_nodes"] == 0

        records[split] = result_rows
        statistics[split] = dict(counts)

        print("\n数据集:", split)

        for key, value in counts.items():
            print(key, ":", value)

        print("全匹配与独立穷举一致：PASS")
        print("图节点与边构建：PASS")
        print("图批处理与样本隔离：PASS")

    # 保存新成果

    print("\n========== 4. 保存新增成果 ==========")

    staging.mkdir(parents=True, exist_ok=False)

    files = {}

    for split in ("train", "dev"):

        path = staging / f"{split}_graphs.jsonl"

        with path.open("x", encoding="utf-8") as f:

            for record in records[split]:

                f.write(
                    json.dumps(
                        record,
                        ensure_ascii=False
                    ) + "\n"
                )

        assert load_jsonl(path) == records[split]

        files[path.name] = sha256(path)

    report = {
        "task": "ALG-07.4.4",
        "version": "1.0",
        "resource_type": (
            "EXPERIMENTAL_TRAIN_DERIVED_LEXICON"
        ),
        "graph_statistics": statistics,
        "input_sha256": {
            str(p.relative_to(root)): digest
            for p, digest in protected.items()
        },
        "output_sha256": files,
        "module_sha256": hashlib.sha256(
            module_content
        ).hexdigest(),
        "synthetic_tests_passed": 8,
        "train_group_exclusion": True,
        "dev_lexicon_source": "train_only",
        "gold_labels_used_as_graph_features": False,
        "external_word_embeddings_integrated": False,
        "dictionary_approval_granted": False,
        "chapter_nodes_enabled": 0,
        "test_set_used": False,
        "training_performed": False,
        "validation": "PASS"
    }

    with (
        staging / "graph_build_summary.json"
    ).open("x", encoding="utf-8") as f:

        json.dump(
            report,
            f,
            ensure_ascii=False,
            indent=2,
            allow_nan=False
        )

    for path, digest in protected.items():

        assert sha256(path) == digest, path

    assert not out.exists()

    if not target.exists():

        with target.open("xb") as f:
            f.write(module_content)

    assert target.read_bytes() == module_content

    staging.rename(out)

    for name, digest in files.items():

        assert sha256(out / name) == digest

    print("新增源码:", target)
    print("源码SHA256:", sha256(target))
    print("新增图数据目录:", out)

    for path in sorted(out.iterdir()):

        print(
            path.name,
            "|",
            path.stat().st_size,
            "bytes"
        )

    print("\n========== 5. 最终验收 ==========")

    print("1710张真实文本图构建：PASS")
    print("146862个字符节点位置对齐：PASS")
    print("全部词典匹配独立核验：PASS")
    print("全部真实图PyG批处理：PASS")
    print("跨样本边隔离：PASS")
    print("词典训练组来源隔离：PASS")
    print("图数据序列化与保存：PASS")
    print("已有输入文件SHA256保护：PASS")

    print("\nALG-07.4.4：PASS")

    print("\n保护检查：")
    print("未读取独立测试集")
    print("未修改训练集和验证集")
    print("未修改原有BAC-CRF模型")
    print("未加载预训练模型权重")
    print("未启动模型训练")
    print("未启用未经核验的章节节点")
    print("未修改知识图谱主项目")


if __name__ == "__main__":

    path = Path(__file__).resolve()

    main(
        path.parents[1],
        path.read_bytes()
    )
