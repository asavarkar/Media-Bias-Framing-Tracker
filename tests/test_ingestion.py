import time

from backend import ingestion
from backend.ingestion import clean_text, fetch_from_rss, published_iso, store_articles


def test_clean_text_removes_html():
    assert clean_text("<p>Rock &amp; roll</p> <a href='x'>Continue</a>") == "Rock & roll Continue"


def test_published_iso():
    assert published_iso({"published_parsed": time.gmtime(0)}) == "1970-01-01T00:00:00Z"
    assert published_iso({}) == ""


def test_seeing_an_article_again_keeps_its_scores(mongo):
    article = {"url": "https://example.com/1", "title": "Old title", "source": "npr"}
    store_articles([article])
    mongo.articles().update_one({"url": article["url"]}, {"$set": {"sentiment_score": 0.4}})
    store_articles([{**article, "title": "New title"}])
    stored = list(mongo.articles().find())
    assert len(stored) == 1
    assert (stored[0]["title"], stored[0]["sentiment_score"]) == ("New title", 0.4)


def test_feed_skips_old_items_and_keeps_undated_ones(monkeypatch):
    def item(name, date=None):
        published = f"<pubDate>{date}</pubDate>" if date else ""
        return f"<item><title>{name}</title><link>https://example.com/{name}</link>{published}</item>"

    today = time.strftime("%a, %d %b %Y %H:%M:%S GMT", time.gmtime())
    items = item("new", today) + item("old", "Mon, 01 Jan 2024 00:00:00 GMT") + item("undated")
    feed = ingestion.feedparser.parse(f'<rss version="2.0"><channel>{items}</channel></rss>')
    monkeypatch.setattr(ingestion, "OUTLET_RSS", {"npr": ["unused"]})
    monkeypatch.setattr(ingestion, "_fetch_rss_with_ssl", lambda url: feed)

    assert {a["title"] for a in fetch_from_rss().values()} == {"new", "undated"}
