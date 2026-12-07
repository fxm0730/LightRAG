
import torch
from torch import nn
from torchcrf import CRF
from transformers import AutoModel


class BertCRF(nn.Module):

    def __init__(
        self,
        model_path,
        num_labels,
        dropout=0.1
    ):
        super().__init__()

        self.bert = AutoModel.from_pretrained(
            model_path,
            local_files_only=True,
            trust_remote_code=False,
            use_safetensors=True
        )

        self.num_labels = num_labels

        self.dropout = nn.Dropout(dropout)

        self.classifier = nn.Linear(
            self.bert.config.hidden_size,
            num_labels
        )

        self.crf = CRF(
            num_tags=num_labels,
            batch_first=True
        )

    def emissions(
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

        gather_index = (
            first_positions.unsqueeze(-1)
            .expand(
                -1,
                -1,
                encoded.size(-1)
            )
        )

        token_features = torch.gather(
            encoded,
            dim=1,
            index=gather_index
        )

        token_features = (
            token_features
            * token_mask.unsqueeze(-1)
        )

        return self.classifier(
            self.dropout(token_features)
        )

    def forward(
        self,
        input_ids,
        attention_mask,
        token_type_ids,
        first_positions,
        token_mask,
        labels=None
    ):

        emissions = self.emissions(
            input_ids,
            attention_mask,
            token_type_ids,
            first_positions,
            token_mask
        )

        if labels is not None:

            return -self.crf(
                emissions,
                labels,
                mask=token_mask.bool(),
                reduction="token_mean"
            )

        return self.crf.decode(
            emissions,
            mask=token_mask.bool()
        )


def collate_batch(rows, pad_token_id=0):

    assert rows

    batch_size = len(rows)

    max_encoded = max(
        len(r["input_ids"]) for r in rows
    )

    max_tokens = max(
        len(r["label_ids"]) for r in rows
    )

    input_ids = torch.full(
        (batch_size, max_encoded),
        pad_token_id,
        dtype=torch.long
    )

    attention_mask = torch.zeros(
        (batch_size, max_encoded),
        dtype=torch.long
    )

    token_type_ids = torch.zeros_like(
        input_ids
    )

    first_positions = torch.zeros(
        (batch_size, max_tokens),
        dtype=torch.long
    )

    token_mask = torch.zeros(
        (batch_size, max_tokens),
        dtype=torch.bool
    )

    labels = torch.zeros(
        (batch_size, max_tokens),
        dtype=torch.long
    )

    for i, row in enumerate(rows):

        n = len(row["input_ids"])
        m = len(row["label_ids"])

        assert n > 0 and m > 0

        assert len(row["tokens"]) == m
        assert len(row["labels"]) == m

        assert len(
            row["first_subword_positions"]
        ) == m

        assert len(row["attention_mask"]) == n
        assert len(row["token_type_ids"]) == n

        assert all(
            0 <= p < n
            for p in row[
                "first_subword_positions"
            ]
        )

        input_ids[i, :n] = torch.tensor(
            row["input_ids"]
        )

        attention_mask[i, :n] = torch.tensor(
            row["attention_mask"]
        )

        token_type_ids[i, :n] = torch.tensor(
            row["token_type_ids"]
        )

        first_positions[i, :m] = torch.tensor(
            row["first_subword_positions"]
        )

        labels[i, :m] = torch.tensor(
            row["label_ids"]
        )

        token_mask[i, :m] = True

    assert token_mask[:, 0].all()

    return {
        "input_ids": input_ids,
        "attention_mask": attention_mask,
        "token_type_ids": token_type_ids,
        "first_positions": first_positions,
        "token_mask": token_mask,
        "labels": labels
    }
