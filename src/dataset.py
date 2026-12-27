import logging
import torch
from torch.utils.data import Dataset
from transformers import AutoTokenizer
from typing import List, Dict, Any, Optional
from src.config import DEFAULT_MODEL_NAME, MAX_CHUNK_LENGTH, CHUNK_STRIDE, MAX_CHUNKS, NUM_IPC_SECTIONS, IPC_TO_IDX

logger = logging.getLogger(__name__)


class LegalJudgmentDataset(Dataset):
    """
    Dataset loader for Multi-Task Legal Judgment Prediction with hierarchical chunking.
    Produces tensors with shape: (num_chunks, max_chunk_len).
    """
    def __init__(
        self,
        data: List[Dict[str, Any]],
        tokenizer_name: str = DEFAULT_MODEL_NAME,
        max_chunks: int = MAX_CHUNKS,
        tokenizer: Optional[Any] = None
    ):
        self.data = data
        self.tokenizer = tokenizer if tokenizer is not None else AutoTokenizer.from_pretrained(tokenizer_name)
        self.max_chunks = max_chunks
        self.chunk_len = MAX_CHUNK_LENGTH
        self.stride = CHUNK_STRIDE

        # Prevent spurious warning when tokenizing multi-chunk legal documents prior to windowing
        max_doc_tokens = self.max_chunks * self.chunk_len + 64
        if getattr(self.tokenizer, "model_max_length", 512) < max_doc_tokens:
            self.tokenizer.model_max_length = max_doc_tokens

    def __len__(self) -> int:
        return len(self.data)

    def _chunk_text(self, text: str) -> Dict[str, torch.Tensor]:
        max_raw_tokens = self.max_chunks * (self.chunk_len - 2)
        tokens = self.tokenizer(
            text or "",
            add_special_tokens=False,
            return_tensors="pt",
            truncation=True,
            max_length=max_raw_tokens
        )
        input_ids = tokens["input_ids"][0].long()
        attention_mask = tokens["attention_mask"][0].long()

        total_tokens = len(input_ids)
        chunk_input_ids = []
        chunk_attention_masks = []

        effective_chunk_size = self.chunk_len - 2  # reserve space for [CLS] and [SEP]
        cls_id = self.tokenizer.cls_token_id if self.tokenizer.cls_token_id is not None else 101
        sep_id = self.tokenizer.sep_token_id if self.tokenizer.sep_token_id is not None else 102
        pad_id = self.tokenizer.pad_token_id if self.tokenizer.pad_token_id is not None else 0

        if total_tokens == 0:
            # Guarantee at least one active [CLS] [SEP] chunk for empty/minimal strings
            c_ids = torch.full((self.chunk_len,), pad_id, dtype=torch.long)
            c_ids[0] = cls_id
            c_ids[1] = sep_id
            c_mask = torch.zeros(self.chunk_len, dtype=torch.long)
            c_mask[0] = 1
            c_mask[1] = 1
            chunk_input_ids.append(c_ids)
            chunk_attention_masks.append(c_mask)
        else:
            start = 0
            while start < total_tokens and len(chunk_input_ids) < self.max_chunks:
                end = min(start + effective_chunk_size, total_tokens)

                c_ids = torch.cat([
                    torch.tensor([cls_id], dtype=torch.long),
                    input_ids[start:end],
                    torch.tensor([sep_id], dtype=torch.long)
                ])
                c_mask = torch.cat([
                    torch.tensor([1], dtype=torch.long),
                    attention_mask[start:end],
                    torch.tensor([1], dtype=torch.long)
                ])

                pad_len = self.chunk_len - len(c_ids)
                if pad_len > 0:
                    c_ids = torch.cat([c_ids, torch.full((pad_len,), pad_id, dtype=torch.long)])
                    c_mask = torch.cat([c_mask, torch.zeros(pad_len, dtype=torch.long)])

                chunk_input_ids.append(c_ids)
                chunk_attention_masks.append(c_mask)

                if end >= total_tokens:
                    break
                start += self.stride

        # Pad with inactive zero-mask chunks up to max_chunks
        while len(chunk_input_ids) < self.max_chunks:
            chunk_input_ids.append(torch.full((self.chunk_len,), pad_id, dtype=torch.long))
            chunk_attention_masks.append(torch.zeros(self.chunk_len, dtype=torch.long))

        return {
            "input_ids": torch.stack(chunk_input_ids),        # (max_chunks, chunk_len)
            "attention_mask": torch.stack(chunk_attention_masks)
        }

    def __getitem__(self, idx: int) -> Dict[str, Any]:
        item = self.data[idx]
        text = item["facts"]

        enc = self._chunk_text(text)

        # Target 1: Binary Outcome (0 or 1)
        outcome = torch.tensor(int(item.get("outcome", 0)), dtype=torch.long)

        # Target 2: Multi-label IPC sections (multi-hot vector of length 15)
        sec_targets = torch.zeros(NUM_IPC_SECTIONS, dtype=torch.float)
        for sec in item.get("sections", []):
            sec_clean = str(sec).replace("IPC", "").strip().upper()
            if sec_clean in IPC_TO_IDX:
                sec_targets[IPC_TO_IDX[sec_clean]] = 1.0

        # Target 3: Punishment Bucket (0, 1, 2, or 3)
        punishment = torch.tensor(int(item.get("punishment_bucket", 0)), dtype=torch.long)

        return {
            "input_ids": enc["input_ids"],
            "attention_mask": enc["attention_mask"],
            "outcome": outcome,
            "sections": sec_targets,
            "punishment": punishment,
            "case_id": str(item.get("id", f"case_{idx}"))
        }
