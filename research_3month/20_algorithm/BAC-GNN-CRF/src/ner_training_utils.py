
import math
import random
from collections import Counter

import numpy as np
import torch

from transformers import (
    get_linear_schedule_with_warmup
)

from seqeval.metrics import (
    precision_score,
    recall_score,
    f1_score,
    classification_report
)

from seqeval.scheme import IOB2


def set_seed(seed):

    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)

    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def move_batch(batch, device):

    return {
        k: v.to(device)
        if isinstance(v, torch.Tensor)
        else v
        for k, v in batch.items()
    }


def build_optimizer(
    model,
    encoder_lr=2e-5,
    head_lr=1e-3,
    weight_decay=0.01,
    encoder_prefixes=("bert.",)
):

    groups = {}

    for name, p in model.named_parameters():

        if not p.requires_grad:
            continue

        encoder = name.startswith(
            encoder_prefixes
        )

        no_decay = (
            name.endswith(".bias")
            or "LayerNorm.weight" in name
            or name.startswith("crf.")
        )

        key = (encoder, no_decay)

        groups.setdefault(key, []).append(p)

    parameters = []

    for (encoder, no_decay), params in groups.items():

        parameters.append({
            "params": params,
            "lr": encoder_lr if encoder else head_lr,
            "weight_decay":
                0.0 if no_decay else weight_decay
        })

    assigned = [
        id(p)
        for group in parameters
        for p in group["params"]
    ]

    expected = {
        id(p)
        for p in model.parameters()
        if p.requires_grad
    }

    assert len(assigned) == len(set(assigned))
    assert set(assigned) == expected

    return torch.optim.AdamW(parameters)


def build_scheduler(
    optimizer,
    batches_per_epoch,
    accumulation_steps,
    epochs,
    warmup_ratio=0.1
):

    assert batches_per_epoch > 0
    assert accumulation_steps > 0
    assert epochs > 0
    assert 0 <= warmup_ratio < 1

    total = math.ceil(
        batches_per_epoch / accumulation_steps
    ) * epochs

    warmup = min(
        int(total * warmup_ratio),
        total - 1
    )

    scheduler = get_linear_schedule_with_warmup(
        optimizer,
        num_warmup_steps=warmup,
        num_training_steps=total
    )

    return scheduler, total


def train_epoch(
    model,
    loader,
    optimizer,
    scheduler,
    device,
    accumulation_steps=4,
    max_grad_norm=1.0
):

    assert len(loader) > 0
    assert accumulation_steps > 0

    model.train()

    optimizer.zero_grad(set_to_none=True)

    window_tokens = 0
    total_tokens = 0
    total_loss = 0.0
    updates = 0

    history = []

    for step, raw in enumerate(loader, 1):

        batch = move_batch(raw, device)

        n = int(
            batch["token_mask"].sum().item()
        )

        assert n > 0

        loss = model(**batch)

        assert loss.ndim == 0

        if not torch.isfinite(loss).item():
            raise FloatingPointError(
                "Non-finite loss"
            )

        value = float(loss.detach().cpu())

        (loss * n).backward()

        window_tokens += n
        total_tokens += n
        total_loss += value * n

        if (
            step % accumulation_steps == 0
            or step == len(loader)
        ):

            for p in model.parameters():

                if p.grad is not None:
                    p.grad.div_(window_tokens)

            norm = torch.nn.utils.clip_grad_norm_(
                model.parameters(),
                max_grad_norm,
                error_if_nonfinite=True
            )

            used_lrs = [
                g["lr"]
                for g in optimizer.param_groups
            ]

            optimizer.step()

            if scheduler is not None:
                scheduler.step()

            optimizer.zero_grad(
                set_to_none=True
            )

            updates += 1

            history.append({
                "update": updates,
                "effective_tokens": window_tokens,
                "gradient_norm": float(norm),
                "learning_rates": used_lrs
            })

            window_tokens = 0

    assert window_tokens == 0

    assert updates == math.ceil(
        len(loader) / accumulation_steps
    )

    return {
        "loss": total_loss / total_tokens,
        "tokens": total_tokens,
        "updates": updates,
        "update_history": history
    }


def invalid_bio_count(tags):

    previous = None
    invalid = 0

    for tag in tags:

        if tag == "O":
            previous = None
            continue

        prefix, entity_type = tag.split("-", 1)

        assert prefix in {"B", "I"}
        assert entity_type

        if prefix == "I" and previous != entity_type:
            invalid += 1

        previous = entity_type

    return invalid


def bio_constraints(id_to_label):

    assert len(set(id_to_label)) == len(id_to_label)
    assert "O" in id_to_label

    n = len(id_to_label)

    start = torch.ones(n, dtype=torch.bool)

    transitions = torch.ones(
        n, n, dtype=torch.bool
    )

    for j, current in enumerate(id_to_label):

        if current == "O":
            continue

        prefix, entity_type = current.split("-", 1)

        assert prefix in {"B", "I"}
        assert entity_type

        if prefix == "I":

            start[j] = False

            for i, previous in enumerate(id_to_label):

                transitions[i, j] = previous in {
                    "B-" + entity_type,
                    "I-" + entity_type
                }

    return start, transitions


@torch.no_grad()
def constrained_decode(
    crf,
    emissions,
    mask,
    id_to_label
):

    assert emissions.ndim == 3

    batch, length, n = emissions.shape

    assert n == len(id_to_label)
    assert crf.num_tags == n
    assert mask.shape == (batch, length)

    mask = mask.bool()

    assert mask[:, 0].all()

    assert not (
        mask[:, 1:] & ~mask[:, :-1]
    ).any()

    start_ok, trans_ok = bio_constraints(
        id_to_label
    )

    start_ok = start_ok.to(emissions.device)
    trans_ok = trans_ok.to(emissions.device)

    start = crf.start_transitions.float().masked_fill(
        ~start_ok, float("-inf")
    )

    trans = crf.transitions.float().masked_fill(
        ~trans_ok, float("-inf")
    )

    end = crf.end_transitions.float()

    results = []

    for b in range(batch):

        size = int(mask[b].sum().item())

        scores = start + emissions[b, 0].float()

        history = []

        for t in range(1, size):

            candidates = (
                scores[:, None] + trans
            )

            scores, indices = candidates.max(dim=0)

            scores = (
                scores + emissions[b, t].float()
            )

            history.append(indices)

        last = int((scores + end).argmax().item())

        path = [last]

        for indices in reversed(history):

            last = int(indices[last].item())

            path.append(last)

        path.reverse()

        assert len(path) == size

        tags = [
            id_to_label[i] for i in path
        ]

        assert invalid_bio_count(tags) == 0

        results.append(path)

    return results


def entity_metrics(gold, predicted):

    assert len(gold) == len(predicted)
    assert len(gold) > 0

    for a, b in zip(gold, predicted):

        assert len(a) == len(b)
        assert invalid_bio_count(a) == 0

    options = {
        "mode": "strict",
        "scheme": IOB2,
        "zero_division": 0
    }

    return {
        "precision": float(
            precision_score(
                gold, predicted, **options
            )
        ),
        "recall": float(
            recall_score(
                gold, predicted, **options
            )
        ),
        "f1": float(
            f1_score(
                gold, predicted, **options
            )
        ),
        "invalid_bio_transitions": sum(
            invalid_bio_count(seq)
            for seq in predicted
        ),
        "gold_entity_support": dict(
            Counter(
                tag[2:]
                for seq in gold
                for tag in seq
                if tag.startswith("B-")
            )
        ),
        "classification_report":
            classification_report(
                gold,
                predicted,
                output_dict=True,
                **options
            )
    }
