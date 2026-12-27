import pytest
from fastapi.testclient import TestClient

from backend import main
from backend.snapshot import build_snapshot

client = TestClient(main.app)  # not used as a context manager, so no scheduler starts


@pytest.fixture
def story(mongo, add_article):
    add_article("1", "cnn", -0.8, cluster_id="c1")
    add_article("2", "npr", 0.6, cluster_id="c1")
    add_article("3", "fox-news", 0.5, cluster_id="c1")
    add_article("4", "cnn", 0.1)
    mongo.clusters().insert_one({
        "cluster_id": "c1",
        "label": "Senate (vote)",
        "headline": "Senate passes bill",
        "article_count": 3,
        "divergence_score": 6.4,
        "outlet_scores": {"cnn": -0.8, "npr": 0.6, "fox-news": 0.5},
    })
    mongo.log_pipeline_run(4, 1)


def test_summary(story):
    data = client.get("/api/summary").json()
    assert (data["total_articles"], data["topic_count"], data["high_divergence_count"]) == (4, 1, 1)
    assert data["avg_emotional_intensity"] == 5.0
    assert data["updated_at"].endswith("Z")


def test_summary_with_an_empty_database():
    data = client.get("/api/summary").json()
    assert data["total_articles"] == 0
    assert data["updated_at"] is None


def test_framing_for_one_story_is_sorted_by_sentiment(story):
    rows = client.get("/api/framing", params={"cluster_id": "c1"}).json()
    assert [r["outlet"] for r in rows] == ["cnn", "fox-news", "npr"]


def test_topic_is_matched_as_plain_text(story):
    assert len(client.get("/api/framing", params={"topic": "(vote)"}).json()) == 3
    assert client.get("/api/framing", params={"topic": ".*"}).json() == []


def test_stories_respect_the_minimum_divergence(story):
    assert client.get("/api/stories").json()[0]["headline"] == "Senate passes bill"
    assert client.get("/api/stories", params={"min_divergence": 7}).json() == []


def test_outlet_articles(story):
    assert len(client.get("/api/outlets/cnn/articles").json()) == 2


def test_pipeline_endpoint_is_off_without_a_configured_key(monkeypatch):
    monkeypatch.setattr(main, "PIPELINE_API_KEY", "")
    assert client.post("/api/pipeline/run", headers={"X-API-Key": ""}).status_code == 403


def test_pipeline_endpoint_checks_the_key(monkeypatch):
    runs = []
    monkeypatch.setattr(main, "PIPELINE_API_KEY", "secret")
    monkeypatch.setattr(main, "run_pipeline", lambda: runs.append(1))
    assert client.post("/api/pipeline/run").status_code == 401
    assert client.post("/api/pipeline/run", headers={"X-API-Key": "wrong"}).status_code == 401
    assert not runs
    assert client.post("/api/pipeline/run", headers={"X-API-Key": "secret"}).status_code == 200
    assert runs == [1]


def test_snapshot_matches_the_api(story):
    snapshot = build_snapshot()
    assert snapshot["topics"] == client.get("/api/topics").json()
    assert snapshot["framing"]["c1"] == client.get("/api/framing", params={"cluster_id": "c1"}).json()
    assert set(snapshot["outlet_articles"]) == {"cnn", "npr", "fox-news"}
