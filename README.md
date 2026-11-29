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
│   ├── extractors.py           # IPC & punishment regex, leakage removal
│   ├── dataset.py              # PyTorch Dataset with sliding-window chunking
│   ├── model.py                # MultiTaskInLegalBERT architecture & joint loss
│   ├── retrieval.py            # Precedent search (BM25 + Dense Cosine)
│   ├── explainability.py       # Leave-one-out sentence rationale ranking
│   ├── evaluate.py             # Accuracy, Macro-F1, Micro-F1, Hamming loss & fairness audit
│   └── train.py                # Colab T4-ready mixed precision training loop
│
├── app.py                      # Interactive Gradio web application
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

### 2. Run the Interactive Web Demo
```bash
python app.py
```
Open `http://localhost:7860` in your web browser.

### 3. Run Multi-Task Training
```bash
python -m src.train --train data/sample_cases.json --val data/sample_cases.json
```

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
