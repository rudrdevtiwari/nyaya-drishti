import os
import json
import math
import time
from contextlib import nullcontext
import torch
from torch.optim import AdamW
from torch.utils.data import DataLoader
from transformers import get_linear_schedule_with_warmup
from tqdm import tqdm
import numpy as np

from src.config import (
    DEFAULT_MODEL_NAME, CHECKPOINTS_DIR, DEFAULT_BATCH_SIZE,
    GRADIENT_ACCUMULATION_STEPS, LEARNING_RATE, NUM_EPOCHS,
    WEIGHT_DECAY, WARMUP_RATIO, DEFAULT_LOSS_WEIGHTS, TOP_IPC_SECTIONS
)
from src.dataset import LegalJudgmentDataset
from src.model import MultiTaskInLegalBERT, compute_multitask_loss
from src.evaluate import evaluate_predictions


def _get_autocast(use_cuda: bool):
    if not use_cuda:
        return nullcontext()
    if hasattr(torch, "amp") and hasattr(torch.amp, "autocast"):
        return torch.amp.autocast("cuda", enabled=True)
    return torch.cuda.amp.autocast(enabled=True)


def _get_grad_scaler(use_cuda: bool):
    if hasattr(torch, "amp") and hasattr(torch.amp, "GradScaler"):
        return torch.amp.GradScaler("cuda", enabled=use_cuda)
    return torch.cuda.amp.GradScaler(enabled=use_cuda)


def train_epoch(model, dataloader, optimizer, scheduler, scaler, device, loss_weights, grad_accum_steps):
    model.train()
    total_loss = 0.0
    use_cuda = device.type == "cuda"
    optimizer.zero_grad()

    progress = tqdm(dataloader, desc="Training")
    num_batches = len(dataloader)

    for step, batch in enumerate(progress):
        input_ids = batch["input_ids"].to(device)
        attention_mask = batch["attention_mask"].to(device)

        targets = (
            batch["outcome"].to(device),
            batch["sections"].to(device),
            batch["punishment"].to(device)
        )

        with _get_autocast(use_cuda):
            out_logits, sec_logits, pun_logits, _ = model(input_ids, attention_mask)
            loss, loss_dict = compute_multitask_loss(
                (out_logits, sec_logits, pun_logits),
                targets,
                loss_weights=loss_weights
            )
            scaled_loss = loss / grad_accum_steps

        if use_cuda:
            scaler.scale(scaled_loss).backward()
        else:
            scaled_loss.backward()

        total_loss += float(loss.item())

        if (step + 1) % grad_accum_steps == 0 or (step + 1) == num_batches:
            if use_cuda:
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
            "loss": f"{loss.item():.4f}",
            "out": f"{loss_dict['loss_outcome']:.3f}",
            "sec": f"{loss_dict['loss_sections']:.3f}",
            "pun": f"{loss_dict['loss_punishment']:.3f}"
        })

    return total_loss / max(1, num_batches)


def evaluate_model(model, dataloader, device):
    model.eval()
    use_cuda = device.type == "cuda"
    all_out_true, all_out_pred = [], []
    all_sec_true, all_sec_probs = [], []
    all_pun_true, all_pun_pred = [], []

    with torch.no_grad():
        for batch in tqdm(dataloader, desc="Evaluating"):
            input_ids = batch["input_ids"].to(device)
            attention_mask = batch["attention_mask"].to(device)

            with _get_autocast(use_cuda):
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


def run_training(
    train_data_path: str,
    val_data_path: str,
    test_data_path: str = None,
    model_name: str = DEFAULT_MODEL_NAME,
    epochs: int = NUM_EPOCHS,
    batch_size: int = DEFAULT_BATCH_SIZE,
    grad_accum_steps: int = GRADIENT_ACCUMULATION_STEPS,
    learning_rate: float = LEARNING_RATE
):
    os.makedirs(CHECKPOINTS_DIR, exist_ok=True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    use_cuda = device.type == "cuda"
    print(f"[Nyaya Drishti] Using device: {device} | Encoder: {model_name}")

    with open(train_data_path, "r", encoding="utf-8") as f:
        train_data = json.load(f)
    with open(val_data_path, "r", encoding="utf-8") as f:
        val_data = json.load(f)

    if not train_data or not val_data:
        raise ValueError("Train and validation datasets must be non-empty.")

    print(f"[Nyaya Drishti] Train samples: {len(train_data)} | Val samples: {len(val_data)}")

    train_dataset = LegalJudgmentDataset(train_data, tokenizer_name=model_name)
    val_dataset = LegalJudgmentDataset(val_data, tokenizer_name=model_name, tokenizer=train_dataset.tokenizer)

    train_loader = DataLoader(train_dataset, batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(val_dataset, batch_size=batch_size, shuffle=False)

    model = MultiTaskInLegalBERT(pretrained_model_name=model_name).to(device)

    no_decay = ["bias", "LayerNorm.weight"]
    optimizer_grouped_parameters = [
        {
            "params": [p for n, p in model.named_parameters() if not any(nd in n for nd in no_decay)],
            "weight_decay": WEIGHT_DECAY
        },
        {
            "params": [p for n, p in model.named_parameters() if any(nd in n for nd in no_decay)],
            "weight_decay": 0.0
        }
    ]
    optimizer = AdamW(optimizer_grouped_parameters, lr=learning_rate)

    steps_per_epoch = max(1, math.ceil(len(train_loader) / grad_accum_steps))
    total_steps = max(1, steps_per_epoch * epochs)
    warmup_steps = int(total_steps * WARMUP_RATIO)
    scheduler = get_linear_schedule_with_warmup(
        optimizer,
        num_warmup_steps=warmup_steps,
        num_training_steps=total_steps
    )
    scaler = _get_grad_scaler(use_cuda)

    best_score = -1.0
    history = []
    save_path = os.path.join(CHECKPOINTS_DIR, "best_multitask_model.pt")
    metrics_path = os.path.join(CHECKPOINTS_DIR, "training_metrics.json")

    start_time = time.time()
    for epoch in range(1, epochs + 1):
        print(f"\n--- Epoch {epoch}/{epochs} ---")
        train_loss = train_epoch(
            model, train_loader, optimizer, scheduler, scaler,
            device, DEFAULT_LOSS_WEIGHTS, grad_accum_steps
        )
        val_metrics = evaluate_model(model, val_loader, device)

        out_f1 = val_metrics["outcome"]["macro_f1"]
        sec_f1 = val_metrics["sections"]["micro_f1"]
        pun_f1 = val_metrics["punishment"]["macro_f1"]
        avg_score = (out_f1 + sec_f1 + pun_f1) / 3.0

        print(f"Epoch {epoch} Train Loss: {train_loss:.4f}")
        print(f"Validation Outcome Acc: {val_metrics['outcome']['accuracy']:.4f} | Macro-F1: {out_f1:.4f}")
        print(f"Validation Sections Micro-F1: {sec_f1:.4f} | Hamming Loss: {val_metrics['sections']['hamming_loss']:.4f}")
        print(f"Validation Punishment Acc: {val_metrics['punishment']['accuracy']:.4f} | Macro-F1: {pun_f1:.4f}")

        epoch_record = {
            "epoch": epoch,
            "train_loss": round(train_loss, 4),
            "avg_composite_f1": round(avg_score, 4),
            "val_metrics": val_metrics
        }
        history.append(epoch_record)

        if avg_score >= best_score:
            best_score = avg_score
            checkpoint_payload = {
                "model_state_dict": model.state_dict(),
                "model_name": model_name,
                "epoch": epoch,
                "best_composite_f1": round(best_score, 4),
                "val_metrics": val_metrics,
                "top_ipc_sections": TOP_IPC_SECTIONS,
                "train_samples": len(train_data),
                "val_samples": len(val_data)
            }
            torch.save(checkpoint_payload, save_path)
            print(f"[*] Best checkpoint saved to {save_path} (Composite F1: {avg_score:.4f})")

    summary = {
        "model_name": model_name,
        "epochs_completed": epochs,
        "train_samples": len(train_data),
        "val_samples": len(val_data),
        "best_composite_f1": round(best_score, 4),
        "elapsed_seconds": round(time.time() - start_time, 1),
        "history": history
    }

    if test_data_path and os.path.exists(test_data_path):
        with open(test_data_path, "r", encoding="utf-8") as f:
            test_data = json.load(f)
        if test_data:
            print(f"\n--- Evaluating Best Checkpoint on Held-Out Test Set ({len(test_data)} cases) ---")
            best_ckpt = torch.load(save_path, map_location=device, weights_only=False)
            state_dict = best_ckpt["model_state_dict"] if isinstance(best_ckpt, dict) and "model_state_dict" in best_ckpt else best_ckpt
            model.load_state_dict(state_dict)
            test_dataset = LegalJudgmentDataset(test_data, tokenizer_name=model_name, tokenizer=train_dataset.tokenizer)
            test_loader = DataLoader(test_dataset, batch_size=batch_size, shuffle=False)
            test_metrics = evaluate_model(model, test_loader, device)
            summary["test_samples"] = len(test_data)
            summary["test_metrics"] = test_metrics
            print(f"Test Outcome Acc: {test_metrics['outcome']['accuracy']:.4f} | Macro-F1: {test_metrics['outcome']['macro_f1']:.4f}")
            print(f"Test Sections Micro-F1: {test_metrics['sections']['micro_f1']:.4f}")
            print(f"Test Punishment Macro-F1: {test_metrics['punishment']['macro_f1']:.4f}")

    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(f"[*] Training metrics saved to {metrics_path}")
    return summary


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Train Multi-Task InLegalBERT for Nyaya Drishti")
    default_train = "data/processed/train.json" if os.path.exists("data/processed/train.json") else "data/sample_cases.json"
    default_val = "data/processed/val.json" if os.path.exists("data/processed/val.json") else "data/sample_cases.json"
    default_test = "data/processed/test.json" if os.path.exists("data/processed/test.json") else None

    parser.add_argument("--train", type=str, default=default_train)
    parser.add_argument("--val", type=str, default=default_val)
    parser.add_argument("--test", type=str, default=default_test)
    parser.add_argument("--model-name", type=str, default=DEFAULT_MODEL_NAME)
    parser.add_argument("--epochs", type=int, default=NUM_EPOCHS)
    parser.add_argument("--batch-size", type=int, default=DEFAULT_BATCH_SIZE)
    parser.add_argument("--grad-accum", type=int, default=GRADIENT_ACCUMULATION_STEPS)
    parser.add_argument("--lr", type=float, default=LEARNING_RATE)
    args = parser.parse_args()

    if os.path.exists(args.train) and os.path.exists(args.val):
        run_training(
            train_data_path=args.train,
            val_data_path=args.val,
            test_data_path=args.test,
            model_name=args.model_name,
            epochs=args.epochs,
            batch_size=args.batch_size,
            grad_accum_steps=args.grad_accum,
            learning_rate=args.lr
        )
    else:
        print(f"Data files not found ({args.train}, {args.val}). Run `python -m src.prepare_data` first.")
