import re
import torch
from typing import List, Tuple, Dict, Any

def split_into_sentences(text: str) -> List[str]:
    """
    Splits legal text into individual sentences, respecting common legal abbreviations
    such as Sec., v., No., Ltd., etc.
    """
    # Replace common legal dots temporarily
    text_clean = re.sub(r'\b(Sec|s|v|vs|No|Ltd|Pvt|Co|Cr|App|paras?)\.', r'\1_DOT_', text, flags=re.I)
    raw_sentences = re.split(r'[.!?]+\s+', text_clean)
    sentences = [s.replace('_DOT_', '.').strip() for s in raw_sentences if len(s.strip()) > 15]
    return sentences

class SentenceExplainer:
    """
    Extracts key explanatory sentences driving model predictions using
    sentence-level occlusion (confidence drop upon removal).
    Fast, model-agnostic, and intuitive for judicial rationales.
    """
    def __init__(self, model, dataset_helper):
        self.model = model
        self.dataset_helper = dataset_helper
        
    def explain_case(self, facts: str, top_k: int = 3) -> List[Dict[str, Any]]:
        sentences = split_into_sentences(facts)
        if len(sentences) <= 1:
            return [{"sentence": facts, "importance_score": 1.0, "rank": 1}]
            
        self.model.eval()
        device = next(self.model.parameters()).device
        
        # 1. Base prediction
        base_inputs = self.dataset_helper._chunk_text(facts)
        input_ids = base_inputs["input_ids"].unsqueeze(0).to(device)
        attention_mask = base_inputs["attention_mask"].unsqueeze(0).to(device)
        
        with torch.no_grad():
            out_logits, _, _, _ = self.model(input_ids, attention_mask)
            base_prob = torch.softmax(out_logits, dim=-1)[0]
            pred_class = torch.argmax(base_prob).item()
            base_conf = base_prob[pred_class].item()
            
        sentence_scores = []
        
        # 2. Leave-one-out occlusion for each sentence (or batch of sentences)
        for i, sent in enumerate(sentences):
            occluded_facts = " ".join([s for j, s in enumerate(sentences) if j != i])
            occ_inputs = self.dataset_helper._chunk_text(occluded_facts)
            occ_ids = occ_inputs["input_ids"].unsqueeze(0).to(device)
            occ_mask = occ_inputs["attention_mask"].unsqueeze(0).to(device)
            
            with torch.no_grad():
                occ_logits, _, _, _ = self.model(occ_ids, occ_mask)
                occ_prob = torch.softmax(occ_logits, dim=-1)[0]
                occ_conf = occ_prob[pred_class].item()
                
            drop = base_conf - occ_conf
            sentence_scores.append({
                "sentence": sent,
                "importance_score": float(drop),
                "sentence_idx": i
            })
            
        # Rank by confidence drop (highest drop = most critical rationale)
        sentence_scores.sort(key=lambda x: x["importance_score"], reverse=True)
        top_sentences = sentence_scores[:top_k]
        
        for rank, item in enumerate(top_sentences, 1):
            item["rank"] = rank
            
        return top_sentences
