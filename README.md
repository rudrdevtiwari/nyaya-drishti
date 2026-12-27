# Nyaya Drishti: Multi-Task Legal Judgment Prediction & Precedent Retrieval for Indian Courts

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.0+-ee4c2c.svg)](https://pytorch.org/)
[![Transformers](https://img.shields.io/badge/%F0%9F%A4%97%20Transformers-4.35+-yellow.svg)](https://huggingface.co/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**Nyaya Drishti** (*Nyaya* = Justice / Legal Logic, *Drishti* = Vision / Insight) is an end-to-end Multi-Task Natural Language Processing system for Indian criminal court jurisprudence using **InLegalBERT**, hierarchical document chunking, explainable rationale extraction, and precedent retrieval.

---

## 🎯 What It Does
Given the factual statement of an Indian criminal case, this system simultaneously outputs:
1. **Outcome:** Binary verdict prediction (Appeal Allowed / Dismissed).
2. **Applicable Sections:** Multi-label classification across top Indian Penal Code (IPC) sections (e.g., IPC 302, 307, 420).
3. **Punishment Bucket:** 4-class ordinal severity bucket (`None/Fine`, `< 3 years`, `3-10 years`, `Life/Death`).
4. **Explainability:** Sentence-level rationale indicating the key facts driving predictions.
5. **Precedent Retrieval:** Top-3 semantically similar historical Supreme Court cases (Lexical BM25 & Dense Cosine).

---

## 🏗️ Architecture

```
                  Input Case Facts (1,000 - 5,000 words)
                                   │
                                   ▼
                   [Label Leakage Removal Pipeline]
         (Strips concluding operative orders, orders & dispositions)
                                   │
                                   ▼
             [Hierarchical Chunking (512 tokens, stride 256)]
              ┌────────────────────┬────────────────────┐
              ▼                    ▼                    ▼
        Chunk 1 (512)        Chunk 2 (512)        Chunk 3 (512)
              │                    │                    │
              ▼                    ▼                    ▼
        [InLegalBERT]        [InLegalBERT]        [InLegalBERT]
              │                    │                    │
              ▼                    ▼                    ▼
         Chunk Repr 1         Chunk Repr 2         Chunk Repr 3
              └────────────────────┬────────────────────┘
                                   ▼
                  [Active Chunk Mean-Pooling] (768-d)
                                   │
            ┌──────────────────────┼──────────────────────┐
            ▼                      ▼                      ▼
        [Head 1]                [Head 2]               [Head 3]
     Binary Outcome         Multi-label IPC        Punishment Bucket
   (Cross-Entropy Loss)     (BCEWithLogits)       (Cross-Entropy Loss)
```

---

## 📁 Repository Structure

```
├── data/
│   ├── sample_cases.json       # Sample test corpus for retrieval & quick verification
│   ├── raw/                    # Raw ILDC / LegalEval datasets (.gitkeep)
│   └── processed/              # Cleaned train/val/test splits (.gitkeep)
│
├── src/
│   ├── __init__.py
│   ├── config.py               # Constants, hyperparams & IPC mapping
│   ├── prepare_data.py         # Automated Hugging Face IL-TUR / ILDC dataset builder
│   ├── extractors.py           # ILDC OCR cleaner, multi-IPC regex & leakage removal
│   ├── dataset.py              # PyTorch Dataset with sliding-window chunking
│   ├── model.py                # MultiTaskInLegalBERT architecture & joint loss
│   ├── inference.py            # Unified neural MultiTaskInLegalBERT + hybrid fallback engine
│   ├── retrieval.py            # Precedent search (Hybrid Dense Cosine + BM25)
│   ├── explainability.py       # Batched leave-one-out sentence rationale ranking
│   ├── evaluate.py             # Accuracy, Macro-F1, Micro-F1, Hamming loss & fairness audit
│   └── train.py                # Colab T4-ready FP16 mixed-precision training loop
│
├── frontend/                   # React + Vite + Tailwind web interface
├── notebooks/                  # Google Colab T4 GPU end-to-end training notebook
├── api.py                      # FastAPI backend + React frontend server (Port 8000)
├── app.py                      # Alternative Gradio demo interface (Port 7860)
├── requirements.txt            # Python dependencies
└── README.md
```

---

## 🚀 Quickstart

### 1. Installation
```bash
git clone https://github.com/rudrdevtiwari/nyaya-drishti.git
cd nyaya-drishti
pip install -r requirements.txt
```

### 2. Build Real Supreme Court Dataset Splits (`train.json`, `val.json`, `test.json`)
```bash
# Official IL-TUR CJPE No-Leak criminal subset (~2,500+ cases):
python -m src.prepare_data --source iltur --max-train 2500 --max-val 500 --max-test 500 --max-precedents 600

# Or full-scale ILDC 35k corpus:
python -m src.prepare_data --source ildc35k --max-train 15000 --max-val 2000 --max-test 2000 --max-precedents 2000
```

### 3. Fine-Tune Multi-Task InLegalBERT (Recommended: Google Colab T4 GPU)
Open `notebooks/01_NyayaDrishti_Colab_Training.ipynb` in Google Colab (T4 GPU) or run:
```bash
python -m src.train --train data/processed/train.json --val data/processed/val.json --test data/processed/test.json --epochs 4
```
Place the trained `best_multitask_model.pt` into `checkpoints/` — the live server hot-loads it automatically!

### 4. Launch the Web Application
```bash
python api.py
```
Open `http://localhost:8000` in your browser.

---

## 🧪 Research Questions
* **RQ1 (Multi-Task Synergy):** Does joint representation learning across court outcome, penal code section assignment, and punishment severity outperform independent single-task fine-tuning?
* **RQ2 (Label Leakage Mitigation):** How much does model performance degrade when argumentative rhetoric and the final operative disposition are strictly excised compared to uncleaned texts?
* **RQ3 (Long-Document Chunking):** Does hierarchical chunk-pooling over 512-token InLegalBERT representations retain sufficient legal context compared to standard head-only truncation?
* **RQ4 (Precedent Retrieval):** How does BM25 compare against domain-adapted dense legal embeddings for precedent case matching on Indian Supreme Court judgments?

---

## ⚖️ Ethical Notice & Limitations
This repository is developed strictly for **academic and natural language processing research purposes**. 
* It is **not** legal advice and must not be used as an automated decision-maker in active judicial proceedings or legal representation.
* Machine learning models trained on historical jurisprudence can inherit and reflect existing socio-legal disparities.

---

## 📜 License
MIT License. Created by [Rudr Dev Tiwari](https://github.com/rudrdevtiwari).
