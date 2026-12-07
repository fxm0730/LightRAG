from pathlib import Path
from collections import Counter
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "src"))

from bac_gnn_graph_v1_0 import build_sentence_graph
from bac_gnn_lexicon_v1_0 import FullLexiconMatcher
from bac_gnn_batch_v1_0 import graph_record

RESOURCE = Path(
    "/mnt/f/bac_embedding_resources/"
    "tencent_light_143613_200d"
)

FILENAME = "light_Tencent_AILab_ChineseEmbedding.bin"

VECTOR_FILE = RESOURCE / FILENAME

EXPECTED_SIZE = 116021049

EXPECTED_SHA = (
    "5515923c7e67cdc7eb42996546e0bad273"
    "c8452f3bfad6db0794e51c848d151b"
)

REVISION = "b7b9fccfd5dd34cfc340607c58986ac2970e3a13"

URLS = [
    (
        "https://huggingface.co/shibing624/"
        "text2vec-word2vec-tencent-chinese/"
        f"resolve/{REVISION}/{FILENAME}"
    ),
    (
        "https://modelscope.cn/models/lili666/"
        "text2vec-word2vec-tencent-chinese/"
        f"resolve/master/{FILENAME}"
    )
]

DATA = ROOT / (
    "datasets/derived/cclue_ner_bac_aligned_v1_0"
)

OLD_GRAPH = ROOT / (
    "datasets/derived/"
    "cclue_sentence_graph_experimental_v1_0"
)

OUT = ROOT / (
    "datasets/derived/"
    "cclue_sentence_graph_tencent_light_v1_0"
)

EXPECTED_DATA = {
    "train.jsonl": (
        "0ff049b9fc46711a57b33b784947f6de9"
        "f39579ccf7af73ffd46e6bb3094a169"
    ),
    "dev.jsonl": (
        "c4e76b6182021ca5855d74ac55d65186"
        "cf40b59e4cbc3878526cd171864617e9"
    )
}


def sha256(path):

    h = hashlib.sha256()

    with Path(path).open("rb") as f:

        for block in iter(
            lambda: f.read(8 * 1024 * 1024),
            b""
        ):
            h.update(block)

    return h.hexdigest()


def verify_vector(path):

    assert path.is_file(), path

    assert path.stat().st_size == EXPECTED_SIZE, (
        "外部资源大小不一致", path.stat().st_size
    )

    assert sha256(path) == EXPECTED_SHA, (
        "外部资源SHA256不一致"
    )

    with path.open("rb") as f:

        header = f.readline(128).strip()

        assert header == b"143613 200", header


def load_jsonl(path):

    with path.open(encoding="utf-8") as f:

        return [
            json.loads(line)
            for line in f
            if line.strip()
        ]


print("=" * 70)
print("ALG-09.1 外部词向量接入与真实图构建")
print("=" * 70)

# ==================================================
# 1. 保护已有成果与存储设备
# ==================================================

assert not OUT.exists(), "禁止覆盖新实验成果"

assert subprocess.run(
    ["mountpoint", "-q", "/mnt/f"]
).returncode == 0, "F盘尚未挂载"

assert shutil.disk_usage("/mnt/f").free >= (
    512 * 1024**2
), "F盘剩余空间不足"

assert shutil.disk_usage(ROOT).free >= (
    512 * 1024**2
), "工作区剩余空间不足"

protected = {}

for filename, digest in EXPECTED_DATA.items():

    path = DATA / filename

    assert sha256(path) == digest, path

    protected[path] = digest

old_summary_path = OLD_GRAPH / "graph_build_summary.json"

old_summary = json.loads(
    old_summary_path.read_text(encoding="utf-8")
)

assert old_summary["validation"] == "PASS"

protected[old_summary_path] = sha256(old_summary_path)

for filename in (
    "train_graphs.jsonl",
    "dev_graphs.jsonl"
):

    path = OLD_GRAPH / filename

    assert sha256(path) == (
        old_summary["output_sha256"][filename]
    )

    protected[path] = sha256(path)

for filename in (
    "bac_gnn_graph_v1_0.py",
    "bac_gnn_lexicon_v1_0.py",
    "bac_gnn_batch_v1_0.py"
):

    path = ROOT / "src" / filename

    protected[path] = sha256(path)

print("已有输入版本与成果保护：PASS")

# ==================================================
# 2. 下载实际外部词向量
# ==================================================

print("\n========== 1. 外部资源获取 ==========")

RESOURCE.mkdir(parents=True, exist_ok=True)

download_source = "existing_verified_local_file"

if VECTOR_FILE.exists():

    verify_vector(VECTOR_FILE)

    print("已有词向量文件通过校验，不重复下载")

else:

    success = False

    for url in URLS:

        print("下载来源:", url, flush=True)

        with tempfile.TemporaryDirectory(
            prefix="download_",
            dir=RESOURCE
        ) as temporary:

            temp_file = Path(temporary) / FILENAME

            result = subprocess.run([
                "curl",
                "--fail",
                "--location",
                "--retry", "1",
                "--connect-timeout", "15",
                "--max-time", "600",
                "--output", str(temp_file),
                url
            ])

            if result.returncode != 0:

                print("当前来源下载失败")
                continue

            try:

                verify_vector(temp_file)

            except AssertionError as e:

                print("下载文件校验失败:", e)
                continue

            assert not VECTOR_FILE.exists()

            temp_file.rename(VECTOR_FILE)

            download_source = url

            success = True
            break

    assert success, "两个来源均未完成有效下载"

verify_vector(VECTOR_FILE)

print("文件大小:", VECTOR_FILE.stat().st_size)
print("SHA256:", sha256(VECTOR_FILE))
print("外部资源完整性：PASS")

# ==================================================
# 3. 解析Word2Vec二进制词向量
# 不需要额外安装gensim
# ==================================================

print("\n========== 2. 词向量解析 ==========")

word_to_id = {}

with VECTOR_FILE.open("rb") as f:

    vocabulary_size, dimension = map(
        int, f.readline().split()
    )

    assert vocabulary_size == 143613
    assert dimension == 200

    vectors = np.empty(
        (vocabulary_size, dimension),
        dtype=np.float32
    )

    for index in range(vocabulary_size):

        chars = bytearray()

        while True:

            char = f.read(1)

            if not char:

                raise EOFError(
                    f"词条{index}读取失败"
                )

            if char in (b"\n", b"\r") and not chars:
                continue

            if char == b" ":
                break

            chars.extend(char)

        word = chars.decode("utf-8", errors="strict")

        assert word
        assert word not in word_to_id, word

        raw = f.read(dimension * 4)

        assert len(raw) == dimension * 4

        vector = np.frombuffer(
            raw,
            dtype="<f4"
        )

        vectors[index] = vector

        word_to_id[word] = index

    assert not f.read().strip(b" \r\n\t")

assert len(word_to_id) == vocabulary_size

assert np.isfinite(vectors).all()

print("词汇总数:", len(word_to_id))
print("词向量矩阵:", vectors.shape)
print("数据类型:", vectors.dtype)
print("非有限数值:", 0)

print("外部词向量解析：PASS")

# ==================================================
# 4. 构建外部词典
# ==================================================

print("\n========== 3. 外部词典构建 ==========")

terms = tuple(sorted(
    word for word in word_to_id
    if len(word) >= 2
    and not any(c.isspace() for c in word)
))

assert terms

matcher = FullLexiconMatcher(terms)

print("外部词汇总数:", vocabulary_size)
print("多字符匹配词条:", len(terms))

# 最小长度2与NER-03保持一致。
# 这是本实验的控制设置，而非原论文已核实参数。
# 不使用Train或Dev实体标签构建词典。

# ==================================================
# 5. 构建真实字符—外部词语图
# ==================================================

print("\n========== 4. 真实文本图构建 ==========")

records = {}
statistics = {}

used_words = set()
words_by_split = {}

sample_ids = {}

for split, expected_rows, expected_tokens in (
    ("train", 1521, 131042),
    ("dev", 189, 15820)
):

    rows = load_jsonl(DATA / f"{split}.jsonl")

    assert len(rows) == expected_rows

    stats = Counter()
    output_rows = []
    split_words = set()

    ids = set()

    for row in rows:

        assert row["split"] == split

        sid = row["sample_id"]

        assert sid not in ids
        ids.add(sid)

        tokens = tuple(row["tokens"])

        assert len(tokens) == len(
            row["first_subword_positions"]
        )

        matches = matcher.match(tokens)

        graph = build_sentence_graph(
            tokens,
            matches,
            chapter_title=None,
            chapter_verified=False
        )

        assert graph.num_characters == len(tokens)

        assert graph.chapter_index is None

        assert graph.num_nodes == (
            len(tokens) + len(matches)
        )

        for match in matches:

            assert match.word in word_to_id

            assert "".join(
                tokens[match.start:match.end]
            ) == match.word

            split_words.add(match.word)

        stats["graphs"] += 1
        stats["character_nodes"] += len(tokens)
        stats["lexical_nodes"] += len(matches)
        stats["total_nodes"] += graph.num_nodes
        stats["edges"] += len(graph.edges)

        stats["graphs_with_lexical_nodes"] += int(
            bool(matches)
        )

        stats["graphs_without_lexical_nodes"] += int(
            not matches
        )

        stats["max_nodes_per_graph"] = max(
            stats["max_nodes_per_graph"],
            graph.num_nodes
        )

        stats["max_edges_per_graph"] = max(
            stats["max_edges_per_graph"],
            len(graph.edges)
        )

        output_rows.append(
            graph_record(row, graph)
        )

    assert stats["graphs"] == expected_rows

    assert stats["character_nodes"] == expected_tokens

    stats["unique_matched_words"] = len(split_words)

    stats["lexical_graph_coverage"] = (
        stats["graphs_with_lexical_nodes"]
        / stats["graphs"]
    )

    stats["chapter_nodes"] = 0

    records[split] = output_rows

    statistics[split] = dict(stats)

    words_by_split[split] = split_words
    sample_ids[split] = ids

    used_words.update(split_words)

    print("\n数据集:", split)

    for key, value in stats.items():
        print(key, ":", value)

assert sample_ids["train"].isdisjoint(
    sample_ids["dev"]
)

assert used_words, "没有匹配到任何外部词语"

# ==================================================
# 6. 保存实际匹配词向量缓存
# ==================================================

print("\n========== 5. 外部词向量缓存 ==========")

matched_words = sorted(used_words)

matched_ids = {
    word: index
    for index, word in enumerate(matched_words)
}

matched_vectors = vectors[
    [word_to_id[word] for word in matched_words]
].copy()

assert matched_vectors.shape == (
    len(matched_words), 200
)

assert np.isfinite(matched_vectors).all()

assert all(
    match["word"] in matched_ids
    for split in ("train", "dev")
    for record in records[split]
    for match in record["lexical_matches"]
)

print("实际匹配唯一词语:", len(matched_words))
print("缓存向量矩阵:", matched_vectors.shape)

print(
    "仅Dev文本匹配到的外部词语:",
    len(
        words_by_split["dev"]
        - words_by_split["train"]
    )
)

# 缓存只是为减少重复IO而建立。
# 原始外部词典保持固定，
# 不以Dev词语或标签筛选外部词典。

# ==================================================
# 7. 安全保存独立实验成果
# ==================================================

print("\n========== 6. 保存成果 ==========")

with tempfile.TemporaryDirectory(
    prefix="tencent_graph_",
    dir=OUT.parent
) as temporary:

    staging = Path(temporary) / "release"

    staging.mkdir()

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

    mapping_path = staging / "word_to_id.json"

    with mapping_path.open("x", encoding="utf-8") as f:

        json.dump(
            matched_ids,
            f,
            ensure_ascii=False,
            indent=2
        )

    matrix_path = staging / "word_vectors.npy"

    with matrix_path.open("xb") as f:

        np.save(
            f,
            matched_vectors,
            allow_pickle=False
        )

    restored = np.load(
        matrix_path,
        allow_pickle=False
    )

    assert np.array_equal(
        restored,
        matched_vectors
    )

    assert json.loads(
        mapping_path.read_text(encoding="utf-8")
    ) == matched_ids

    hashes = {
        path.name: sha256(path)
        for path in staging.iterdir()
    }

    # 对照之前的NER-03图数据统计

    comparison = {}

    for split in ("train", "dev"):

        old = old_summary[
            "graph_statistics"
        ][split]

        new = statistics[split]

        comparison[split] = {
            "old_lexical_nodes": old["lexical_nodes"],
            "new_lexical_nodes": new["lexical_nodes"],
            "old_coverage": old["lexical_graph_coverage"],
            "new_coverage": new["lexical_graph_coverage"]
        }

    report = {
        "task": "ALG-09.1",
        "version": "1.0",
        "experiment_candidate": "NER-04",
        "resource_type": (
            "TENCENT_LIGHT_THIRD_PARTY_SUBSET"
        ),
        "resource_revision": REVISION,
        "resource_path": str(VECTOR_FILE),
        "resource_download_source": download_source,
        "resource_sha256": EXPECTED_SHA,
        "resource_bytes": EXPECTED_SIZE,
        "source_vocabulary_size": vocabulary_size,
        "embedding_dimension": dimension,
        "minimum_term_length": 2,
        "matching_vocabulary_size": len(terms),
        "matched_vocabulary_size": len(matched_words),
        "graph_statistics": statistics,
        "comparison_with_ner03_graphs": comparison,
        "dictionary_derived_from_gold_labels": False,
        "dev_labels_used_for_dictionary": False,
        "dev_text_used_for_vector_cache": True,
        "full_external_dictionary_frozen": True,
        "original_full_tencent_resource": False,
        "chapter_nodes_enabled": 0,
        "model_training_performed": False,
        "test_set_used": False,
        "builder_sha256": sha256(Path(__file__)),
        "protected_input_sha256": {
            str(path): digest
            for path, digest in protected.items()
        },
        "output_sha256": hashes,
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

    verify_vector(VECTOR_FILE)

    assert not OUT.exists()

    staging.rename(OUT)

for name, digest in hashes.items():

    assert sha256(OUT / name) == digest

print("\n========== 7. 与NER-03图数据对照 ==========")

for split, values in comparison.items():

    print(split)

    for key, value in values.items():
        print(key, ":", value)

print("\n========== 8. 最终验收 ==========")

print("外部词向量来源及SHA256：PASS")
print("143613词、200维向量解析：PASS")
print("全部词向量数值有效：PASS")
print("1710张真实外部词语图：PASS")
print("外部词语与向量编号对齐：PASS")
print("词向量缓存保存及恢复：PASS")
print("原有NER-03图数据保护：PASS")

print("\n输出目录:", OUT)

for path in sorted(OUT.iterdir()):

    print(
        path.name,
        "|",
        path.stat().st_size,
        "bytes"
    )

print("\nALG-09.1：PASS")

print("\n保护检查:")
print("未修改训练及验证数据")
print("未修改已有NER-03图数据")
print("未修改已有模型源码及检查点")
print("未使用实体标签构建外部词典")
print("未读取独立测试集")
print("未启动正式训练")
print("未修改吉林通志知识图谱主项目")
