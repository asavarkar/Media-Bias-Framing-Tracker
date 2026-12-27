import pytest

from backend.scoring import compute_cluster_divergence


def articles(**scores):
    return [{"source": outlet, "sentiment_score": s} for outlet, s in scores.items()]


def test_readme_example():
    score, means = compute_cluster_divergence(articles(cnn=-0.6, fox=0.3, npr=0.0))
    assert score == 3.74
    assert means == {"cnn": -0.6, "fox": 0.3, "npr": 0.0}


def test_agreeing_outlets_score_zero():
    score, _ = compute_cluster_divergence(articles(cnn=-0.2, fox=-0.2, npr=-0.2))
    assert score == pytest.approx(0)


def test_needs_three_outlets():
    assert compute_cluster_divergence(articles(cnn=-1.0, fox=1.0)) == (None, {})


def test_averages_within_an_outlet_and_skips_unscored():
    group = articles(cnn=0.2, fox=0.0, npr=0.0) + articles(cnn=0.4) + articles(cnn=None)
    _, means = compute_cluster_divergence(group)
    assert means["cnn"] == pytest.approx(0.3)
