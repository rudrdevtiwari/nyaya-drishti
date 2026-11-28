import os
import json
import torch
from torch.utils.data import DataLoader
from transformers import AdamW, get_linear_schedule_with_warmup
from tqdm import tqdm
import numpy as np

from src.config import (
    DEFAULT_MODEL_NAME, CHECKPOINTS_DIR, DEFAULT_BATCH_SIZE,
    GRADIENT_ACCUMULATION_STEPS, LEARNING_RATE, NUM_EPOCHS,
    WEIGHT_DECAY, WARMUP_RATIO, DEFAULT_LOSS_WEIGHTS
)
from src.dataset import LegalJudgmentDataset
from src.model import MultiTaskInLegalBERT, compute_multitask_loss
from src.evaluate import evaluate_predictions

def train_epoch(model, dataloader, optimizer, scheduler, scaler, device, loss_weights):
    model.train()
    total_loss = 0.0
    optimizer.zero_grad()
    
    progress = tqdm(dataloader, desc="Training")
    for step, batch in enumerate(progress):
        input_ids = batch["input_ids"].to(device)
        attention_mask = batch["attention_mask"].to(device)
        
        targets = (
            batch["outcome"].to(device),
            batch["sections"].to(device),
            batch["punishment"].to(device)
        )
        
        # Mixed precision training for Colab T4 efficiency
        with torch.cuda.amp.autocast(enabled=torch.cuda.is_available()):
            out_logits, sec_logits, pun_logits, _ = model(input_ids, attention_mask)
            loss, loss_dict = compute_multitask_loss(
                (out_logits, sec_logits, pun_logits),
                targets,
                loss_weights=loss_weights
            )
            loss = loss / GRADIENT_ACCUMULATION_STEPS
            
        if torch.cuda.is_available():
            scaler.scale(loss).backward()
        else:
            loss.backward()
            
        total_loss += loss.item() * GRADIENT_ACCUMULATION_STEPS
        
        if (step + 1) % GRADIENT_ACCUMULATION_STEPS == 0 or (step + 1) == len(dataloader):
            if torch.cuda.is_available():
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
                scaler.step(optimizer)
                scaler.update()
            else:
                torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
                optimizer.step()
                
            scheduler.step()
            optimizer.zero_grad()
            
        progress.set_postfix({
            "loss": f"{loss.item() * GRADIENT_ACCUMULATION_STEPS:.4f}",
            "out": f"{loss_dict['loss_outcome']:.3f}",
            "sec": f"{loss_dict['loss_sections']:.3f}",
            "pun": f"{loss_dict['loss_punishment']:.3f}"
        })
        
    return total_loss / len(dataloader)

def evaluate_model(model, dataloader, device):
    model.eval()
    all_out_true, all_out_pred = [], []
    all_sec_true, all_sec_probs = [], []
    all_pun_true, all_pun_pred = [], []
    
    with torch.no_grad():
        for batch in tqdm(dataloader, desc="Evaluating"):
            input_ids = batch["input_ids"].to(device)
            attention_mask = batch["attention_mask"].to(device)
            
            with torch.cuda.amp.autocast(enabled=torch.cuda.is_available()):
                out_logits, sec_logits, pun_logits, _ = model(input_ids, attention_mask)
                
            all_out_true.append(batch["outcome"].numpy())
            all_out_pred.append(torch.argmax(out_logits, dim=-1).cpu().numpy())
            
            all_sec_true.append(batch["sections"].numpy())
            all_sec_probs.append(torch.sigmoid(sec_logits).cpu().numpy())
            
            all_pun_true.append(batch["punishment"].numpy())
            all_pun_pred.append(torch.argmax(pun_logits, dim=-1).cpu().numpy())
            
    metrics = evaluate_predictions(
        np.concatenate(all_out_true), np.concatenate(all_out_pred),
        np.concatenate(all_sec_true), np.concatenate(all_sec_probs),
        np.concatenate(all_pun_true), np.concatenate(all_pun_pred)
    )
    return metrics

def run_training(train_data_path: str, val_data_path: str, model_name: str = DEFAULT_MODEL_NAME):
    os.makedirs(CHECKPOINTS_DIR, exist_ok=True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Using device: {device}")
    
    with open(train_data_path, "r", encoding="utf-8") as f:
        train_data = json.load(f)
    with open(val_data_path, "r", encoding="utf-8") as f:
        val_data = json.load(f)
        
    train_dataset = LegalJudgmentDataset(train_data, tokenizer_name=model_name)
    val_dataset = LegalJudgmentDataset(val_data, tokenizer_name=model_name)
    
    train_loader = DataLoader(train_dataset, batch_size=DEFAULT_BATCH_SIZE, shuffle=True)
    val_loader = DataLoader(val_dataset, batch_size=DEFAULT_BATCH_SIZE, shuffle=False)
    
    model = MultiTaskInLegalBERT(pretrained_model_name=model_name).to(device)
    
    no_decay = ['bias', 'LayerNorm.weight']
    optimizer_grouped_parameters = [
        {'params': [p for n, p in model.named_parameters() if not any(nd in n for nd in no_decay)], 'weight_decay': WEIGHT_DECAY},
        {'params': [p for n, p in model.named_parameters() if any(nd in n for nd in no_decay)], 'weight_decay': 0.0}
    ]
    optimizer = AdamW(optimizer_grouped_parameters, lr=LEARNING_RATE)
    
    total_steps = (len(train_loader) // GRADIENT_ACCUMULATION_STEPS) * NUM_EPOCHS
    warmup_steps = int(total_steps * WARMUP_RATIO)
    scheduler = get_linear_schedule_with_warmup(optimizer, num_warmup_steps=warmup_steps, num_training_steps=total_steps)
    scaler = torch.cuda.amp.GradScaler(enabled=torch.cuda.is_available())
    
    best_macro_f1 = 0.0
    for epoch in range(1, NUM_EPOCHS + 1):
        print(f"\n--- Epoch {epoch}/{NUM_EPOCHS} ---")
        train_loss = train_epoch(model, train_loader, optimizer, scheduler, scaler, device, DEFAULT_LOSS_WEIGHTS)
        val_metrics = evaluate_model(model, val_loader, device)
        
        print(f"Epoch {epoch} Train Loss: {train_loss:.4f}")
        print(f"Validation Outcome Macro-F1: {val_metrics['outcome']['macro_f1']:.4f}")
        print(f"Validation Sections Micro-F1: {val_metrics['sections']['micro_f1']:.4f}")
        print(f"Validation Punishment Macro-F1: {val_metrics['punishment']['macro_f1']:.4f}")
        
        avg_score = (val_metrics['outcome']['macro_f1'] + val_metrics['sections']['micro_f1'] + val_metrics['punishment']['macro_f1']) / 3.0
        if avg_score > best_macro_f1:
            best_macro_f1 = avg_score
            save_path = os.path.join(CHECKPOINTS_DIR, "best_multitask_model.pt")
            torch.save(model.state_dict(), save_path)
            print(f"[*] Best checkpoint saved to {save_path} (Avg Score: {avg_score:.4f})")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--train", type=str, default="data/sample_cases.json")
    parser.add_argument("--val", type=str, default="data/sample_cases.json")
    args = parser.parse_args()
    
    if os.path.exists(args.train) and os.path.exists(args.val):
        run_training(args.train, args.val)
    else:
        print("Data files not found. Please provide valid paths.")
