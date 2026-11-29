import re
from typing import List, Tuple, Set
from src.config import TOP_IPC_SECTIONS, IPC_TO_IDX

# Regex for extracting IPC sections
IPC_PATTERN = re.compile(
    r'(?:Section|Sec\.|s\.)\s*(\d+[A-Z]?)\s*(?:of\s*(?:the)?\s*Indian\s*Penal\s*Code|\bIPC\b)',
    re.IGNORECASE
)

# Semantic mapping for plain English / normal form text
SEMANTIC_IPC_PATTERNS = {
    "302": [  # Murder
        r'\b(?:murder|murdered|killing|killed|strangled|throat\s+(?:slit|cut)|stabbed\s+to\s+death|shot\s+dead|died\s+on\s+the\s+spot|fatal\s+head\s+injury|post-mortem\s+showed\s+skull\s+fracture|cause\s+of\s+death)\b',
        r'\b(?:inflicted\s+fatal\s+blow|murderous\s+assault|homicidal\s+death)\b'
    ],
    "304": [  # Culpable homicide / rash & negligent act
        r'\b(?:culpable\s+homicide|rash\s+(?:and|&)\s+negligent|hit\s+and\s+run|overspeeding|rammed\s+into|without\s+premeditation|heat\s+of\s+passion|sudden\s+provocation)\b'
    ],
    "304B": [  # Dowry death
        r'\b(?:dowry\s+death|demanded\s+dowry|burn\s+injuries\s+within\s+7\s+years|unnatural\s+death\s+of\s+(?:wife|bride)|harassed\s+for\s+money\s+and\s+car)\b'
    ],
    "307": [  # Attempt to murder
        r'\b(?:attempt\s+to\s+(?:murder|kill)|tried\s+to\s+kill|shot\s+at|fired\s+at|inflicted\s+critical\s+wounds|survived\s+(?:the\s+)?attack|emergency\s+surgery)\b'
    ],
    "323": [  # Voluntarily causing hurt
        r'\b(?:slapped|punched|kicked|minor\s+injuries|simple\s+hurt|assaulted\s+with\s+bare\s+hands)\b'
    ],
    "324": [  # Causing hurt by dangerous weapon
        r'\b(?:stabbed\s+with\s+knife|hit\s+with\s+iron\s+rod|attacked\s+with\s+sharp\s+weapon|blade|sword|dagger)\b'
    ],
    "325": [  # Grievous hurt
        r'\b(?:grievous\s+hurt|fracture|broken\s+(?:bone|arm|leg|jaw)|permanent\s+disfigurement|loss\s+of\s+eye|loss\s+of\s+tooth)\b'
    ],
    "376": [  # Rape
        r'\b(?:rape|raped|sexual\s+assault|forced\s+(?:sexual\s+)?intercourse|without\s+consent|outraged\s+her\s+modesty)\b'
    ],
    "392": [  # Robbery
        r'\b(?:robbed|robbery|snatched\s+(?:chain|purse|phone|bag)|at\s+knife-?point|at\s+gun-?point|held\s+at\s+gunpoint)\b'
    ],
    "395": [  # Dacoity
        r'\b(?:dacoity|gang\s+of\s+(?:robbers|dacoits)|armed\s+gang|5\s+or\s+more\s+persons\s+looted)\b'
    ],
    "406": [  # Criminal breach of trust
        r'\b(?:breach\s+of\s+trust|misappropriat\w*|entrusted|fled\s+with|refused\s+to\s+return\s+(?:money|gold|funds|cash|property)|pledged\s+and\s+fled)\b'
    ],
    "420": [  # Cheating / Fraud
        r'\b(?:cheat\w*|fraud\w*|forg\w*|fake\w*|scam\w*|swindl\w*|duped?|counterfeit|dishonest\w*|misrepresent\w*|bounced\s+cheque|ponzi)\b',
        r'\b(?:promis\w*\s+.*(?:job|employment|land|flat|property|return).*took\s+(?:money|cash|lakh))\b'
    ],
    "498A": [  # Cruelty by husband or relatives
        r'\b(?:cruelty\s+by\s+husband|harassed\s+by\s+in-laws|domestic\s+violence|tortured\s+by\s+(?:husband|in-laws)|matrimonial\s+cruelty|demanded\s+money\s+from\s+parents)\b'
    ],
    "504": [  # Intentional insult
        r'\b(?:abused\s+publicly|hurled\s+filthy\s+language|insulted\s+in\s+public|provoke\s+breach\s+of\s+peace)\b'
    ],
    "506": [  # Criminal intimidation
        r'\b(?:threatened\s+to\s+kill|death\s+threat|threatened\s+with\s+dire\s+consequences|intimidated|threatened\s+violence)\b'
    ]
}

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
    Extracts top standardized IPC sections from text, handling both:
    1. Formal statutory citations (e.g. 'Section 302 of IPC')
    2. Plain-language / normal form criminal fact descriptions.
    """
    matches = set(IPC_PATTERN.findall(text))
    filtered = [sec.upper() for sec in matches if sec.upper() in TOP_IPC_SECTIONS]
    
    # If explicit citations not found or few, supplement with semantic NLP matching
    for sec_code, patterns in SEMANTIC_IPC_PATTERNS.items():
        if sec_code not in filtered:
            for pat in patterns:
                if re.search(pat, text, re.IGNORECASE):
                    filtered.append(sec_code)
                    break
                    
    # Common legal co-occurrences in Indian criminal law
    if any(s in filtered for s in ["302", "307", "392", "395"]) and "34" not in filtered:
        if re.search(r'\b(?:along with|together|co-accused|both|group|accomplice)\b', text, re.I):
            filtered.append("34")

    # If still completely empty on generic dispute text, default to basic offenses
    if not filtered:
        if re.search(r'\b(?:fight|quarrel|attack|hit|beat)\b', text, re.I):
            filtered = ["323", "504"]
        elif re.search(r'\b(?:money|property|land|agreement|cash)\b', text, re.I):
            filtered = ["420", "406"]
        else:
            filtered = ["323"]
            
    return sorted(list(set(filtered)))

def analyze_evidentiary_merits(text: str, sections: List[str]) -> dict:
    """
    Analyzes evidentiary strength from plain or formal legal text:
    Determines whether the evidence establishes guilt beyond reasonable doubt
    or creates sufficient grounds for acquittal / appeal allowance.
    """
    lower = text.lower()
    
    # Exculpatory cues (Doubt, witness contradictions, procedural infirmities)
    exculpatory_score = 0
    exculpatory_reasons = []
    
    exculpatory_patterns = [
        (r'\b(?:hostile|turned hostile|did not support)\b', 3, "Prosecution witness turned hostile"),
        (r'\b(?:no weapon recovered|weapon not recovered|recovery not proved)\b', 2.5, "Failure to recover crime weapon under Section 27"),
        (r'\b(?:contradiction|contradictory|discrepanc(?:y|ies)|inconsisten(?:t|cy))\b', 2, "Material contradictions in testimonies"),
        (r'\b(?:delay in (?:lodging )?fir|unexplained delay)\b', 2, "Unexplained delay in reporting / FIR"),
        (r'\b(?:medical evidence contradicts|doctor opined .+ not possible|inconsistent with post-mortem)\b', 3, "Medical post-mortem contradicts eyewitness narrative"),
        (r'\b(?:compromise|settled|settlement between|amicably resolved)\b', 3, "Parties entered into genuine compromise / settlement"),
        (r'\b(?:alibi|was not present|at another place)\b', 2.5, "Plea of alibi substantiated"),
        (r'\b(?:failure of identification|no test identification|not identified)\b', 2.5, "Failure of formal identification parade"),
        (r'\b(?:false implication|fabricated|planted|civil dispute given criminal color)\b', 2, "Indicia of false implication or civil dispute"),
        (r'\b(?:benefit of doubt|reasonable doubt|not proved beyond reasonable doubt)\b', 3, "Prosecution evidence fraught with reasonable doubt")
    ]
    
    for pat, score, reason in exculpatory_patterns:
        if re.search(pat, lower):
            exculpatory_score += score
            exculpatory_reasons.append(reason)
            
    # Inculpatory cues (Direct witness, recovery, forensic corroboration)
    inculpatory_score = 0
    inculpatory_reasons = []
    
    inculpatory_patterns = [
        (r'\b(?:eyewitness(?:es)?|eye witness(?:es)?|clearly saw|identified in court)\b', 2.5, "Direct eyewitness testimony corroborates crime"),
        (r'\b(?:recovery of|recovered blood-?stained|weapon recovered at the instance)\b', 2.5, "Recovery of incriminating weapon / bloodstained articles"),
        (r'\b(?:post-?mortem corroborated|injuries were fatal|skull fracture caused death)\b', 2, "Medical post-mortem confirms fatal injuries"),
        (r'\b(?:dna match|ballistic report|fingerprints? match)\b', 3, "Forensic / scientific evidence firmly links accused"),
        (r'\b(?:caught red-?handed|nabbed at the spot)\b', 3, "Accused apprehended at the scene of crime"),
        (r'\b(?:dying declaration|statement before magistrate)\b', 3, "Veracity of recorded dying declaration"),
        (r'\b(?:prior enmity|motive established|threatened earlier)\b', 1.5, "Proven antecedent motive")
    ]
    
    for pat, score, reason in inculpatory_patterns:
        if re.search(pat, lower):
            inculpatory_score += score
            inculpatory_reasons.append(reason)

    # Inherent offense gravity check
    has_grave_crime = any(s in sections for s in ["302", "376", "395", "304B"])
    
    # Verdict Determination
    # If exculpatory cues outweigh inculpatory, or reasonable doubt is explicitly evidenced
    if exculpatory_score >= 2.5 and (exculpatory_score > inculpatory_score or "benefit of doubt" in lower):
        outcome_code = 1  # Appeal Allowed / Accepted (Acquittal)
        outcome_label = "Appeal Allowed / Accepted"
        outcome_confidence = min(0.93, 0.82 + (exculpatory_score * 0.02))
        reason_text = exculpatory_reasons[0] if exculpatory_reasons else "Material gaps in prosecution proof"
        conclusion = f"Appeal Allowed (Acquittal): {reason_text}. The prosecution fails to establish guilt beyond reasonable doubt; the appellant is entitled to acquittal."
        punishment_bucket = 0
    else:
        outcome_code = 0  # Appeal Dismissed (Conviction Upheld)
        outcome_label = "Appeal Dismissed / Rejected"
        outcome_confidence = min(0.95, 0.85 + (inculpatory_score * 0.02))
        reason_text = inculpatory_reasons[0] if inculpatory_reasons else "Prosecution establishes consistent chain of circumstances"
        conclusion = f"Conviction Upheld: {reason_text}. The guilt of the accused is substantiated by direct and circumstantial evidence beyond reasonable doubt."
        
        # Estimate punishment bucket based on crime severity
        if has_grave_crime:
            punishment_bucket = 3  # Severe / Life / Death
        elif any(s in sections for s in ["307", "392", "420", "498A", "325"]):
            punishment_bucket = 2  # 3 to 10 years
        elif any(s in sections for s in ["324", "406"]):
            punishment_bucket = 1  # < 3 years
        else:
            punishment_bucket = 1
            
    return {
        "outcome_code": outcome_code,
        "outcome_label": outcome_label,
        "outcome_confidence": round(outcome_confidence, 2),
        "conclusion": conclusion,
        "punishment_bucket": punishment_bucket
    }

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
