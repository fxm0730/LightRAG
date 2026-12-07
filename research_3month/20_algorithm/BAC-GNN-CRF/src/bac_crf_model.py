import torch
from torch import nn
from torchcrf import CRF
from transformers import AutoModel

from bert_crf_baseline import BertCRF, collate_batch


class BacCRF(BertCRF):
    """
    BAC-CRF controlled comparison model.

    Reuses the BERT-CRF character alignment,
    emission and CRF interfaces, while replacing
    the pretrained encoder with ancient Chinese BERT.
    """

    def __init__(
        self,
        model_path,
        num_labels,
        dropout=0.1
    ):
        nn.Module.__init__(self)

        self.bert, loading_info = (
            AutoModel.from_pretrained(
                model_path,
                local_files_only=True,
                trust_remote_code=False,
                use_safetensors=True,
                add_pooling_layer=False,
                output_loading_info=True
            )
        )

        for key in (
            "missing_keys",
            "unexpected_keys",
            "mismatched_keys",
            "error_msgs"
        ):
            if loading_info.get(key):
                raise RuntimeError(
                    f"{key}: {loading_info[key]}"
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
