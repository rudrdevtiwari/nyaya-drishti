import torch
from torch.utils.data import Dataset
from transformers import AutoTokenizer
from typing import List, Dict, Any
from src.config import DEFAULT_MODEL_NAME, MAX_CHUNK_LENGTH, CHUNK_STRIDE, MAX_CHUNKS, NUM_IPC_SECTIONS, IPC_TO_IDX

class LegalJudgmentDataset(Dataset):
    """
    Dataset loader for Multi-Task Legal Judgment Prediction with hierarchical chunking.
    Produces tensors with shape: (num_chunks, max_chunk_len).
    """
    def __init__(self, data: List[Dict[str, Any]], tokenizer_name: str = DEFAULT_MODEL_NAME, max_chunks: int = MAX_CHUNKS):
        self.data = data
        self.tokenizer = AutoTokenizer.from_pretrained(tokenizer_name)
        self.max_chunks = max_chunks
        self.chunk_len = MAX_CHUNK_LENGTH
        self.stride = CHUNK_STRIDE
        
    def __len__(self):
        return len(self.data)
        
    def _chunk_text(self, text: str) -> Dict[str, torch.Tensor]:
        # Tokenize entire document without truncation
        tokens = self.tokenizer(
            text,
            add_special_tokens=False,
            return_tensors="pt",
            truncation=False
        )
        input_ids = tokens["input_ids"][0]
        attention_mask = tokens["attention_mask"][0]
        
        total_tokens = len(input_ids)
        chunk_input_ids = []
        chunk_attention_masks = []
        
        effective_chunk_size = self.chunk_len - 2 # reserve space for [CLS] and [SEP]
        
        start = 0
        while start < total_tokens and len(chunk_input_ids) < self.max_chunks:
            end = min(start + effective_chunk_size, total_tokens)
            
            c_ids = torch.cat([
                torch.tensor([self.tokenizer.cls_token_id]),
                input_ids[start:end],
                torch.tensor([self.tokenizer.sep_token_id])
            ])
            c_mask = torch.cat([
                torch.tensor([1]),
                attention_mask[start:end],
                torch.tensor([1])
            ])
            
            # Pad to max_chunk_len
            pad_len = self.chunk_len - len(c_ids)
            if pad_len > 0:
                c_ids = torch.cat([c_ids, torch.tensor([self.tokenizer.pad_token_id] * pad_len)])
                c_mask = torch.cat([c_mask, torch.tensor([0] * pad_len)])
                
            chunk_input_ids.append(c_ids)
            chunk_attention_masks.append(c_mask)
            
            start += self.stride
            
        # Pad with dummy zero-chunks if document is shorter than max_chunks
        while len(chunk_input_ids) < self.max_chunks:
            chunk_input_ids.append(torch.tensor([self.tokenizer.pad_token_id] * self.chunk_len))
            chunk_attention_masks.append(torch.zeros(self.chunk_len, dtype=torch.long))
            
        return {
            "input_ids": torch.stack(chunk_input_ids), # (max_chunks, chunk_len)
            "attention_mask": torch.stack(chunk_attention_masks)
        }
        
    def __getitem__(self, idx: int) -> Dict[str, torch.Tensor]:
        item = self.data[idx]
        text = item["facts"]
        
        enc = self._chunk_text(text)
        
        # Target 1: Binary Outcome (0 or 1)
        outcome = torch.tensor(item.get("outcome", 0), dtype=torch.long)
        
        # Target 2: Multi-label IPC sections (one-hot vector of length 15)
        sec_targets = torch.zeros(NUM_IPC_SECTIONS, dtype=torch.float)
        for sec in item.get("sections", []):
            if sec in IPC_TO_IDX:
                sec_targets[IPC_TO_IDX[sec]] = 1.0
                
        # Target 3: Punishment Bucket (0, 1, 2, or 3)
        punishment = torch.tensor(item.get("punishment_bucket", 0), dtype=torch.long)
        
        return {
            "input_ids": enc["input_ids"],
            "attention_mask": enc["attention_mask"],
            "outcome": outcome,
            "sections": sec_targets,
            "punishment": punishment,
            "case_id": item.get("id", f"case_{idx}")
        }
