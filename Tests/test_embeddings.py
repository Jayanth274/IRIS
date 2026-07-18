from Services.embeddings.embedder import embed
from Services.embeddings.similarity import score, rank_candidates


def test_embed_returns_correct_dim():
    vec = embed("bearing wear on pump")
    assert len(vec) == 384


def test_score_identical_vectors():
    v = embed("test case")
    assert abs(score(v, v) - 1.0) < 1e-5


def test_rank_candidates_sorted_desc():
    query_vec = embed("bearing failure")
    candidates = [
        {"case_id": "a", "vector": embed("bearing failure")},
        {"case_id": "b", "vector": embed("completely unrelated text about weather")},
    ]
    ranked = rank_candidates(query_vec, candidates)
    assert ranked[0]["similarity_score"] >= ranked[1]["similarity_score"]
