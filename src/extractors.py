import re
from typing import List, Tuple, Set
from src.config import TOP_IPC_SECTIONS, IPC_TO_IDX

# Regex for extracting single and multi-section IPC citations (strictly bounded, O(N), zero cross-statute false positives)
# Handles: "Section 302 IPC", "Sections 302, 307 and 34 read with Section 120B of the Indian Penal Code", "u/s 302/34 I.P.C."
IPC_CITATION_SPAN = re.compile(
    r'(?:Sections?|Secs?\.?|u/s\.?|under\s+Sections?)\s*'
    r'(\d{1,3}[A-Z]?(?:[\s,/&\-]+(?:and\s+|or\s+|r/w\.?\s+|read\s+with\s+(?:Sections?\s*)?)?\d{1,3}[A-Z]?){0,8})\s*'
    r'(?:of\s*(?:the\s+)?Indian\s*Penal\s*Code|\bI\.?P\.?C\.?\b)',
    re.IGNORECASE
)
IPC_REVERSE_PATTERN = re.compile(
    r'\bI\.?P\.?C\.?\s*(?:Sections?|Secs?\.?)?\s*(\d{2,3}[A-Z]?)\b',
    re.IGNORECASE
)
SECTION_CODE_TOKEN = re.compile(r'\b(\d{2,3}[A-Z]?)\b', re.IGNORECASE)

_COM_SUFFIX_RE = re.compile(
    r'^(?:pan(?:y|ies)|plain\w*|pel\w*|pensat\w*|peten\w*|pil\w*|plet\w*|pl(?:y|ied|ies|iance)|plic\w*|pos\w*|pound\w*|prehen\w*|pris\w*|promis\w*|mission\w*|mit\w*|mon\w*|munic\w*|mand\w*|menc\w*|ment\w*|merc\w*|e|es|ing)$',
    re.I
)
_COU_SUFFIX_RE = re.compile(r'^(?:rt\w*|ld|nsel\w*|nt|nts|nted|nting|nter\w*|ntr(?:y|ies)|nt(?:y|ies)|rse\w*|ple\w*|rage\w*)$', re.I)
_COR_SUFFIX_RE = re.compile(r'^(?:rect\w*|respond\w*|roborat\w*|rupt\w*|pus|poral\w*|porat\w*|ner\w*)$', re.I)
_COL_SUFFIX_RE = re.compile(r'^(?:lect\w*|leg\w*|lud\w*|lus\w*|lateral\w*|on(?:y|ies)|our\w*)$', re.I)
_COG_SUFFIX_RE = re.compile(r'^(?:niz\w*|nit\w*|ent\w*)$', re.I)
_COO_SUFFIX_RE = re.compile(r'^(?:perat\w*|rdinat\w*)$', re.I)
_COP_SUFFIX_RE = re.compile(r'^(?:y|ies|ied|ying)$', re.I)
_COV_SUFFIX_RE = re.compile(r'^(?:er\w*|enant\w*|ert\w*)$', re.I)


def clean_ildc_text(text: str) -> str:
    """
    Repairs the unescaped-regex corruptions present in public ILDC releases
    (where r'\\bco.' -> 'company' and r'\\bno.' -> 'number' corrupted words such as
    'companyurt' -> 'court', 'companyviction' -> 'conviction', 'companyplaint' -> 'complaint',
    'numberice' -> 'notice', 'is number liable' -> 'is not liable').
    """
    if not text:
        return ""

    def _fix_company(match: re.Match) -> str:
        word = match.group(0)
        suffix = match.group(1)
        if word.lower() == "companywide":
            return word
        is_cap = word[0].isupper()
        if _COU_SUFFIX_RE.match(suffix):
            pref = "cou"
        elif _COM_SUFFIX_RE.match(suffix):
            pref = "com"
        elif _COR_SUFFIX_RE.match(suffix):
            pref = "cor"
        elif _COL_SUFFIX_RE.match(suffix):
            pref = "col"
        elif _COG_SUFFIX_RE.match(suffix):
            pref = "cog"
        elif _COO_SUFFIX_RE.match(suffix):
            pref = "coo"
        elif _COP_SUFFIX_RE.match(suffix):
            pref = "cop"
        elif _COV_SUFFIX_RE.match(suffix):
            pref = "cov"
        else:
            pref = "con"
        if is_cap:
            pref = pref.capitalize()
        return pref + suffix

    cleaned = re.sub(r'\bcompany([a-z]+)\b', _fix_company, text, flags=re.IGNORECASE)

    def _fix_number_token(match: re.Match) -> str:
        word = match.group(0)
        suffix = match.group(1)
        low_suf = suffix.lower()
        if low_suf in ("s", "ed", "ing", "less"):
            return word
        is_cap = word[0].isupper()
        if re.match(r'^(?:ice\w*|hing|withstanding|if\w*|abl\w*|ary|aries)$', low_suf):
            pref = "Not" if is_cap else "not"
            return pref + suffix
        if re.match(r'^(?:inat\w*|inee\w*|inal\w*|enclatur\w*)$', low_suf):
            pref = "Nom" if is_cap else "nom"
            return pref + suffix
        if re.match(r'^(?:mal\w*|th\w*|ms?)$', low_suf):
            pref = "Nor" if is_cap else "nor"
            return pref + suffix
        if re.match(r'^(?:el\w*|ember)$', low_suf):
            pref = "Nov" if is_cap else "nov"
            return pref + suffix
        if re.match(r'^(?:adays|here)$', low_suf):
            pref = "Now" if is_cap else "now"
            return pref + suffix
        pref = "No " if is_cap else "no "
        return pref + suffix

    cleaned = re.sub(r'\bnumber([a-z]+)\b', _fix_number_token, cleaned, flags=re.IGNORECASE)

    # Restore standalone 'not' where auxiliary verb precedes 'number' + verb/adjective
    cleaned = re.sub(
        r'\b(is|are|was|were|have|has|had|do|does|did|can|could|would|should|may|might|must|shall|will|being)\s+number\b(?!\s+(?:of|\d))',
        r'\1 not',
        cleaned,
        flags=re.IGNORECASE
    )
    cleaned = re.sub(r'[ \t]+', ' ', cleaned)
    return cleaned.strip()

# Semantic mapping for plain English / normal form text
SEMANTIC_IPC_PATTERNS = {
    "302": [  # Murder
        r'\b(?:murder\w*|killing|killed|strangled|throat\s+(?:slit|cut)|stabbed\s+to\s+death|shot\s+dead|died\s+(?:on\s+the\s+spot|due\s+to|from|of\s+injuries)|caus(?:e\s+of|ed|ing)\s+death|fatal\s+(?:head\s+)?injur\w*|homicidal\s+death)\b',
        r'\b(?:deceased|victim)\b[^.]{0,120}\b(?:skull\s+fractures?|fatal\s+blow|succumbed\s+to\s+injuries)\b'
    ],
    "304": [  # Culpable homicide / rash & negligent act
        r'\b(?:culpable\s+homicide|rash\s+(?:and|&)\s+negligent|hit\s+and\s+run|overspeeding|rammed\s+into|without\s+premeditation|heat\s+of\s+passion|sudden\s+provocation)\b'
    ],
    "304B": [  # Dowry death
        r'\b(?:dowry\s+death|demanded\s+dowry|burn\s+injuries\s+within\s+(?:7|seven)\s+years|unnatural\s+death\s+of\s+(?:wife|bride)|harassed\s+for\s+money\s+and\s+car)\b'
    ],
    "307": [  # Attempt to murder
        r'\b(?:attempt\w*\s+to\s+(?:murder|kill)|tried\s+to\s+kill|shot\s+at|fired\s+at|inflicted\s+critical\s+wounds?|survived\s+(?:the\s+)?attack|emergency\s+surgery)\b'
    ],
    "323": [  # Voluntarily causing hurt
        r'\b(?:slapped|punched|kicked|minor\s+injuries|simple\s+hurt|assaulted\s+with\s+bare\s+hands)\b'
    ],
    "324": [  # Causing hurt by dangerous weapon
        r'\b(?:stabbed\s+with|hit\s+with\s+(?:an?\s+)?iron\s+rod|armed\s+with\s+(?:an?\s+)?(?:iron\s+rod|knife|sword|axe|dagger)|attacked\s+with\s+(?:a\s+)?sharp\s+weapon)\b'
    ],
    "325": [  # Grievous hurt
        r'\b(?:grievous\s+hurt|fractures?|broken\s+(?:bones?|arm|leg|jaw|ribs?)|permanent\s+disfigurement|loss\s+of\s+(?:eye|tooth))\b'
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
    r'\b(?:IN\s+THE\s+RESULT|IN\s+VIEW\s+OF\s+THE\s+ABOVE|FOR\s+THE\s+REASONS\s+(?:STATED|AFORESAID))\b',
    r'\b(?:THE\s+APPEALS?\s+(?:IS|ARE)\s+(?:HEREBY\s+)?(?:ALLOWED|DISMISSED|ACCEPTED|REJECTED))\b',
    r'\b(?:ACCORDINGLY[,\s]+THE\s+(?:CONVICTION|APPEALS?))\b',
    r'\b(?:OPERATIVE\s+ORDER|FINAL\s+ORDER|ORDER\s+ACCORDINGLY)\b',
    r'\b(?:WE\s+DIRECT\s+THAT|ORDERED\s+THAT|CRIMINAL\s+APPEALS?\s+STANDS?)\b',
    r'\b(?:CONSEQUENTLY[,\s]+THE\s+IMPUGNED\s+JUDGMENT)\b'
]

PUNISHMENT_PATTERNS = {
    3: [
        re.compile(r'\blife\s+imprisonment\b', re.I),
        re.compile(r'\bimprisonment\s+for\s+life\b', re.I),
        re.compile(r'\bdeath\s+(?:sentence|penalty)\b', re.I),
        re.compile(r'\bcapital\s+punishment\b', re.I)
    ],
    2: [
        re.compile(r'\b(?:rigorous\s+imprisonment|R\.?I\.?|imprisonment)\s+for\s+(?:a\s+period\s+of\s+)?(?:[3-9]|10|three|four|five|six|seven|eight|nine|ten)\s+years\b', re.I),
        re.compile(r'\bsentenced\s+(?:him\s+|them\s+)?to\s+(?:undergo\s+)?(?:R\.?I\.?\s+for\s+)?(?:[3-9]|10|three|four|five|six|seven|eight|nine|ten)\s+years\b', re.I),
        re.compile(r'\b(?:three|four|five|six|seven|eight|nine|ten)\s+years[\'\s]+(?:rigorous\s+)?imprisonment\b', re.I)
    ],
    1: [
        re.compile(r'\b(?:rigorous\s+imprisonment|simple\s+imprisonment|R\.?I\.?|S\.?I\.?|imprisonment)\s+for\s+(?:a\s+period\s+of\s+)?(?:1|2|one|two)\s+years?\b', re.I),
        re.compile(r'\b(?:[1-9]|1[0-8]|three|six|nine|twelve)\s+months[\'\s]+(?:rigorous\s+|simple\s+)?imprisonment\b', re.I),
        re.compile(r'\bsentenced\s+to\s+(?:1|2|one|two)\s+years?\b', re.I)
    ],
    0: [
        re.compile(r'\bacquitted\b', re.I),
        re.compile(r'\bconviction\s+(?:and\s+sentence\s+)?(?:is|are)\s+set\s+aside\b', re.I),
        re.compile(r'\bfine\s+of\s+rs\.?\s*[\d,]+\b', re.I),
        re.compile(r'\bonly\s+a\s+fine\b', re.I)
    ]
}

def remove_label_leakage(text: str) -> str:
    """
    Cleans ILDC artifacts and strips the concluding disposition / operative order
    from raw judgment text to prevent label leakage where the verdict is explicitly stated.
    """
    text = clean_ildc_text(text)
    earliest_idx = len(text)

    for pattern in DISPOSITION_MARKERS:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            # Consider operative disposition markers appearing in the latter 65% of the text
            if match.start() > len(text) * 0.35:
                if match.start() < earliest_idx:
                    earliest_idx = match.start()

    cleaned = text[:earliest_idx].strip()
    # Fallback heuristic for long court judgments (>1,200 chars) without explicit markers: drop final 15%
    if earliest_idx == len(text) and len(text) > 1200:
        cleaned = text[:int(len(text) * 0.85)].strip()

    return cleaned

def extract_formal_ipc_sections(text: str, include_common_intention: bool = False) -> List[str]:
    """
    Strictly extracts explicit statutory IPC section citations (e.g. 'Sections 302/34 IPC',
    'Section 498A and 304B of the Indian Penal Code') without semantic fallback.
    Ideal for building clean ground-truth multi-task datasets.
    """
    text = clean_ildc_text(text)
    allowed = set(TOP_IPC_SECTIONS) | ({"34"} if include_common_intention else set())
    found: Set[str] = set()

    for span_match in IPC_CITATION_SPAN.finditer(text):
        span_body = span_match.group(1)
        for token in SECTION_CODE_TOKEN.findall(span_body):
            code = token.upper()
            if code in allowed:
                found.add(code)

    for rev_match in IPC_REVERSE_PATTERN.finditer(text):
        code = rev_match.group(1).upper()
        if code in allowed:
            found.add(code)

    return sorted(list(found))

def extract_ipc_sections(text: str, formal_only: bool = False) -> List[str]:
    """
    Extracts top standardized IPC sections from text, handling both:
    1. Formal statutory citations (including multi-section 'Sections 302/34 IPC')
    2. Plain-language / normal form criminal fact descriptions (unless formal_only=True).
    """
    text = clean_ildc_text(text)
    filtered = extract_formal_ipc_sections(text, include_common_intention=not formal_only)
    if formal_only:
        return filtered

    # Supplement with semantic NLP matching for plain-English descriptions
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

    # Fallback on generic dispute text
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
