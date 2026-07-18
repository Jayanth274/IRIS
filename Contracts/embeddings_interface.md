# Embeddings Interface

## embed(text: str) -> float[384]
Fixed 384-dim vector output. Raises ValueError on empty text.

## score(vector_a: float[384], vector_b: float[384]) -> float
Cosine similarity, 0-1.

## Confidence bands
- < 0.6 -> "no_match"
- 0.6 - 0.85 -> "candidate"
- > 0.85 -> "strong_match"
