"""Read-only dashboard queries, shared by the API and the static snapshot."""
import re
from datetime import datetime, timedelta

from backend import database as db
from backend.config import ARTICLE_WINDOW_HOURS, HIGH_DIVERGENCE_THRESHOLD


def _window_start() -> datetime:
    return db.utcnow() - timedelta(hours=ARTICLE_WINDOW_HOURS)


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _label_filter(topic: str) -> dict:
    # Escaped, so a topic from the URL can't be used as a regular expression.
    return {"$regex": re.escape(topic), "$options": "i"}


def get_summary() -> dict:
    recent = {"fetched_at": {"$gte": _window_start()}}

    # Average emotional intensity: map sentiment magnitude 0..1 to 0..10
    result = list(db.articles().aggregate([
        {"$match": {**recent, "sentiment_score": {"$ne": None}}},
        {"$group": {"_id": None, "avg_sentiment": {"$avg": {"$abs": "$sentiment_score"}}}},
    ]))
    avg_intensity = round((result[0]["avg_sentiment"] or 0) * 10, 1) if result else 0.0

    last_run = db.last_pipeline_run()
    return {
        "total_articles": db.articles().count_documents(recent),
        "avg_emotional_intensity": avg_intensity,
        "high_divergence_count": db.clusters().count_documents({
            "divergence_score": {"$gte": HIGH_DIVERGENCE_THRESHOLD},
        }),
        "topic_count": db.clusters().count_documents({}),
        "updated_at": last_run.isoformat() + "Z" if last_run else None,
    }


def get_topics(limit: int = 20) -> list[dict]:
    clusters = db.clusters().find({}).sort(
        [("article_count", -1), ("divergence_score", -1)]
    ).limit(limit)
    return [
        {
            "cluster_id": c["cluster_id"],
            "label": c.get("label", "Unknown"),
            "headline": c.get("headline", ""),
            "article_count": c.get("article_count") or 0,
            "divergence_score": c.get("divergence_score"),
        }
        for c in clusters
    ]


def get_framing(topic: str | None = None, cluster_id: str | None = None) -> list[dict]:
    """Average sentiment and wording features per outlet, for one story or all."""
    query: dict = {
        "sentiment_score": {"$ne": None},
        "source": {"$exists": True},
    }
    if cluster_id:
        query["cluster_id"] = cluster_id
    elif topic:
        matching = db.clusters().find({"label": _label_filter(topic)}, {"cluster_id": 1})
        query["cluster_id"] = {"$in": [c["cluster_id"] for c in matching]}
    else:
        query["fetched_at"] = {"$gte": _window_start()}

    by_outlet: dict[str, dict[str, list[float]]] = {}
    projection = {"source": 1, "sentiment_score": 1, "framing_features": 1}
    for article in db.articles().find(query, projection):
        data = by_outlet.setdefault(
            article["source"], {"sentiments": [], "hedge_ratios": [], "reading_ease": []}
        )
        features = article.get("framing_features") or {}
        data["sentiments"].append(article["sentiment_score"])
        data["hedge_ratios"].append(features.get("hedge_ratio", 0))
        data["reading_ease"].append(features.get("reading_ease", 0))

    result = [
        {
            "outlet": outlet,
            "avg_sentiment": round(_mean(data["sentiments"]), 3),
            "avg_hedge_ratio": round(_mean(data["hedge_ratios"]), 4),
            "avg_reading_ease": round(_mean(data["reading_ease"]), 2),
            "article_count": len(data["sentiments"]),
        }
        for outlet, data in by_outlet.items()
    ]
    return sorted(result, key=lambda row: row["avg_sentiment"])


def get_stories(min_divergence: float = 5.0, topic: str = "all", limit: int = 50) -> list[dict]:
    query: dict = {"divergence_score": {"$gte": min_divergence}}
    if topic != "all":
        query["label"] = _label_filter(topic)

    clusters = db.clusters().find(query).sort("divergence_score", -1).limit(limit)
    return [
        {
            "cluster_id": c["cluster_id"],
            "label": c.get("label", "Unknown"),
            "headline": c.get("headline") or c.get("label", ""),
            "divergence_score": c["divergence_score"],
            "outlet_scores": c.get("outlet_scores", {}),
            "outlet_tags": sorted(c.get("outlet_scores", {})),
            "article_count": c.get("article_count", 0),
        }
        for c in clusters
    ]


def get_outlets() -> list[dict]:
    results = db.articles().aggregate([
        {"$match": {"fetched_at": {"$gte": _window_start()}, "sentiment_score": {"$ne": None}}},
        {"$group": {
            "_id": "$source",
            "article_count": {"$sum": 1},
            "avg_sentiment": {"$avg": "$sentiment_score"},
        }},
        {"$sort": {"article_count": -1}},
    ])

    outlets = []
    for r in results:
        avg = r.get("avg_sentiment") or 0
        if avg > 0.15:
            lean = "positive"
        elif avg < -0.15:
            lean = "negative"
        else:
            lean = "neutral"
        outlets.append({
            "outlet": r["_id"],
            "article_count": r["article_count"],
            "avg_sentiment": round(avg, 3),
            "lean_label": lean,
        })
    return outlets


def get_outlet_articles(outlet_name: str, limit: int = 30) -> list[dict]:
    """Recent articles from one outlet, for the sidebar link panel."""
    results = db.articles().find(
        {
            "source": outlet_name,
            "fetched_at": {"$gte": _window_start()},
            "url": {"$exists": True, "$ne": ""},
            "title": {"$exists": True, "$ne": ""},
        },
        {"title": 1, "url": 1, "published_at": 1, "sentiment_score": 1},
    ).sort("published_at", -1).limit(limit)
    return [
        {
            "title": a["title"],
            "url": a["url"],
            "published_at": a.get("published_at", ""),
            "sentiment_score": a.get("sentiment_score"),
        }
        for a in results
    ]
