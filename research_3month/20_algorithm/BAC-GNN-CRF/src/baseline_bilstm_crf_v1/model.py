
import torch
from torch import nn
from torchcrf import CRF
from torch.nn.utils.rnn import (
    pack_padded_sequence,
    pad_packed_sequence
)

class BiLSTMCRF(nn.Module):

    def __init__(
        self,
        vocab_size,
        num_labels,
        embedding_dim=128,
        hidden_dim=128,
        dropout=0.2,
        padding_idx=0
    ):

        super().__init__()

        self.embedding = nn.Embedding(
            vocab_size,
            embedding_dim,
            padding_idx=padding_idx
        )

        self.dropout = nn.Dropout(dropout)

        self.encoder = nn.LSTM(
            input_size=embedding_dim,
            hidden_size=hidden_dim,
            num_layers=1,
            batch_first=True,
            bidirectional=True
        )

        self.classifier = nn.Linear(
            hidden_dim * 2,
            num_labels
        )

        self.crf = CRF(
            num_labels,
            batch_first=True
        )

    def emissions(self, input_ids, mask):

        assert input_ids.ndim == 2
        assert input_ids.shape == mask.shape
        assert mask.dtype == torch.bool
        assert mask[:, 0].all()

        lengths = mask.sum(dim=1)

        expected_mask = (
            torch.arange(
                input_ids.shape[1],
                device=mask.device
            )[None, :] < lengths[:, None]
        )

        assert torch.equal(mask, expected_mask)

        embeddings = self.dropout(
            self.embedding(input_ids)
        )

        packed = pack_padded_sequence(
            embeddings,
            lengths.cpu(),
            batch_first=True,
            enforce_sorted=False
        )

        encoded, _ = self.encoder(packed)

        encoded, _ = pad_packed_sequence(
            encoded,
            batch_first=True,
            total_length=input_ids.shape[1]
        )

        return self.classifier(
            self.dropout(encoded)
        )

    def forward(self, input_ids, mask, labels):

        scores = self.emissions(
            input_ids, mask
        )

        return -self.crf(
            scores,
            labels,
            mask=mask,
            reduction="token_mean"
        )

    def decode(self, input_ids, mask):

        scores = self.emissions(
            input_ids, mask
        )

        return self.crf.decode(
            scores,
            mask=mask
        )
