import numpy as np
import pytest

from backend import clustering

# Unit vectors: two near-duplicates, another such pair, and one on its own.
EVENTS = np.array([[1, 0.05, 0], [1, 0, 0.05], [0, 1, 0.05], [0.05, 1, 0], [0, 0, 1]], dtype=float)
EVENTS /= np.linalg.norm(EVENTS, axis=1, keepdims=True)


@pytest.fixture
def fake_models(monkeypatch):
    monkeypatch.setattr(clustering, "embed_articles", lambda articles: EVENTS[: len(articles)])
    monkeypatch.setattr(clustering, "generate_cluster_label", lambda group: group[0]["title"])


def test_threshold_decides_the_number_of_events():
    a, b, c, d, alone = clustering.cluster_embeddings(EVENTS)
    assert a == b and c == d
    assert len({a, c, alone}) == 3


def test_single_article_is_its_own_cluster():
    assert clustering.cluster_embeddings(EVENTS[:1]) == [0]


def test_most_central_article():
    vectors = np.array([[1.0, 0.0], [0.7, 0.7], [0.0, 1.0]])
    assert clustering.most_central(vectors) == 1


def test_run_stores_stories_and_leaves_single_articles_out(mongo, add_article, fake_models):
    for n in range(5):
        add_article(str(n))
    assert clustering.run_clustering() == 2
    assert {c["article_count"] for c in mongo.clusters().find()} == {2}
    assert mongo.articles().find_one({"url": "4"})["cluster_id"] is None


def test_rerun_replaces_old_clusters(mongo, add_article, fake_models):
    for n in range(5):
        add_article(str(n))
    clustering.run_clustering()
    first = {c["cluster_id"] for c in mongo.clusters().find()}
    clustering.run_clustering()
    second = {c["cluster_id"] for c in mongo.clusters().find()}
    assert len(second) == 2
    assert not first & second
    used = {a["cluster_id"] for a in mongo.articles().find({"cluster_id": {"$ne": None}})}
    assert used == second
