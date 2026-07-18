import math

from Services.embeddings.similarity import score, rank_candidates, _confidence_band


def make_unit_vector(n, fill=0.01):
    return [fill for _ in range(n)]


def test_score_identical_unit_vectors():
    v = make_unit_vector(384, 0.01)
    s = score(v, v)
    assert math.isclose(s, 1.0, rel_tol=1e-6)


def test_rank_candidates_ordering():
    q = make_unit_vector(384, 0.02)
    c1 = {"case_id": "1", "vector": make_unit_vector(384, 0.02)}
    c2 = {"case_id": "2", "vector": make_unit_vector(384, 0.01)}
    ranked = rank_candidates(q, [c2, c1])
    assert ranked[0]["case_id"] == "1"


def test_confidence_bands_boundaries():
    assert _confidence_band(0.59) == "no_match"
    assert _confidence_band(0.6) == "candidate"
    assert _confidence_band(0.84) == "candidate"
    assert _confidence_band(0.85) == "strong_match"
