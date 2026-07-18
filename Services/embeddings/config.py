MODEL_NAME = "all-MiniLM-L6-v2"
VECTOR_DIM = 384
NO_MATCH_THRESHOLD = 0.6
STRONG_MATCH_THRESHOLD = 0.85
"""
Central config for embeddings module.
Change thresholds/model here - nowhere else.
"""

EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"  # sentence-transformers model, 384-dim,
VECTOR_DIM = 384

# Confidence bands from architecture doc Section 5 (Step 5)
NO_MATCH_THRESHOLD = 0.6  # below this -> treated as new case
STRONG_MATCH_THRESHOLD = 0.85  # above this -> strong match, still human-reviewed
