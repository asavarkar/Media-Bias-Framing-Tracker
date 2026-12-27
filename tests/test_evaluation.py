import numpy as np

from evaluation.metrics import score_pairs
from evaluation.sample_pairs import sample_pairs


def test_score_pairs():
    # Clusters {0, 1, 2} and {3}: two right, one wrongly joined, one missed.
    pairs = [(0, 1, True), (0, 2, True), (1, 2, False), (2, 3, True), (0, 3, False)]
    score = score_pairs([0, 0, 0, 1], pairs)
    assert round(score.precision, 3) == round(score.recall, 3) == 0.667


def test_sampled_pairs_are_unique_and_from_different_outlets():
    vectors = np.random.default_rng(0).normal(size=(40, 4))
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
    articles = [{"source": "cnn" if i % 2 else "npr"} for i in range(40)]
    pairs = sample_pairs(articles, vectors, 50)
    assert len(set(pairs)) == 50
    assert all(articles[a]["source"] != articles[b]["source"] for a, b in pairs)
