import os
import re
import json
import random
import argparse
from typing import List, Dict, Any, Optional

from src.config import PROCESSED_DATA_DIR, DATA_DIR, TOP_IPC_SECTIONS
from src.extractors import (
    clean_ildc_text,
    extract_formal_ipc_sections,
    extract_ipc_sections,
    extract_punishment_bucket,
    remove_label_leakage
)

CRIMINAL_DOMAIN_RE = re.compile(
    r'\b(?:Indian\s+Penal\s+Code|I\.?P\.?C\.?|Cr\.?P\.?C\.?|Code\s+of\s+Criminal\s+Procedure|'
    r'Criminal\s+Appeal|Crl\.?\s*A\.?|Sessions\s+(?:Court|Judge)|First\s+Information\s+Report|'
    r'F\.?I\.?R\.?|prosecution\s+(?:case|witness)|PW-\d+|post-?mortem|accused\s+persons?|'
    r'convicted\s+under|charge-?sheet)\b',
    re.IGNORECASE
)

CASE_TITLE_RE = re.compile(
    r'\b([A-Z][A-Za-z.& ]{2,35}\s+(?:vs?\.?|versus)\s+(?:State\s+of\s+[A-Za-z ]{3,25}|[A-Z][A-Za-z.& ]{2,35}))\b'
)
APPEAL_NO_RE = re.compile(
    r'\b(Criminal\s+Appeal\s+Nos?\.?\s*\d+(?:\s*[-/]\s*\d+)?\s+of\s+(?:19|20)\d{2})\b',
    re.IGNORECASE
)


def _infer_year(case_id: str, text: str) -> int:
    m_id = re.match(r'^((?:19|20)\d{2})[_\-]', str(case_id))
    if m_id:
        return int(m_id.group(1))
    years = [int(y) for y in re.findall(r'\b((?:19[5-9]\d|20[0-2]\d))\b', text[:1500])]
    return max(years) if years else 2018


def _infer_case_title(case_id: str, text: str, sections: List[str], year: int) -> str:
    m_party = CASE_TITLE_RE.search(text[:2500])
    if m_party:
        title = re.sub(r'\s+', ' ', m_party.group(1)).strip(" .,;-")
        if 10 <= len(title) <= 85:
            return title

    m_app = APPEAL_NO_RE.search(text[:2000])
    if m_app:
        return re.sub(r'\s+', ' ', m_app.group(1)).strip()

    sec_tag = f"IPC {sections[0]}" if sections else "Criminal Jurisdiction"
    return f"Supreme Court Cr.A. [{case_id}] ({sec_tag}, {year})"


def _derive_punishment_bucket(full_text: str, sections: List[str], outcome: int) -> int:
    bucket = extract_punishment_bucket(full_text)
    if bucket > 0:
        return bucket
    if outcome == 1:
        # Appeal allowed / conviction set aside or relief granted
        if re.search(r'\b(?:acquitted|set\s+aside|quashed|discharged)\b', full_text, re.I):
            return 0
    # Align unlabeled convictions with statutory IPC punishment gravity
    if any(s in sections for s in ["302", "304B", "376", "395"]):
        return 3 if outcome == 0 else 0
    if any(s in sections for s in ["304", "307", "325", "392", "420", "498A"]):
        return 2 if outcome == 0 else 1
    if any(s in sections for s in ["324", "406", "506"]):
        return 1
    return 0 if outcome == 1 else 1


def _process_raw_record(
    case_id: str,
    raw_text: str,
    label: int,
    criminal_only: bool = True,
    max_chars: int = 10000
) -> Optional[Dict[str, Any]]:
    if not raw_text or len(raw_text.strip()) < 200:
        return None

    cleaned_full = clean_ildc_text(raw_text)
    formal_secs = extract_formal_ipc_sections(cleaned_full, include_common_intention=False)

    if criminal_only and not formal_secs and not CRIMINAL_DOMAIN_RE.search(cleaned_full):
        return None

    sections = formal_secs if formal_secs else [
        s for s in extract_ipc_sections(cleaned_full) if s in TOP_IPC_SECTIONS
    ]
    if not sections:
        return None

    outcome = int(label)
    if outcome not in (0, 1):
        return None

    punishment_bucket = _derive_punishment_bucket(cleaned_full, sections, outcome)
    facts_no_leak = remove_label_leakage(cleaned_full)
    if len(facts_no_leak) < 150:
        return None

    if len(facts_no_leak) > max_chars:
        facts_no_leak = facts_no_leak[:max_chars].rsplit(" ", 1)[0]

    year = _infer_year(case_id, cleaned_full)
    title = _infer_case_title(case_id, cleaned_full, sections, year)

    return {
        "id": f"SC_{case_id}",
        "court": "Supreme Court of India",
        "case_title": title,
        "facts": facts_no_leak,
        "outcome": outcome,
        "sections": sections,
        "punishment_bucket": punishment_bucket,
        "year": year
    }


def _iter_hf_parquet_rows(repo_id: str, split_name: str):
    """
    Fetches pre-converted Parquet shard URLs from Hugging Face's datasets-server CDN
    and reads only ['id', 'text', 'label'] directly via pyarrow/pandas (10x faster than
    unauthenticated Hub streaming, zero HF_TOKEN throttling).
    """
    import io
    import urllib.request
    import pandas as pd

    api_url = f"https://datasets-server.huggingface.co/parquet?dataset={repo_id}"
    meta = json.loads(urllib.request.urlopen(api_url, timeout=20).read().decode("utf-8"))
    shards = [p for p in meta.get("parquet_files", []) if p.get("split") == split_name]
    if not shards:
        raise RuntimeError(f"No Parquet shards found for {repo_id} split={split_name}")

    for shard in shards:
        url = shard["url"]
        size_mb = shard.get("size", 0) / 1e6
        print(f"  -> Downloading shard {shard.get('filename', '0000.parquet')} ({size_mb:.1f} MB)...", flush=True)
        req = urllib.request.Request(url, headers={"User-Agent": "NyayaDrishti/2.0"})
        raw_bytes = urllib.request.urlopen(req, timeout=120).read()
        df = pd.read_parquet(io.BytesIO(raw_bytes), columns=["id", "text", "label"])
        for row in df.to_dict(orient="records"):
            yield row


def prepare_datasets(
    source: str = "iltur",
    max_train: int = 2000,
    max_val: int = 400,
    max_test: int = 400,
    max_precedents: int = 500,
    criminal_only: bool = True,
    seed: int = 42
) -> Dict[str, Any]:
    """
    Downloads real Indian Supreme Court judgments from Hugging Face Parquet CDN,
    cleans ILDC OCR/regex artifacts, extracts multi-task ground truth (Outcome, Top-15 IPC Sections,
    4-Class Punishment Bucket), excises operative verdict leakage, and writes train/val/test + precedent corpus JSONs.
    """
    os.makedirs(PROCESSED_DATA_DIR, exist_ok=True)
    random.seed(seed)

    train_records: List[Dict[str, Any]] = []
    val_records: List[Dict[str, Any]] = []
    test_records: List[Dict[str, Any]] = []

    if source == "iltur":
        repo_id = "Praful932/il-tur-cjpe-noleak"
        print(f"[prepare_data] Fetching official IL-TUR CJPE splits from {repo_id}...", flush=True)
        split_targets = [
            ("single_train", train_records, max_train),
            ("single_dev", val_records, max_val),
            ("test", test_records, max_test),
        ]
        for split_name, bucket_list, target_count in split_targets:
            scanned = 0
            for row in _iter_hf_parquet_rows(repo_id, split_name):
                scanned += 1
                rec = _process_raw_record(
                    case_id=str(row.get("id", f"{split_name}_{scanned}")),
                    raw_text=str(row.get("text") or ""),
                    label=int(row.get("label", 0)),
                    criminal_only=criminal_only
                )
                if rec is not None:
                    bucket_list.append(rec)
                    if len(bucket_list) >= target_count:
                        break
            print(f"  -> Split '{split_name}': kept {len(bucket_list)} criminal cases (scanned {scanned})", flush=True)

    elif source == "ildc35k":
        repo_id = "jayadityagandham9/ILDC_35k_COMPLETE"
        total_needed = max_train + max_val + max_test
        print(f"[prepare_data] Fetching up to {total_needed} criminal judgments from {repo_id}...", flush=True)
        pool: List[Dict[str, Any]] = []
        scanned = 0
        for row in _iter_hf_parquet_rows(repo_id, "train"):
            scanned += 1
            rec = _process_raw_record(
                case_id=str(row.get("id", f"ildc_{scanned}")),
                raw_text=str(row.get("text") or ""),
                label=int(row.get("label", 0)),
                criminal_only=criminal_only
            )
            if rec is not None:
                pool.append(rec)
                if len(pool) % 500 == 0:
                    print(f"  -> Collected {len(pool)}/{total_needed} criminal cases (scanned {scanned})...", flush=True)
                if len(pool) >= total_needed:
                    break

        random.shuffle(pool)
        n_total = len(pool)
        n_val = min(max_val, max(1, int(n_total * 0.12)))
        n_test = min(max_test, max(1, int(n_total * 0.12)))
        n_train = max(1, n_total - n_val - n_test)

        train_records = pool[:n_train]
        val_records = pool[n_train:n_train + n_val]
        test_records = pool[n_train + n_val:n_train + n_val + n_test]
    else:
        raise ValueError(f"Unsupported dataset source: {source}. Choose 'iltur' or 'ildc35k'.")

    # Save train, val, test splits
    train_path = os.path.join(PROCESSED_DATA_DIR, "train.json")
    val_path = os.path.join(PROCESSED_DATA_DIR, "val.json")
    test_path = os.path.join(PROCESSED_DATA_DIR, "test.json")

    for path, rows in [(train_path, train_records), (val_path, val_records), (test_path, test_records)]:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(rows, f, indent=2, ensure_ascii=False)

    # Build Precedent Retrieval Corpus (seed landmark sample_cases.json + real Supreme Court cases)
    precedents: List[Dict[str, Any]] = []
    seen_ids = set()
    sample_path = os.path.join(DATA_DIR, "sample_cases.json")
    if os.path.exists(sample_path):
        with open(sample_path, "r", encoding="utf-8") as f:
            for item in json.load(f):
                precedents.append(item)
                seen_ids.add(item["id"])

    for rec in train_records:
        if len(precedents) >= max_precedents:
            break
        if rec["id"] not in seen_ids:
            precedents.append(rec)
            seen_ids.add(rec["id"])

    precedent_path = os.path.join(PROCESSED_DATA_DIR, "precedent_corpus.json")
    with open(precedent_path, "w", encoding="utf-8") as f:
        json.dump(precedents, f, indent=2, ensure_ascii=False)

    stats = {
        "source": source,
        "train_count": len(train_records),
        "val_count": len(val_records),
        "test_count": len(test_records),
        "precedent_corpus_count": len(precedents),
        "paths": {
            "train": train_path,
            "val": val_path,
            "test": test_path,
            "precedents": precedent_path
        }
    }
    print(f"[prepare_data] Done! Summary: {json.dumps(stats, indent=2)}")
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Download and preprocess Indian Supreme Court criminal judgments")
    parser.add_argument("--source", type=str, default="iltur", choices=["iltur", "ildc35k"])
    parser.add_argument("--max-train", type=int, default=2000)
    parser.add_argument("--max-val", type=int, default=400)
    parser.add_argument("--max-test", type=int, default=400)
    parser.add_argument("--max-precedents", type=int, default=500)
    parser.add_argument("--all-domains", action="store_true", help="Include civil/constitutional cases in addition to criminal")
    args = parser.parse_args()

    prepare_datasets(
        source=args.source,
        max_train=args.max_train,
        max_val=args.max_val,
        max_test=args.max_test,
        max_precedents=args.max_precedents,
        criminal_only=not args.all_domains
    )
