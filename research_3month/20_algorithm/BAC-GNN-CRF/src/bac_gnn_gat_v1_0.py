"""Node feature initialization and multi-head GAT."""

import torch
from torch import nn
from torch.nn import functional as F
from torch_geometric.nn import GATConv

from bac_gnn_graph_v1_0 import (
    CHARACTER,
    LEXICAL,
    CHAPTER,
    LexicalMatch,
    build_sentence_graph
)

from bac_gnn_batch_v1_0 import batch_sentence_graphs


class BacGraphEncoder(nn.Module):

    def __init__(
        self,
        bac_dim=768,
        word_dim=200,
        graph_dim=128,
        heads=4,
        dropout=0.1,
        lexical_mode="contextual",
        enable_chapter=False
    ):

        super().__init__()

        if graph_dim <= 0 or heads <= 0:
            raise ValueError("Invalid GAT dimensions")

        if graph_dim % heads:
            raise ValueError("graph_dim must divide by heads")

        if lexical_mode not in ("contextual", "external"):
            raise ValueError("Unknown lexical feature mode")

        self.bac_dim = bac_dim
        self.word_dim = word_dim
        self.graph_dim = graph_dim
        self.lexical_mode = lexical_mode

        self.character_projection = nn.Linear(
            bac_dim, graph_dim
        )

        self.lexical_projection = nn.Linear(
            bac_dim if lexical_mode == "contextual"
            else word_dim,
            graph_dim
        )

        self.chapter_projection = (
            nn.Linear(bac_dim, graph_dim)
            if enable_chapter else None
        )

        self.dropout = nn.Dropout(dropout)

        self.gat1 = GATConv(
            in_channels=graph_dim,
            out_channels=graph_dim // heads,
            heads=heads,
            concat=True,
            dropout=dropout,
            add_self_loops=True
        )

        self.gat2 = GATConv(
            in_channels=graph_dim,
            out_channels=graph_dim,
            heads=heads,
            concat=False,
            dropout=dropout,
            add_self_loops=True
        )

    def initial_nodes(
        self,
        H,
        token_mask,
        graph_batch,
        external_word_features=None,
        chapter_features=None
    ):

        if H.ndim != 3 or H.shape[-1] != self.bac_dim:
            raise ValueError("Invalid BAC feature shape")

        if token_mask.shape != H.shape[:2]:
            raise ValueError("Invalid token mask shape")

        if token_mask.dtype != torch.bool:
            raise ValueError("Expected boolean token mask")

        device = H.device

        b = {
            k: v.to(device) if torch.is_tensor(v) else v
            for k, v in graph_batch.items()
        }

        token_mask = token_mask.to(device)

        ci = b["character_node_index"]
        cb = b["character_batch_index"]
        cp = b["character_token_index"]

        wi = b["lexical_node_index"]
        pi = b["chapter_node_index"]

        node_type = b["node_type"]
        edges = b["edge_index"]

        N = node_type.numel()

        positions = torch.stack((cb, cp), dim=1)

        if not torch.equal(
            positions,
            token_mask.nonzero(as_tuple=False)
        ):
            raise ValueError("Graph/token alignment mismatch")

        if len(wi) != len(b["lexical_words"]):
            raise ValueError("Lexical node alignment mismatch")

        # 1. BAC character representations

        character_features = H[cb, cp]

        x = H.new_zeros((N, self.graph_dim))

        x = x.index_copy(
            0,
            ci,
            self.character_projection(character_features)
        )

        # 2. Lexical node representations

        if self.lexical_mode == "contextual":

            if external_word_features is not None:
                raise ValueError("Unexpected external features")

            if wi.numel():

                src, dst = edges

                mask = (
                    (node_type[src] == CHARACTER)
                    & (node_type[dst] == LEXICAL)
                )

                src = src[mask]
                dst = dst[mask]

                raw = H.new_zeros(
                    (N, self.bac_dim)
                ).index_copy(
                    0, ci, character_features
                )

                sums = H.new_zeros(
                    (N, self.bac_dim)
                ).index_add(
                    0, dst, raw[src]
                )

                degree = H.new_zeros(N).index_add(
                    0,
                    dst,
                    H.new_ones(dst.numel())
                )

                if not torch.all(degree[wi] > 0):
                    raise ValueError("Unconnected lexical node")

                word_features = (
                    sums[wi] / degree[wi].unsqueeze(-1)
                )

                x = x.index_copy(
                    0,
                    wi,
                    self.lexical_projection(word_features)
                )

        else:

            if wi.numel():

                if external_word_features is None:
                    raise ValueError("External word features required")

                if external_word_features.shape != (
                    wi.numel(), self.word_dim
                ):
                    raise ValueError("Invalid external feature shape")

                words = external_word_features.to(
                    device=device,
                    dtype=H.dtype
                )

                x = x.index_copy(
                    0,
                    wi,
                    self.lexical_projection(words)
                )

            elif external_word_features is not None:

                if external_word_features.shape != (
                    0, self.word_dim
                ):
                    raise ValueError("Unexpected word features")

        # 3. Chapter nodes: disabled by default

        if pi.numel():

            if self.chapter_projection is None:
                raise ValueError("Chapter nodes disabled")

            if chapter_features is None:
                raise ValueError("Verified chapter features required")

            if chapter_features.shape != (
                pi.numel(), self.bac_dim
            ):
                raise ValueError("Invalid chapter feature shape")

            x = x.index_copy(
                0,
                pi,
                self.chapter_projection(
                    chapter_features.to(
                        device=device,
                        dtype=H.dtype
                    )
                )
            )

        elif chapter_features is not None:

            raise ValueError("Unexpected chapter features")

        if not torch.isfinite(x).all():
            raise ValueError("Non-finite node features")

        return x, b

    def forward(
        self,
        H,
        token_mask,
        graph_batch,
        external_word_features=None,
        chapter_features=None
    ):

        x, b = self.initial_nodes(
            H,
            token_mask,
            graph_batch,
            external_word_features,
            chapter_features
        )

        # Layer 1: multi-head concatenation

        x = F.relu(
            self.gat1(
                self.dropout(x),
                b["edge_index"]
            )
        )

        # Layer 2: multi-head averaging

        G = F.relu(
            self.gat2(
                self.dropout(x),
                b["edge_index"]
            )
        )

        if G.shape != (
            b["node_type"].numel(),
            self.graph_dim
        ):
            raise ValueError("Invalid graph output shape")

        # Return only character nodes to the NER sequence

        ci = b["character_node_index"]
        cb = b["character_batch_index"]
        cp = b["character_token_index"]

        B, T, _ = H.shape

        flat_position = cb * T + cp

        Q = H.new_zeros(
            (B * T, self.graph_dim)
        ).index_copy(
            0,
            flat_position,
            G[ci]
        )

        return Q.reshape(B, T, self.graph_dim)


def check_gradients(model):

    total = 0.0

    for name, parameter in model.named_parameters():

        if parameter.grad is None:
            raise AssertionError(
                "Missing gradient: " + name
            )

        assert torch.isfinite(parameter.grad).all(), name

        total += float(
            parameter.grad.abs().sum().item()
        )

    assert total > 0

    for layer in (
        model.character_projection,
        model.lexical_projection,
        model.gat1,
        model.gat2
    ):

        assert any(
            p.grad is not None
            and p.grad.abs().sum().item() > 0
            for p in layer.parameters()
        )

    return total


def self_test(device):

    torch.manual_seed(20261203)

    g1 = build_sentence_graph(
        tuple("吉林将军署"),
        [
            LexicalMatch(0, 2, "吉林"),
            LexicalMatch(2, 4, "将军"),
            LexicalMatch(2, 5, "将军署")
        ]
    )

    g2 = build_sentence_graph(tuple("山川"))

    batch = batch_sentence_graphs([g1, g2])

    H = torch.randn(
        2, 5, 768,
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

    model = BacGraphEncoder().to(device)
    model.eval()

    passed = []

    def check(condition, name):

        assert bool(condition), name
        passed.append(name)
        print(device, "|", name, ": PASS")

    x, b = model.initial_nodes(H, mask, batch)

    check(
        x.shape == (10, 128),
        "节点投影维度"
    )

    expected_word = model.lexical_projection(
        H[0, :2].mean(dim=0)
    )

    check(
        torch.allclose(
            x[b["lexical_node_index"][0]],
            expected_word,
            atol=1e-5,
            rtol=1e-5
        ),
        "词语覆盖范围池化"
    )

    Q = model(H, mask, batch)

    check(
        Q.shape == (2, 5, 128),
        "多头GAT输出维度"
    )

    check(
        torch.isfinite(Q).all(),
        "前向传播数值有效"
    )

    check(
        torch.count_nonzero(Q[~mask]).item() == 0,
        "Padding位置保持为零"
    )

    with torch.no_grad():

        changed = H.detach().clone()
        changed[1] += 3.0

        changed_Q = model(changed, mask, batch)

        check(
            torch.allclose(
                changed_Q[0],
                Q[0],
                atol=1e-5,
                rtol=1e-5
            ),
            "跨样本计算隔离"
        )

        single_Q = model(
            H[1:2, :2],
            mask[1:2, :2],
            batch_sentence_graphs([g2])
        )

        check(
            single_Q.shape == (1, 2, 128)
            and torch.isfinite(single_Q).all(),
            "纯字符图及空边兼容"
        )

    loss = Q[mask].square().mean()

    loss.backward()

    check(
        H.grad is not None
        and torch.isfinite(H.grad).all()
        and H.grad.abs().sum().item() > 0,
        "梯度回传BAC字符特征"
    )

    check(
        torch.count_nonzero(
            H.grad[~mask]
        ).item() == 0,
        "Padding无无效梯度"
    )

    gradient_sum = check_gradients(model)

    check(
        gradient_sum > 0,
        "投影层与两层GAT梯度"
    )

    # External vectors: synthetic interface test only

    external_model = BacGraphEncoder(
        lexical_mode="external"
    ).to(device)

    word_features = torch.randn(
        3, 200,
        device=device,
        requires_grad=True
    )

    external_Q = external_model(
        H.detach(),
        mask,
        batch,
        external_word_features=word_features
    )

    external_Q[mask].square().mean().backward()

    check(
        external_Q.shape == (2, 5, 128)
        and word_features.grad is not None
        and torch.isfinite(word_features.grad).all()
        and word_features.grad.abs().sum().item() > 0,
        "200维外部词向量接口与梯度"
    )

    try:

        external_model(H.detach(), mask, batch)

    except ValueError:

        check(True, "拒绝缺失的外部词向量")

    else:

        raise AssertionError("Missing word vectors accepted")

    # Synthetic verified chapter interface

    g3 = build_sentence_graph(
        tuple("吉林"),
        chapter_title="合成测试章节",
        chapter_verified=True
    )

    chapter_batch = batch_sentence_graphs([g3])

    chapter_H = H[:1, :2].detach()
    chapter_mask = mask[:1, :2]

    try:

        model(
            chapter_H,
            chapter_mask,
            chapter_batch
        )

    except ValueError:

        check(True, "默认拒绝章节节点")

    else:

        raise AssertionError("Disabled chapter accepted")

    chapter_model = BacGraphEncoder(
        enable_chapter=True
    ).to(device)

    synthetic_chapter = torch.randn(
        1, 768,
        device=device
    )

    chapter_Q = chapter_model(
        chapter_H,
        chapter_mask,
        chapter_batch,
        chapter_features=synthetic_chapter
    )

    check(
        chapter_Q.shape == (1, 2, 128)
        and torch.isfinite(chapter_Q).all(),
        "合成章节向量接口"
    )

    assert len(passed) == 14

    print(device, "| 合成测试：14/14 PASS")

    return len(passed)
