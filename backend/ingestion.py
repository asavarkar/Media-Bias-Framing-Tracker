import html
import re
import ssl
import time
import urllib.request
from datetime import timedelta

import certifi
import feedparser

from backend import database as db
from backend.config import (
    MAX_ARTICLE_AGE_HOURS,
    NEWSAPI_KEY,
    OUTLET_RSS,
    OUTLETS,
)

# SSL context that trusts certifi's CA bundle (fixes macOS Python SSL errors)
_SSL_CTX = ssl.create_default_context(cafile=certifi.where())


def clean_text(text: str) -> str:
    """Strip the HTML that some feeds put in their summaries."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text)).split())


def published_iso(entry) -> str:
    """Publication time as ISO 8601, so that it sorts correctly as text."""
    parsed = entry.get("published_parsed")
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", parsed) if parsed else ""


def is_recent(published_at: str) -> bool:
    cutoff = db.utcnow() - timedelta(hours=MAX_ARTICLE_AGE_HOURS)
    return not published_at or published_at >= cutoff.strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_from_newsapi() -> list[dict]:
    if not NEWSAPI_KEY:
        print("No NEWSAPI_KEY set — skipping NewsAPI fetch")
        return []

    from newsapi import NewsApiClient

    client = NewsApiClient(api_key=NEWSAPI_KEY)
    from_date = (db.utcnow() - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%S")
    articles = []

    for name, source_id in OUTLETS.items():
        try:
            resp = client.get_everything(
                sources=source_id,
                from_param=from_date,
                language="en",
                sort_by="publishedAt",
                page_size=20,
            )
            for a in resp.get("articles", []):
                articles.append({
                    "source": name,
                    "title": a.get("title") or "",
                    "description": a.get("description") or "",
                    "content": a.get("content") or "",
                    "url": a.get("url") or "",
                    "published_at": a.get("publishedAt") or "",
                    "fetched_at": db.utcnow(),
                })
        except Exception as e:
            print(f"NewsAPI error for {name}: {e}")
        time.sleep(0.5)

    return articles


def _fetch_rss_with_ssl(url: str):
    """Fetch RSS feed bytes using certifi SSL context, then parse."""
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (compatible; MediaLens/1.0; +https://github.com/medialens)"},
        )
        with urllib.request.urlopen(req, context=_SSL_CTX, timeout=10) as resp:
            data = resp.read()
        return feedparser.parse(data)
    except Exception:
        # Fallback: let feedparser handle it directly (works for http://)
        return feedparser.parse(url)


def fetch_from_rss() -> dict[str, dict]:
    """Returns dict keyed by URL with article data."""
    rss_articles = {}
    for name, feed_urls in OUTLET_RSS.items():
        found = {}
        for feed_url in feed_urls:
            try:
                for entry in _fetch_rss_with_ssl(feed_url).entries:
                    url = entry.get("link", "")
                    published_at = published_iso(entry)
                    if not url or not is_recent(published_at):
                        continue
                    summary = clean_text(entry.get("summary", "") or entry.get("description", "") or "")
                    found[url] = {
                        "source": name,
                        "title": clean_text(entry.get("title", "")),
                        "description": summary[:1000],
                        "content": summary[:2000],
                        "url": url,
                        "published_at": published_at,
                        "fetched_at": db.utcnow(),
                    }
            except Exception as e:
                print(f"RSS error for {feed_url}: {e}")
            time.sleep(0.2)
        # One bad feed shouldn't stop the run, but it should be easy to notice.
        print(f"  {name}: {len(found)} articles" + ("" if found else " (check its feeds)"))
        rss_articles.update(found)
    return rss_articles


def store_articles(articles: list[dict]) -> int:
    stored = 0
    for article in articles:
        if not article.get("url"):
            continue
        try:
            db.articles().update_one(
                {"url": article["url"]},
                {"$setOnInsert": {
                    "cluster_id": None,
                    "sentiment_score": None,
                    "framing_features": None,
                }, "$set": article},
                upsert=True,
            )
            stored += 1
        except Exception as e:
            print(f"Store error: {e}")
    return stored


def run_ingestion() -> int:
    print("Starting ingestion...")
    rss_by_url = fetch_from_rss()
    api_articles = fetch_from_newsapi()

    # Merge: API articles take priority; fill missing body from RSS
    merged: dict[str, dict] = dict(rss_by_url)
    for a in api_articles:
        url = a["url"]
        if url in merged:
            if not a["content"] and merged[url].get("content"):
                a["content"] = merged[url]["content"]
            if not a["description"] and merged[url].get("description"):
                a["description"] = merged[url]["description"]
        merged[url] = a

    count = store_articles(list(merged.values()))
    print(f"Ingestion complete: {count} articles stored/updated")
    return count

