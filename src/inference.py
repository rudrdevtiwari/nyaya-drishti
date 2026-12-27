import os
import json
import logging
from typing import List, Dict, Any, Optional
import numpy as np
import torch

from src.config import (
    DEFAULT_MODEL_NAME,
    CHECKPOINTS_DIR,
    DATA_DIR,
    PROCESSED_DATA_DIR,
    OUTCOME_LABELS,
    PUNISHMENT_BUCKETS,
    TOP_IPC_SECTIONS,
    IDX_TO_IPC
)
from src.extractors import (
    extract_formal_ipc_sections,
    extract_ipc_sections,
    extract_punishment_bucket,
    remove_label_leakage,
    analyze_evidentiary_merits
)
from src.retrieval import PrecedentRetriever
from src.explainability import split_into_sentences, SentenceExplainer

logger = logging.getLogger(__name__)

IPC_SECTION_TITLES: Dict[str, str] = {
    "302": "Murder",
    "304": "Culpable Homicide Not Amounting to Murder",
    "304B": "Dowry Death",
    "307": "Attempt to Murder",
    "323": "Voluntarily Causing Hurt",
    "324": "Causing Hurt by Dangerous Weapons",
    "325": "Causing Grievous Hurt",
    "376": "Rape",
    "392": "Robbery",
    "395": "Dacoity",
    "406": "Criminal Breach of Trust",
    "420": "Cheating and Dishonestly Inducing Property",
    "498A": "Husband/Relative Subjecting Woman to Cruelty",
    "504": "Intentional Insult to Provoke Breach of Peace",
    "506": "Criminal Intimidation",
    "34": "Acts Done by Several Persons in Furtherance of Common Intention"
}


def infer_matter_type(text: str) -> str:
    lower = text.lower()
    if any(k in lower for k in ["anticipatory bail", "grant of bail", "regular bail", "enlarge on bail", "bail application", "section 438", "section 439", "release on bail"]):
        return "Bail Application (Sec. 439 / 438 CrPC)"
    if any(k in lower for k in ["quash", "quashing", "section 482", "abuse of process", "inherent powers", "revision petition", "section 397", "compromise", "settlement"]):
        return "Criminal Revision / Quashing (Sec. 482 CrPC)"
    if any(k in lower for k in ["special leave", "slp", "article 136"]):
        return "Special Leave Petition (Crl.) [SLP]"
    if any(k in lower for k in ["writ petition", "habeas corpus", "article 226", "article 32"]):
        return "Writ Petition (Criminal) [WP (Crl)]"
    return "Criminal Appeal (Cr.A.)"


class NyayaDrishtiEngine:
    """
    Unified Judicial Inference Engine:
    - Automatically loads PyTorch MultiTaskInLegalBERT weights from checkpoints/best_multitask_model.pt when available,
      executing true hierarchical chunk-pooled neural predictions, batched neural leave-one-out sentence occlusion,
      and hybrid Dense InLegalBERT Cosine + BM25 precedent retrieval.
    - Gracefully falls back to the semantic & evidentiary legal reasoning pipeline when no fine-tuned checkpoint is present.
    """
    def __init__(self):
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.checkpoint_path = os.path.join(CHECKPOINTS_DIR, "best_multitask_model.pt")
        self.metrics_path = os.path.join(CHECKPOINTS_DIR, "training_metrics.json")
        self.embeddings_cache_path = os.path.join(CHECKPOINTS_DIR, "precedent_embeddings.npy")

        self.model = None
        self.tokenizer = None
        self.dataset_helper = None
        self.explainer: Optional[SentenceExplainer] = None
        self.checkpoint_loaded = False
        self.checkpoint_mtime: Optional[float] = None
        self.loaded_model_name = DEFAULT_MODEL_NAME
        self.checkpoint_meta: Dict[str, Any] = {}

        self.precedent_corpus: List[Dict[str, Any]] = []
        self.corpus_source: str = "none"
        self.retriever: Optional[PrecedentRetriever] = None

        self.reload_corpus()
        self.try_load_checkpoint()

    def reload_corpus(self):
        processed_corpus = os.path.join(PROCESSED_DATA_DIR, "precedent_corpus.json")
        sample_corpus = os.path.join(DATA_DIR, "sample_cases.json")

        if os.path.exists(processed_corpus):
            with open(processed_corpus, "r", encoding="utf-8") as f:
                self.precedent_corpus = json.load(f)
            self.corpus_source = "processed_supreme_court_corpus"
        elif os.path.exists(sample_corpus):
            with open(sample_corpus, "r", encoding="utf-8") as f:
                self.precedent_corpus = json.load(f)
            self.corpus_source = "sample_cases"
        else:
            self.precedent_corpus = []
            self.corpus_source = "empty"

        self.retriever = PrecedentRetriever(self.precedent_corpus) if self.precedent_corpus else None

    def try_load_checkpoint(self) -> bool:
        if not os.path.exists(self.checkpoint_path):
            self.checkpoint_loaded = False
            self.model = None
            return False

        mtime = os.path.getmtime(self.checkpoint_path)
        if self.checkpoint_loaded and self.checkpoint_mtime == mtime:
            return True

        try:
            from transformers import AutoTokenizer
            from src.dataset import LegalJudgmentDataset
            from src.model import MultiTaskInLegalBERT

            logger.info(f"Loading fine-tuned MultiTaskInLegalBERT checkpoint from {self.checkpoint_path}...")
            ckpt = torch.load(self.checkpoint_path, map_location=self.device, weights_only=False)

            if isinstance(ckpt, dict) and "model_state_dict" in ckpt:
                state_dict = ckpt["model_state_dict"]
                model_name = ckpt.get("model_name", DEFAULT_MODEL_NAME)
                self.checkpoint_meta = {
                    k: v for k, v in ckpt.items() if k != "model_state_dict"
                }
            else:
                state_dict = ckpt
                model_name = DEFAULT_MODEL_NAME
                self.checkpoint_meta = {}

            self.tokenizer = AutoTokenizer.from_pretrained(model_name)
            self.model = MultiTaskInLegalBERT(pretrained_model_name=model_name).to(self.device)
            self.model.load_state_dict(state_dict)
            self.model.eval()

            self.dataset_helper = LegalJudgmentDataset([], tokenizer_name=model_name, tokenizer=self.tokenizer)
            self.explainer = SentenceExplainer(self.model, self.dataset_helper, batch_size=8, max_candidates=14)
            self.loaded_model_name = model_name
            self.checkpoint_loaded = True
            self.checkpoint_mtime = mtime

            self._ensure_dense_precedent_embeddings()
            logger.info(f"MultiTaskInLegalBERT loaded successfully on {self.device} ({model_name}).")
            return True
        except Exception as exc:
            logger.error(f"Failed to load checkpoint {self.checkpoint_path}: {exc}")
            self.checkpoint_loaded = False
            self.model = None
            return False

    def _ensure_dense_precedent_embeddings(self):
        if not self.checkpoint_loaded or not self.retriever or not self.precedent_corpus:
            return

        n_docs = len(self.precedent_corpus)
        if os.path.exists(self.embeddings_cache_path):
            try:
                cached = np.load(self.embeddings_cache_path)
                cache_mtime = os.path.getmtime(self.embeddings_cache_path)
                if cached.shape[0] == n_docs and cache_mtime >= (self.checkpoint_mtime or 0):
                    self.retriever.set_dense_embeddings(cached)
                    return
            except Exception:
                pass

        # Encode precedent corpus in mini-batches
        all_embs = []
        batch_size = 16
        self.model.eval()
        with torch.no_grad():
            for start in range(0, n_docs, batch_size):
                batch_docs = self.precedent_corpus[start:start + batch_size]
                id_list, mask_list = [], []
                for doc in batch_docs:
                    enc = self.dataset_helper._chunk_text(doc.get("facts", ""))
                    id_list.append(enc["input_ids"])
                    mask_list.append(enc["attention_mask"])
                b_ids = torch.stack(id_list).to(self.device)
                b_mask = torch.stack(mask_list).to(self.device)
                _, _, _, doc_embs = self.model(b_ids, b_mask)
                all_embs.append(doc_embs.cpu().numpy())

        embeddings = np.concatenate(all_embs, axis=0)
        os.makedirs(CHECKPOINTS_DIR, exist_ok=True)
        np.save(self.embeddings_cache_path, embeddings)
        self.retriever.set_dense_embeddings(embeddings)

    def get_health(self) -> Dict[str, Any]:
        # Hot-detect newly added checkpoint or processed corpus without needing a server restart
        processed_corpus = os.path.join(PROCESSED_DATA_DIR, "precedent_corpus.json")
        if self.corpus_source != "processed_supreme_court_corpus" and os.path.exists(processed_corpus):
            self.reload_corpus()
        self.try_load_checkpoint()

        training_metrics = None
        if os.path.exists(self.metrics_path):
            try:
                with open(self.metrics_path, "r", encoding="utf-8") as f:
                    training_metrics = json.load(f)
            except Exception:
                training_metrics = None

        return {
            "status": "online",
            "system": "Nyaya Drishti",
            "model_architecture": f"{self.loaded_model_name} (Hierarchical Chunking)",
            "inference_mode": "neural_multitask" if self.checkpoint_loaded else "semantic_fallback",
            "checkpoint_loaded": self.checkpoint_loaded,
            "device": str(self.device),
            "precedent_corpus_size": len(self.precedent_corpus),
            "precedent_corpus_source": self.corpus_source,
            "checkpoint_metadata": self.checkpoint_meta if self.checkpoint_loaded else None,
            "training_summary": {
                "best_composite_f1": training_metrics.get("best_composite_f1"),
                "train_samples": training_metrics.get("train_samples"),
                "val_samples": training_metrics.get("val_samples"),
                "epochs_completed": training_metrics.get("epochs_completed")
            } if training_metrics else None
        }

    def _build_conclusion_for_neural(
        self,
        cleaned_facts: str,
        sections: List[str],
        neural_outcome_code: int,
        neural_conf: float
    ) -> str:
        merits = analyze_evidentiary_merits(cleaned_facts, sections)
        if merits["outcome_code"] == neural_outcome_code:
            return merits["conclusion"]
        if neural_outcome_code == 1:
            return (
                f"Appeal Allowed (Neural Confidence {neural_conf * 100:.1f}%): "
                "Multi-task InLegalBERT representation identifies material evidentiary or statutory infirmities "
                "warranting setting aside the impugned order."
            )
        return (
            f"Conviction / Order Upheld (Neural Confidence {neural_conf * 100:.1f}%): "
            "Multi-task InLegalBERT representation finds prosecution facts and statutory elements consistent "
            "with dismissal of the appeal."
        )

    def _retrieve_precedents(
        self,
        cleaned_facts: str,
        doc_embedding: Optional[np.ndarray],
        top_k: int = 3
    ) -> List[Dict[str, Any]]:
        if not self.retriever or not self.precedent_corpus:
            return []

        bm25_hits = self.retriever.retrieve_bm25(cleaned_facts, top_k=min(len(self.precedent_corpus), max(top_k * 4, 12)))

        if doc_embedding is not None and self.retriever.embeddings is not None:
            dense_hits = self.retriever.retrieve_dense(doc_embedding, top_k=min(len(self.precedent_corpus), max(top_k * 4, 12)))
            max_bm25 = max((h["score"] for h in bm25_hits), default=1.0) or 1.0
            fused: Dict[str, Dict[str, Any]] = {}

            for h in dense_hits:
                cid = h["id"]
                cos_norm = max(0.0, float(h["score"]))
                fused[cid] = {"doc": h, "dense": cos_norm, "bm25": 0.0}

            for h in bm25_hits:
                cid = h["id"]
                b_norm = max(0.0, float(h["score"]) / max_bm25)
                if cid in fused:
                    fused[cid]["bm25"] = b_norm
                else:
                    fused[cid] = {"doc": h, "dense": 0.0, "bm25": b_norm}

            ranked = sorted(
                fused.values(),
                key=lambda x: 0.65 * x["dense"] + 0.35 * x["bm25"],
                reverse=True
            )[:top_k]

            matches = []
            for item in ranked:
                doc = dict(item["doc"])
                hybrid_score = (0.65 * item["dense"] + 0.35 * item["bm25"]) * 100.0
                doc["score"] = round(hybrid_score, 2)
                matches.append(doc)
        else:
            matches = bm25_hits[:top_k]

        formatted = []
        for m in matches:
            facts_str = m.get("facts", "")
            snippet = facts_str[:185].rsplit(" ", 1)[0] + "..." if len(facts_str) > 185 else facts_str
            formatted.append({
                "id": m.get("id", "SC_CASE"),
                "title": m.get("case_title", m.get("id", "State v. Accused")),
                "court": m.get("court", "Supreme Court of India"),
                "score": round(float(m.get("score", 0.0)), 2),
                "sections": [s if str(s).startswith("IPC") else f"IPC {s}" for s in m.get("sections", [])],
                "facts_snippet": snippet,
                "year": m.get("year", 2018),
                "outcome": m.get("outcome", 0)
            })
        return formatted

    def predict(self, case_text: str, top_k_retrieval: int = 3) -> Dict[str, Any]:
        processed_corpus = os.path.join(PROCESSED_DATA_DIR, "precedent_corpus.json")
        if self.corpus_source != "processed_supreme_court_corpus" and os.path.exists(processed_corpus):
            self.reload_corpus()
        self.try_load_checkpoint()

        cleaned = remove_label_leakage(case_text)
        if not cleaned:
            cleaned = case_text.strip()

        if self.checkpoint_loaded and self.model is not None and self.dataset_helper is not None:
            # --- PATH A: Real PyTorch MultiTaskInLegalBERT Neural Inference ---
            enc = self.dataset_helper._chunk_text(cleaned)
            input_ids = enc["input_ids"].unsqueeze(0).to(self.device)
            attention_mask = enc["attention_mask"].unsqueeze(0).to(self.device)

            self.model.eval()
            with torch.no_grad():
                out_logits, sec_logits, pun_logits, doc_emb = self.model(input_ids, attention_mask)
                out_probs = torch.softmax(out_logits, dim=-1)[0].cpu().numpy()
                sec_probs = torch.sigmoid(sec_logits)[0].cpu().numpy()
                pun_probs = torch.softmax(pun_logits, dim=-1)[0].cpu().numpy()
                doc_vec = doc_emb[0].cpu().numpy()

            outcome_code = int(np.argmax(out_probs))
            outcome_label = OUTCOME_LABELS[outcome_code]
            outcome_confidence = round(float(out_probs[outcome_code]), 4)

            # Multi-label IPC predictions (threshold 0.50, fallback to top-2 logits + explicit statutory citations, capped at top 4)
            explicit_secs = set(extract_formal_ipc_sections(cleaned, include_common_intention=True))
            selected_indices = [i for i, p in enumerate(sec_probs) if p >= 0.50]
            if not selected_indices:
                selected_indices = list(np.argsort(sec_probs)[::-1][:2])

            sec_score_map: Dict[str, float] = {}
            for idx in selected_indices:
                code = IDX_TO_IPC[int(idx)]
                sec_score_map[code] = round(float(sec_probs[int(idx)]), 2)

            for exp_code in explicit_secs:
                if exp_code not in sec_score_map:
                    sec_score_map[exp_code] = 0.94
                else:
                    sec_score_map[exp_code] = max(sec_score_map[exp_code], 0.90)

            sorted_secs = sorted(sec_score_map.items(), key=lambda x: x[1], reverse=True)[:4]
            raw_section_codes = [c for c, _ in sorted_secs]
            sections_list = [
                {
                    "code": f"IPC {code}",
                    "title": IPC_SECTION_TITLES.get(code, "Indian Penal Code Violation"),
                    "confidence": conf
                }
                for code, conf in sorted_secs
            ]

            bucket_id = int(np.argmax(pun_probs))
            punishment_text = PUNISHMENT_BUCKETS.get(bucket_id, "None / Fine Only / Acquittal")
            severity = bucket_id + 1

            conclusion_text = self._build_conclusion_for_neural(
                cleaned, raw_section_codes, outcome_code, outcome_confidence
            )

            raw_rationales = self.explainer.explain_case(cleaned, top_k=3) if self.explainer else []
            rationales = [
                {
                    "rank": r["rank"],
                    "sentence": r["sentence"],
                    "importance_score": round(float(r["importance_score"]), 2)
                }
                for r in raw_rationales
            ]
            similar_cases = self._retrieve_precedents(cleaned, doc_vec, top_k=top_k_retrieval)
            inference_mode = "neural_multitask"
        else:
            # --- PATH B: Semantic & Evidentiary Legal Reasoning Fallback ---
            raw_sections = extract_ipc_sections(cleaned)
            merits = analyze_evidentiary_merits(cleaned, raw_sections)
            outcome_code = merits["outcome_code"]
            outcome_label = merits["outcome_label"]
            outcome_confidence = merits["outcome_confidence"]
            conclusion_text = merits["conclusion"]

            sections_list = [
                {
                    "code": f"IPC {s}",
                    "title": IPC_SECTION_TITLES.get(s, "Indian Penal Code Violation"),
                    "confidence": round(0.85 + (0.10 * (1 / (i + 1))), 2)
                }
                for i, s in enumerate(raw_sections)
            ]

            bucket_id = merits["punishment_bucket"]
            formal_bucket = extract_punishment_bucket(case_text)
            if formal_bucket > 0 and outcome_code == 0:
                bucket_id = formal_bucket

            punishment_text = PUNISHMENT_BUCKETS.get(bucket_id, "None / Fine Only / Acquittal")
            severity = bucket_id + 1

            sentences = split_into_sentences(cleaned)
            rationales = []
            if sentences:
                def evidentiary_salience(s: str) -> int:
                    s_low = s.lower()
                    weight = 0
                    if any(w in s_low for w in ["kill", "murder", "attack", "assault", "wound", "knife", "rod", "gun", "cheat", "fraud", "money", "rape", "threat", "dowry", "died"]):
                        weight += 4
                    if any(w in s_low for w in ["witness", "saw", "identified", "testified", "recovered", "seized", "post-mortem", "doctor", "blood"]):
                        weight += 4
                    if any(w in s_low for w in ["hostile", "contradict", "doubt", "compromise", "delay", "alibi", "innocent", "false", "dispute"]):
                        weight += 5
                    return weight

                ranked_sentences = sorted(sentences, key=evidentiary_salience, reverse=True)
                top_sentences = ranked_sentences[:3] if len(ranked_sentences) >= 3 else sentences[:3]
                for idx, sent in enumerate(top_sentences):
                    rationales.append({
                        "rank": idx + 1,
                        "sentence": sent,
                        "importance_score": round(0.89 - (idx * 0.14), 2)
                    })
            else:
                rationales.append({"rank": 1, "sentence": cleaned, "importance_score": 0.90})

            similar_cases = self._retrieve_precedents(cleaned, None, top_k=top_k_retrieval)
            inference_mode = "semantic_fallback"

        return {
            "outcome": outcome_label,
            "outcome_code": outcome_code,
            "outcome_confidence": outcome_confidence,
            "conclusion_rationale": conclusion_text,
            "cleaned_facts": cleaned,
            "sections": sections_list,
            "punishment_bucket_id": bucket_id,
            "punishment_label": punishment_text,
            "severity_level": severity,
            "rationales": rationales,
            "similar_cases": similar_cases,
            "inferred_matter_type": infer_matter_type(case_text),
            "inference_mode": inference_mode
        }
