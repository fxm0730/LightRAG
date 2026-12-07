"""BAC-GNN-CRF graph structure, independent implementation."""

from dataclasses import dataclass


CHARACTER = 0
LEXICAL = 1
CHAPTER = 2


@dataclass(frozen=True)
class LexicalMatch:
    start: int
    end: int
    word: str


@dataclass(frozen=True)
class SentenceGraph:
    tokens: tuple
    lexical_matches: tuple
    chapter_title: str | None
    node_types: tuple
    edges: tuple

    @property
    def num_nodes(self):
        return len(self.node_types)

    @property
    def num_characters(self):
        return len(self.tokens)

    @property
    def num_lexical(self):
        return len(self.lexical_matches)

    @property
    def chapter_index(self):
        if self.chapter_title is None:
            return None
        return self.num_characters + self.num_lexical


def build_sentence_graph(
    tokens,
    lexical_matches=(),
    chapter_title=None,
    chapter_verified=False
):
    tokens = tuple(tokens)

    if not tokens:
        raise ValueError("Empty token sequence")

    if any(
        not isinstance(t, str) or not t
        for t in tokens
    ):
        raise ValueError("Invalid original token")

    if type(chapter_verified) is not bool:
        raise ValueError("Invalid chapter verification flag")

    if chapter_verified:
        if (
            not isinstance(chapter_title, str)
            or not chapter_title.strip()
        ):
            raise ValueError("Verified chapter title required")
    elif chapter_title is not None:
        raise ValueError("Unverified chapter must be disabled")

    n = len(tokens)
    matches = tuple(lexical_matches)

    seen = set()

    for match in matches:
        if not isinstance(match, LexicalMatch):
            raise ValueError("Invalid lexical match type")

        start = match.start
        end = match.end

        if (
            type(start) is not int
            or type(end) is not int
            or not 0 <= start < end <= n
        ):
            raise ValueError("Invalid lexical span")

        expected = "".join(tokens[start:end])

        if match.word != expected:
            raise ValueError("Lexical text and span mismatch")

        if match in seen:
            raise ValueError("Duplicate lexical span")

        seen.add(match)

    matches = tuple(sorted(
        matches,
        key=lambda x: (x.start, x.end, x.word)
    ))

    node_types = (
        [CHARACTER] * n
        + [LEXICAL] * len(matches)
    )

    edges = set()

    for offset, match in enumerate(matches):

        word_index = n + offset

        for char_index in range(
            match.start, match.end
        ):
            edges.add((char_index, word_index))
            edges.add((word_index, char_index))

    if chapter_verified:

        chapter_index = len(node_types)
        node_types.append(CHAPTER)

        for char_index in range(n):
            edges.add((char_index, chapter_index))
            edges.add((chapter_index, char_index))

    return SentenceGraph(
        tokens=tokens,
        lexical_matches=matches,
        chapter_title=chapter_title,
        node_types=tuple(node_types),
        edges=tuple(sorted(edges))
    )


def self_test():

    def check(condition, name):
        if not condition:
            raise AssertionError(name)
        print(name + ": PASS")

    def rejects(function):
        try:
            function()
        except ValueError:
            return True
        return False

    tokens = tuple("吉林将军署")

    matches = [
        LexicalMatch(0, 2, "吉林"),
        LexicalMatch(2, 4, "将军"),
        LexicalMatch(2, 5, "将军署")
    ]

    graph = build_sentence_graph(tokens, matches)

    check(
        graph.num_characters == 5,
        "字符节点数量"
    )

    check(
        graph.num_lexical == 3,
        "词典节点数量"
    )

    check(
        graph.num_nodes == 8,
        "总节点数量"
    )

    check(
        graph.node_types == (0, 0, 0, 0, 0, 1, 1, 1),
        "节点编号与类型"
    )

    expected_edges = {
        (0, 5), (1, 5),
        (2, 6), (3, 6),
        (2, 7), (3, 7), (4, 7)
    }

    expected_edges |= {
        (b, a) for a, b in expected_edges
    }

    check(
        set(graph.edges) == expected_edges
        and len(graph.edges) == 14,
        "双向边与词项覆盖范围"
    )

    check(
        all(a != b for a, b in graph.edges),
        "无提前添加的自环"
    )

    check(
        graph.chapter_index is None,
        "默认禁用章节节点"
    )

    check(
        build_sentence_graph(
            tokens, list(reversed(matches))
        ) == graph,
        "确定性节点与边编号"
    )

    empty = build_sentence_graph(tokens)

    check(
        empty.num_nodes == 5
        and not empty.edges,
        "无匹配词语场景"
    )

    repeated = build_sentence_graph(
        tuple("吉林吉林"),
        [
            LexicalMatch(0, 2, "吉林"),
            LexicalMatch(2, 4, "吉林")
        ]
    )

    check(
        repeated.num_lexical == 2
        and len(repeated.edges) == 8,
        "同名词语不同位置独立建节点"
    )

    chapter = build_sentence_graph(
        tokens,
        matches,
        chapter_title="合成测试章节",
        chapter_verified=True
    )

    expected_chapter_edges = {
        (i, 8) for i in range(5)
    }

    expected_chapter_edges |= {
        (b, a) for a, b in expected_chapter_edges
    }

    check(
        chapter.num_nodes == 9
        and chapter.chapter_index == 8
        and chapter.node_types[8] == CHAPTER
        and set(chapter.edges)
        == expected_edges | expected_chapter_edges,
        "合成章节节点及全局连接"
    )

    check(
        rejects(lambda: build_sentence_graph(
            tokens,
            chapter_title="未经核验的章节"
        )),
        "拒绝未核验章节"
    )

    check(
        rejects(lambda: build_sentence_graph(
            tokens,
            [LexicalMatch(0, 6, "吉林将军署")]
        )),
        "拒绝越界匹配"
    )

    check(
        rejects(lambda: build_sentence_graph(
            tokens,
            [LexicalMatch(0, 2, "盛京")]
        )),
        "拒绝词语位置不一致"
    )

    check(
        rejects(lambda: build_sentence_graph(
            tokens,
            [matches[0], matches[0]]
        )),
        "拒绝重复匹配"
    )

    check(
        rejects(lambda: build_sentence_graph(())),
        "拒绝空输入"
    )

    print("合成图结构单元测试：16/16 PASS")


if __name__ == "__main__":
    self_test()
