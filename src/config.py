import os

# Base paths
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
RAW_DATA_DIR = os.path.join(DATA_DIR, "raw")
PROCESSED_DATA_DIR = os.path.join(DATA_DIR, "processed")
CHECKPOINTS_DIR = os.path.join(PROJECT_ROOT, "checkpoints")

# Model configuration
DEFAULT_MODEL_NAME = "law-ai/InLegalBERT"
FALLBACK_MODEL_NAME = "bert-base-uncased"
MAX_CHUNK_LENGTH = 512
CHUNK_STRIDE = 256
MAX_CHUNKS = 4  # Max 512-token chunks per document to respect Colab T4 15GB VRAM

# Classification tasks configuration
# Task 1: Binary Outcome (Appeal allowed/accepted vs. dismissed/rejected)
OUTCOME_LABELS = {
    0: "Appeal Dismissed / Rejected",
    1: "Appeal Allowed / Accepted"
}

# Task 2: Multi-label Indian Penal Code (IPC) Sections (Top 15 most frequent)
TOP_IPC_SECTIONS = [
    "302",   # Murder
    "304",   # Culpable homicide not amounting to murder
    "304B",  # Dowry death
    "307",   # Attempt to murder
    "323",   # Voluntarily causing hurt
    "324",   # Voluntarily causing hurt by dangerous weapons
    "325",   # Voluntarily causing grievous hurt
    "376",   # Rape
    "392",   # Robbery
    "395",   # Dacoity
    "406",   # Criminal breach of trust
    "420",   # Cheating and dishonestly inducing delivery of property
    "498A",  # Husband or relative of husband of a woman subjecting her to cruelty
    "504",   # Intentional insult with intent to provoke breach of the peace
    "506"    # Criminal intimidation
]
NUM_IPC_SECTIONS = len(TOP_IPC_SECTIONS)
IPC_TO_IDX = {sec: i for i, sec in enumerate(TOP_IPC_SECTIONS)}
IDX_TO_IPC = {i: sec for i, sec in enumerate(TOP_IPC_SECTIONS)}

# Task 3: Punishment Buckets (4 discrete ordinal severity buckets)
PUNISHMENT_BUCKETS = {
    0: "None / Fine Only / Acquittal",
    1: "Minor (< 3 years)",
    2: "Intermediate (3 to 10 years)",
    3: "Severe (Life Imprisonment / Capital Punishment)"
}
NUM_PUNISHMENT_BUCKETS = len(PUNISHMENT_BUCKETS)

# Training Hyperparameters (tuned for Colab T4 free GPU)
DEFAULT_BATCH_SIZE = 4
GRADIENT_ACCUMULATION_STEPS = 4
LEARNING_RATE = 2e-5
NUM_EPOCHS = 3
WEIGHT_DECAY = 0.01
WARMUP_RATIO = 0.1

# Multitask loss weights: (w_outcome, w_sections, w_punishment)
DEFAULT_LOSS_WEIGHTS = (1.0, 2.0, 1.0)
