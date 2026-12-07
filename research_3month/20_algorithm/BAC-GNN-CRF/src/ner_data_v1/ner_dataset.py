
from pathlib import Path
from collections import Counter
import json
import torch
from torch.utils.data import Dataset, DataLoader

PAD = "<PAD>"
UNK = "<UNK>"

ENTITY_TYPES = [
    "PER", "LOC", "JOB",
    "ORG", "BOO", "WAR"
]

LABELS = ["O"] + [
    f"{prefix}-{entity_type}"
    for entity_type in ENTITY_TYPES
    for prefix in ("B", "I")
]

LABEL2ID = {
    label: i for i, label in enumerate(LABELS)
}

ID2LABEL = {
    i: label for label, i in LABEL2ID.items()
}

def read_jsonl(path):
    return [
        json.loads(line)
        for line in Path(path).read_text(
            encoding="utf-8"
        ).splitlines()
        if line.strip()
    ]

def build_vocab(train_path, min_freq=1):
    rows = read_jsonl(train_path)

    assert all(
        row["split"] == "train"
        for row in rows
    )

    counts = Counter(
        token
        for row in rows
        for token in row["tokens"]
    )

    assert PAD not in counts
    assert UNK not in counts

    vocab = {PAD: 0, UNK: 1}

    for token, count in sorted(
        counts.items(),
        key=lambda x: (-x[1], x[0])
    ):
        if count >= min_freq:
            vocab[token] = len(vocab)

    return vocab

class NERDataset(Dataset):

    def __init__(self, path, vocab):

        self.rows = read_jsonl(path)
        self.vocab = vocab

        assert self.rows

        for row in self.rows:

            assert row["tokens"]

            assert len(row["tokens"]) == len(
                row["tags"]
            )

            assert all(
                tag in LABEL2ID
                for tag in row["tags"]
            )

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, index):

        row = self.rows[index]

        token_ids = [
            self.vocab.get(
                token, self.vocab[UNK]
            )
            for token in row["tokens"]
        ]

        label_ids = [
            LABEL2ID[tag]
            for tag in row["tags"]
        ]

        return {
            "sample_id": row["sample_id"],
            "source_line": row["source_line"],
            "tokens": row["tokens"],
            "tags": row["tags"],
            "input_ids": token_ids,
            "labels": label_ids,
            "length": len(token_ids)
        }

def collate_fn(batch):

    assert batch

    batch_size = len(batch)

    max_len = max(
        item["length"] for item in batch
    )

    input_ids = torch.zeros(
        (batch_size, max_len),
        dtype=torch.long
    )

    labels = torch.zeros(
        (batch_size, max_len),
        dtype=torch.long
    )

    mask = torch.zeros(
        (batch_size, max_len),
        dtype=torch.bool
    )

    lengths = []

    for i, item in enumerate(batch):

        length = item["length"]

        input_ids[i, :length] = torch.tensor(
            item["input_ids"],
            dtype=torch.long
        )

        labels[i, :length] = torch.tensor(
            item["labels"],
            dtype=torch.long
        )

        mask[i, :length] = True
        lengths.append(length)

    return {
        "input_ids": input_ids,
        "labels": labels,
        "mask": mask,
        "lengths": torch.tensor(
            lengths, dtype=torch.long
        ),
        "sample_ids": [
            x["sample_id"] for x in batch
        ],
        "source_lines": [
            x["source_line"] for x in batch
        ],
        "tokens": [
            x["tokens"] for x in batch
        ],
        "tags": [
            x["tags"] for x in batch
        ]
    }

def make_loader(
    dataset,
    batch_size=16,
    shuffle=False,
    seed=20261203
):

    generator = torch.Generator()
    generator.manual_seed(seed)

    return DataLoader(
        dataset,
        batch_size=batch_size,
        shuffle=shuffle,
        collate_fn=collate_fn,
        num_workers=0,
        generator=generator
    )
