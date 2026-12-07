"""Exact full lexicon matching for BAC-GNN-CRF."""

from bac_gnn_graph_v1_0 import LexicalMatch


class FullLexiconMatcher:

    def __init__(self, terms):

        if isinstance(terms, str):
            raise ValueError("Expected an iterable of terms")

        terms = tuple(terms)

        if any(
            not isinstance(term, str) or not term
            for term in terms
        ):
            raise ValueError("Invalid lexicon term")

        self.terms = tuple(sorted(set(terms)))
        self.trie = {}

        for term in self.terms:

            node = self.trie

            for char in term:
                node = node.setdefault(char, {})

            node[None] = term

    def match(self, tokens):

        tokens = tuple(tokens)

        if not tokens:
            raise ValueError("Empty token sequence")

        if any(
            not isinstance(token, str)
            or len(token) != 1
            for token in tokens
        ):
            raise ValueError("Expected character-level tokens")

        matches = []

        for start in range(len(tokens)):

            node = self.trie

            for end in range(start, len(tokens)):

                char = tokens[end]

                if char not in node:
                    break

                node = node[char]

                if None in node:

                    matches.append(
                        LexicalMatch(
                            start=start,
                            end=end + 1,
                            word=node[None]
                        )
                    )

        return tuple(matches)


def training_group_terms(
    term_groups,
    excluded_group=None,
    min_chars=2
):
    """Experimental train-derived lexicon.

    Membership uses only terms observed in
    non-excluded training groups.

    No entity type, label, or frequency
    is returned as a graph feature.
    """

    if type(min_chars) is not int or min_chars < 1:
        raise ValueError("Invalid minimum length")

    all_groups = {
        group
        for groups in term_groups.values()
        for group in groups
    }

    if (
        excluded_group is not None
        and excluded_group not in all_groups
    ):
        raise ValueError("Unknown training group")

    selected = []

    for term, groups in term_groups.items():

        if not isinstance(term, str) or not term:
            raise ValueError("Invalid term")

        if len(term) < min_chars:
            continue

        available = set(groups)

        if excluded_group is not None:
            available.discard(excluded_group)

        if available:
            selected.append(term)

    return tuple(sorted(set(selected)))
