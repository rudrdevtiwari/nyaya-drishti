import re
from typing import List, Tuple, Set
from src.config import TOP_IPC_SECTIONS, IPC_TO_IDX

# Regex for extracting IPC sections
IPC_PATTERN = re.compile(
    r'(?:Section|Sec\.|s\.)\s*(\d+[A-Z]?)\s*(?:of\s*(?:the)?\s*Indian\s*Penal\s*Code|\bIPC\b)',
    re.IGNORECASE
)

# Regex markers for trimming operative disposition to avoid label leakage
DISPOSITION_MARKERS = [
    r'\b(?:IN\s+THE\s+RESULT|IN\s+VIEW\s+OF\s+THE\s+ABOVE|FOR\s+THE\s+REASONS\s+STATED)\b',
    r'\b(?:THE\s+APPEAL\s+IS\s+(?:ALLOWED|DISMISSED|ACCEPTED|REJECTED))\b',
    r'\b(?:ACCORDINGLY[,\s]+THE\s+CONVICTION)\b',
    r'\b(?:OPERATIVE\s+ORDER|FINAL\s+ORDER|ORDER\s+ACCORDINGLY)\b',
    r'\b(?:WE\s+DIRECT\s+THAT|ORDERED\s+THAT|CRIMINAL\s+APPEAL\s+STANDS)\b'
]

PUNISHMENT_PATTERNS = {
    3: [
        re.compile(r'\blife\s+imprisonment\b', re.I),
        re.compile(r'\bdeath\s+(?:sentence|penalty)\b', re.I),
        re.compile(r'\bcapital\s+punishment\b', re.I)
    ],
    2: [
        re.compile(r'\b(?:rigorous\s+imprisonment|RI|imprisonment)\s+for\s+(?:[3-9]|10)\s+years\b', re.I),
        re.compile(r'\bsentenced\s+to\s+(?:[3-9]|10)\s+years\b', re.I),
        re.compile(r'\b(?:seven|five|ten|four)\s+years\s+rigorous\s+imprisonment\b', re.I)
    ],
    1: [
        re.compile(r'\b(?:rigorous\s+imprisonment|RI|imprisonment)\s+for\s+(?:1|2|one|two)\s+years?\b', re.I),
        re.compile(r'\b(?:six|three)\s+months\s+(?:rigorous\s+)?imprisonment\b', re.I),
        re.compile(r'\bsentenced\s+to\s+(?:1|2|one|two)\s+years?\b', re.I)
    ],
    0: [
        re.compile(r'\bacquitted\b', re.I),
        re.compile(r'\bconviction\s+is\s+set\s+aside\b', re.I),
        re.compile(r'\bfine\s+of\s+rs\.?\s*\d+\b', re.I),
        re.compile(r'\bonly\s+a\s+fine\b', re.I)
    ]
}

def remove_label_leakage(text: str) -> str:
    """
    Strips the concluding disposition / operative order from the raw judgment text
    to avoid label leakage where the verdict is explicitly stated.
    """
    earliest_idx = len(text)
    
    for pattern in DISPOSITION_MARKERS:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            # Only consider markers appearing in the latter half of the judgment
            if match.start() > len(text) * 0.4:
                if match.start() < earliest_idx:
                    earliest_idx = match.start()
                    
    cleaned = text[:earliest_idx].strip()
    # Fallback heuristic: If no marker found, drop the last 15% of the judgment
    if earliest_idx == len(text) and len(text) > 1000:
        cleaned = text[:int(len(text) * 0.85)].strip()
        
    return cleaned

def extract_ipc_sections(text: str) -> List[str]:
    """
    Extracts top standardized IPC sections mentioned in text.
    """
    matches = set(IPC_PATTERN.findall(text))
    # Normalize (uppercase) and filter to top recognized sections
    filtered = [sec.upper() for sec in matches if sec.upper() in TOP_IPC_SECTIONS]
    return sorted(list(set(filtered)))

def extract_punishment_bucket(text: str) -> int:
    """
    Identifies the punishment severity bucket from judicial order text:
    0: None/Fine/Acquittal
    1: < 3 years
    2: 3 to 10 years
    3: Life / Death
    """
    for bucket in [3, 2, 1, 0]:
        for pattern in PUNISHMENT_PATTERNS[bucket]:
            if pattern.search(text):
                return bucket
    return 0

def validate_extraction(sample_texts: List[str], ground_truth: List[Tuple[List[str], int]]) -> dict:
    """
    Runs automated validation on a sample of manually annotated texts
    to compute precision and recall of the regex extraction rules.
    """
    correct_punishments = 0
    section_tp, section_fp, section_fn = 0, 0, 0
    
    for text, (gt_sections, gt_punishment) in zip(sample_texts, ground_truth):
        pred_sections = extract_ipc_sections(text)
        pred_punishment = extract_punishment_bucket(text)
        
        if pred_punishment == gt_punishment:
            correct_punishments += 1
            
        gt_set, pred_set = set(gt_sections), set(pred_sections)
        section_tp += len(gt_set & pred_set)
        section_fp += len(pred_set - gt_set)
        section_fn += len(gt_set - pred_set)
        
    p_sec = section_tp / (section_tp + section_fp) if (section_tp + section_fp) > 0 else 0.0
    r_sec = section_tp / (section_tp + section_fn) if (section_tp + section_fn) > 0 else 0.0
    f1_sec = (2 * p_sec * r_sec / (p_sec + r_sec)) if (p_sec + r_sec) > 0 else 0.0
    
    return {
        "punishment_accuracy": correct_punishments / len(sample_texts) if sample_texts else 0.0,
        "section_precision": p_sec,
        "section_recall": r_sec,
        "section_f1": f1_sec
    }
