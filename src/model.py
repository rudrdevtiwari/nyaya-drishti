import torch
import torch.nn as nn
from transformers import AutoModel, AutoConfig
from typing import Tuple, Dict, Any
from src.config import DEFAULT_MODEL_NAME, NUM_IPC_SECTIONS, NUM_PUNISHMENT_BUCKETS, DEFAULT_LOSS_WEIGHTS

class MultiTaskInLegalBERT(nn.Module):
    """
    Multi-Task Architecture with shared InLegalBERT encoder and hierarchical chunk pooling.
    Outputs:
    1. Outcome logits (Binary: 2)
    2. Sections logits (Multi-label: NUM_IPC_SECTIONS)
    3. Punishment logits (Multi-class: NUM_PUNISHMENT_BUCKETS)
    """
    def __init__(self, pretrained_model_name: str = DEFAULT_MODEL_NAME, 
                 num_sections: int = NUM_IPC_SECTIONS, 
                 num_punishments: int = NUM_PUNISHMENT_BUCKETS,
                 dropout_rate: float = 0.2):
        super().__init__()
        self.config = AutoConfig.from_pretrained(pretrained_model_name)
        self.encoder = AutoModel.from_pretrained(pretrained_model_name, config=self.config)
        hidden_size = self.config.hidden_size
        
        self.dropout = nn.Dropout(dropout_rate)
        
        # Task 1: Binary Outcome (Allowed / Dismissed)
        self.outcome_head = nn.Sequential(
            nn.Linear(hidden_size, hidden_size // 2),
            nn.ReLU(),
            nn.Dropout(dropout_rate),
            nn.Linear(hidden_size // 2, 2)
        )
        
        # Task 2: Multi-label IPC Sections
        self.sections_head = nn.Sequential(
            nn.Linear(hidden_size, hidden_size // 2),
            nn.ReLU(),
            nn.Dropout(dropout_rate),
            nn.Linear(hidden_size // 2, num_sections)
        )
        
        # Task 3: Punishment Severity Bucket (4 classes)
        self.punishment_head = nn.Sequential(
            nn.Linear(hidden_size, hidden_size // 2),
            nn.ReLU(),
            nn.Dropout(dropout_rate),
            nn.Linear(hidden_size // 2, num_punishments)
        )
        
    def forward(self, input_ids: torch.Tensor, attention_mask: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor]:
        """
        input_ids: (batch_size, num_chunks, chunk_len)
        attention_mask: (batch_size, num_chunks, chunk_len)
        """
        batch_size, num_chunks, chunk_len = input_ids.shape
        
        # Flatten chunks to process through encoder in parallel
        flat_input_ids = input_ids.view(-1, chunk_len)
        flat_attention_mask = attention_mask.view(-1, chunk_len)
        
        outputs = self.encoder(input_ids=flat_input_ids, attention_mask=flat_attention_mask)
        # Extract [CLS] token representation for each chunk
        cls_representations = outputs.last_hidden_state[:, 0, :] # (batch_size * num_chunks, hidden_size)
        
        # Reshape back to (batch_size, num_chunks, hidden_size)
        chunk_embeddings = cls_representations.view(batch_size, num_chunks, -1)
        
        # Mask out completely empty chunks (where all attention mask tokens are 0)
        chunk_active_mask = (attention_mask.sum(dim=-1) > 0).float().unsqueeze(-1) # (batch_size, num_chunks, 1)
        sum_embeddings = (chunk_embeddings * chunk_active_mask).sum(dim=1)
        num_active = chunk_active_mask.sum(dim=1).clamp(min=1.0)
        doc_embedding = sum_embeddings / num_active # Mean pooling across active chunks (batch_size, hidden_size)
        
        doc_repr = self.dropout(doc_embedding)
        
        # Multi-task head predictions
        outcome_logits = self.outcome_head(doc_repr)
        sections_logits = self.sections_head(doc_repr)
        punishment_logits = self.punishment_head(doc_repr)
        
        return outcome_logits, sections_logits, punishment_logits, doc_embedding


def compute_multitask_loss(
    logits: Tuple[torch.Tensor, torch.Tensor, torch.Tensor],
    targets: Tuple[torch.Tensor, torch.Tensor, torch.Tensor],
    loss_weights: Tuple[float, float, float] = DEFAULT_LOSS_WEIGHTS
) -> Tuple[torch.Tensor, Dict[str, float]]:
    """
    Computes weighted joint loss across the three judicial tasks.
    """
    out_logits, sec_logits, pun_logits = logits
    y_outcome, y_sections, y_punishment = targets
    
    criterion_outcome = nn.CrossEntropyLoss()
    criterion_sections = nn.BCEWithLogitsLoss()
    criterion_punishment = nn.CrossEntropyLoss()
    
    loss_outcome = criterion_outcome(out_logits, y_outcome)
    loss_sections = criterion_sections(sec_logits, y_sections)
    loss_punishment = criterion_punishment(pun_logits, y_punishment)
    
    w1, w2, w3 = loss_weights
    total_loss = w1 * loss_outcome + w2 * loss_sections + w3 * loss_punishment
    
    return total_loss, {
        "loss_total": total_loss.item(),
        "loss_outcome": loss_outcome.item(),
        "loss_sections": loss_sections.item(),
        "loss_punishment": loss_punishment.item()
    }
