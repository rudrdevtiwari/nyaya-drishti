import re
import torch
from typing import List, Dict, Any


def split_into_sentences(text: str) -> List[str]:
    """
    Splits legal text into individual sentences, respecting common legal abbreviations
    such as Sec., v., No., Ltd., Cr.P.C., I.P.C., etc.
    """
    text_clean = re.sub(
        r'\b(Sec|Secs|s|v|vs|No|Nos|Ltd|Pvt|Co|Cr|Crl|App|paras?|Dr|Mr|Mrs|Ms|Shri|Smt|Hon|Rs)\.',
        r'\1_DOT_',
        text,
        flags=re.I
    )
    raw_sentences = re.split(r'[.!?]+\s+|\n+', text_clean)
    sentences = [s.replace('_DOT_', '.').strip() for s in raw_sentences if len(s.strip()) > 15]
    return sentences


class SentenceExplainer:
    """
    Extracts key explanatory sentences driving model predictions using
    batched sentence-level occlusion (confidence drop upon removal).
    Fast, batched across GPU/CPU, and faithful to neural logits.
    """
    def __init__(self, model, dataset_helper, batch_size: int = 8, max_candidates: int = 16):
        self.model = model
        self.dataset_helper = dataset_helper
        self.batch_size = batch_size
        self.max_candidates = max_candidates

    def explain_case(self, facts: str, top_k: int = 3) -> List[Dict[str, Any]]:
        sentences = split_into_sentences(facts)
        if not sentences:
            return [{"sentence": facts.strip(), "importance_score": 1.0, "rank": 1}]
        if len(sentences) == 1:
            return [{"sentence": sentences[0], "importance_score": 0.90, "rank": 1}]

        self.model.eval()
        device = next(self.model.parameters()).device

        # 1. Base prediction
        base_inputs = self.dataset_helper._chunk_text(facts)
        input_ids = base_inputs["input_ids"].unsqueeze(0).to(device)
        attention_mask = base_inputs["attention_mask"].unsqueeze(0).to(device)

        with torch.no_grad():
            out_logits, _, _, _ = self.model(input_ids, attention_mask)
            base_prob = torch.softmax(out_logits, dim=-1)[0]
            pred_class = int(torch.argmax(base_prob).item())
            base_conf = float(base_prob[pred_class].item())

        # Select up to max_candidates substantive sentences across the document
        if len(sentences) <= self.max_candidates:
            candidate_indices = list(range(len(sentences)))
        else:
            step = len(sentences) / self.max_candidates
            candidate_indices = sorted(list({min(int(i * step), len(sentences) - 1) for i in range(self.max_candidates)}))

        occ_id_tensors = []
        occ_mask_tensors = []
        for idx in candidate_indices:
            occluded_facts = " ".join([s for j, s in enumerate(sentences) if j != idx])
            occ_inputs = self.dataset_helper._chunk_text(occluded_facts)
            occ_id_tensors.append(occ_inputs["input_ids"])
            occ_mask_tensors.append(occ_inputs["attention_mask"])

        # 2. Batched leave-one-out forward passes
        occ_confs: List[float] = []
        with torch.no_grad():
            for start in range(0, len(occ_id_tensors), self.batch_size):
                end = start + self.batch_size
                b_ids = torch.stack(occ_id_tensors[start:end]).to(device)
                b_mask = torch.stack(occ_mask_tensors[start:end]).to(device)
                occ_logits, _, _, _ = self.model(b_ids, b_mask)
                occ_probs = torch.softmax(occ_logits, dim=-1)[:, pred_class]
                occ_confs.extend(occ_probs.cpu().tolist())

        sentence_scores = []
        for idx, occ_conf in zip(candidate_indices, occ_confs):
            drop = max(0.01, base_conf - float(occ_conf))
            sentence_scores.append({
                "sentence": sentences[idx],
                "importance_score": round(drop, 4),
                "sentence_idx": idx
            })

        sentence_scores.sort(key=lambda x: x["importance_score"], reverse=True)
        top_sentences = sentence_scores[:top_k]

        for rank, item in enumerate(top_sentences, 1):
            item["rank"] = rank

        return top_sentences
