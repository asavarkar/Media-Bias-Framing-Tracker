from datetime import datetime, timezone

import certifi
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.collection import Collection

from backend.config import DB_NAME, MONGO_URI

_client = None


def utcnow() -> datetime:
    """Current UTC time without a timezone, which is how MongoDB returns dates."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def get_client() -> MongoClient:
    global _client
    if _client is None:
        # Passing tlsCAFile turns TLS on, which a plain local MongoDB rejects,
        # so only do it for Atlas (mongodb+srv) connections.
        options = {}
        if MONGO_URI.startswith("mongodb+srv://"):
            options["tlsCAFile"] = certifi.where()
        _client = MongoClient(MONGO_URI, **options)
    return _client


def get_db():
    return get_client()[DB_NAME]


def articles() -> Collection:
    return get_db()["articles"]


def clusters() -> Collection:
    return get_db()["clusters"]


def pipeline_runs() -> Collection:
    return get_db()["pipeline_runs"]


def init_indexes():
    articles().create_index([("url", ASCENDING)], unique=True)
    articles().create_index([("cluster_id", ASCENDING)])
    articles().create_index([("fetched_at", ASCENDING)])
    # Drop the old unique index if it exists (created in a previous version),
    # then recreate as non-unique. MongoDB won't let you change a unique index
    # in-place — you must drop and recreate.
    try:
        clusters().drop_index("cluster_id_1")
    except Exception:
        pass  # Index didn't exist — that's fine
    clusters().create_index([("cluster_id", ASCENDING)])


def log_pipeline_run(article_count: int, cluster_count: int):
    pipeline_runs().insert_one({
        "timestamp": utcnow(),
        "article_count": article_count,
        "cluster_count": cluster_count,
    })


def last_pipeline_run() -> datetime | None:
    run = pipeline_runs().find_one(sort=[("timestamp", DESCENDING)])
    return run["timestamp"] if run else None
