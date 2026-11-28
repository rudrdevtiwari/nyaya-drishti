import numpy as np
from sklearn.metrics import (
    accuracy_score, f1_score, precision_score, recall_score,
    hamming_loss, jaccard_score, classification_report
)
from typing import Dict, Any, List

def evaluate_predictions(
    y_true_out: np.ndarray, y_pred_out: np.ndarray,
    y_true_sec: np.ndarray, y_pred_sec_probs: np.ndarray,
    y_true_pun: np.ndarray, y_pred_pun: np.ndarray,
    sec_threshold: float = 0.5
) -> Dict[str, Any]:
    """
    Computes comprehensive evaluation metrics across all 3 judicial tasks.
    """
    # 1. Outcome Metrics
    acc_out = accuracy_score(y_true_out, y_pred_out)
    macro_f1_out = f1_score(y_true_out, y_pred_out, average="macro", zero_division=0)
    
    # 2. Multi-label IPC Section Metrics
    y_pred_sec_binary = (y_pred_sec_probs >= sec_threshold).astype(int)
    micro_f1_sec = f1_score(y_true_sec, y_pred_sec_binary, average="micro", zero_division=0)
    macro_f1_sec = f1_score(y_true_sec, y_pred_sec_binary, average="macro", zero_division=0)
    h_loss_sec = hamming_loss(y_true_sec, y_pred_sec_binary)
    jaccard_sec = jaccard_score(y_true_sec, y_pred_sec_binary, average="samples", zero_division=0)
    
    # 3. Punishment Severity Metrics
    acc_pun = accuracy_score(y_true_pun, y_pred_pun)
    macro_f1_pun = f1_score(y_true_pun, y_pred_pun, average="macro", zero_division=0)
    
    return {
        "outcome": {
            "accuracy": float(acc_out),
            "macro_f1": float(macro_f1_out)
        },
        "sections": {
            "micro_f1": float(micro_f1_sec),
            "macro_f1": float(macro_f1_sec),
            "hamming_loss": float(h_loss_sec),
            "jaccard_samples": float(jaccard_sec)
        },
        "punishment": {
            "accuracy": float(acc_pun),
            "macro_f1": float(macro_f1_pun)
        }
    }

def audit_fairness_by_group(
    predictions: List[Dict[str, Any]], 
    group_key: str = "court"
) -> Dict[str, Dict[str, float]]:
    """
    Audits model performance disparity across courts, jurisdictions, or case categories.
    """
    groups = {}
    for item in predictions:
        g = item.get(group_key, "Unknown")
        if g not in groups:
            groups[g] = {"y_true": [], "y_pred": []}
        groups[g]["y_true"].append(item["y_true_outcome"])
        groups[g]["y_pred"].append(item["y_pred_outcome"])
        
    disparities = {}
    for g, data in groups.items():
        if len(data["y_true"]) >= 5: # minimum sample size
            acc = accuracy_score(data["y_true"], data["y_pred"])
            f1 = f1_score(data["y_true"], data["y_pred"], average="macro", zero_division=0)
            disparities[g] = {
                "sample_count": len(data["y_true"]),
                "accuracy": float(acc),
                "macro_f1": float(f1)
            }
            
    return disparities
