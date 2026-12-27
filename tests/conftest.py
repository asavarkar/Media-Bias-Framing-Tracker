import mongomock
import pytest

from backend import database


@pytest.fixture(autouse=True)
def mongo(monkeypatch):
    """Every test gets its own empty in-memory database."""
    monkeypatch.setattr(database, "_client", mongomock.MongoClient())
    return database


@pytest.fixture
def add_article(mongo):
    def add(url, source="cnn", sentiment=0.0, **fields):
        mongo.articles().insert_one({
            "url": url,
            "title": f"Headline {url}",
            "source": source,
            "sentiment_score": sentiment,
            "fetched_at": database.utcnow(),
            "cluster_id": None,
            **fields,
        })
    return add
