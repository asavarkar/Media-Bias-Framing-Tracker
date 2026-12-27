import uuid
from collections import Counter
from datetime import timedelta

import numpy as np
from pymongo import UpdateOne
from sklearn.cluster import AgglomerativeClustering

from backend import database as db
from backend.config import (
    ARTICLE_WINDOW_HOURS,
    CLUSTER_DISTANCE_THRESHOLD,
    CLUSTER_LINKAGE,
    MIN_CLUSTER_SIZE,
)

ENTITY_TYPES = {"PERSON", "ORG", "GPE", "EVENT", "NORP", "LOC"}

_embed_model = None
_nlp = None


def get_embed_model():
    global _embed_model
    if _embed_model is None:
        from sentence_transformers import SentenceTransformer
        _embed_model = SentenceTransformer("all-MiniLM-L6-v2")
    return _embed_model


def get_nlp():
    global _nlp
    if _nlp is None:
        import spacy
        _nlp = spacy.load("en_core_web_sm")
    return _nlp


def embed_articles(articles: list[dict]) -> np.ndarray:
    # Headlines only: the distance threshold was tuned on headlines, and summaries
    # vary a lot in length and style between outlets.
    titles = [a["title"] for a in articles]
    return get_embed_model().encode(titles, batch_size=32, show_progress_bar=False)


def cluster_embeddings(
    embeddings: np.ndarray,
    distance_threshold: float = CLUSTER_DISTANCE_THRESHOLD,
    linkage: str = CLUSTER_LINKAGE,
) -> list[int]:
    """Group articles whose embeddings are close enough to be the same event.

    Unlike K-means, this needs no cluster count up front: the threshold decides
    how many events there are, and an article nobody else covered stays alone.
    """
    if len(embeddings) < 2:
        return [0] * len(embeddings)
    model = AgglomerativeClustering(
        n_clusters=None,
        metric="cosine",
        linkage=linkage,
        distance_threshold=distance_threshold,
    )
    return model.fit_predict(embeddings).tolist()


def most_central(embeddings: np.ndarray) -> int:
    """Index of the article closest to the middle of its cluster."""
    normed = embeddings / np.linalg.norm(embeddings, axis=1, keepdims=True)
    return int(np.argmax(normed @ normed.mean(axis=0)))


def generate_cluster_label(articles: list[dict]) -> str:
    """Name a cluster after the entities (or noun phrase) its headlines share."""
    entities: Counter = Counter()
    noun_chunks: Counter = Counter()
    for article in articles:
        doc = get_nlp()(article.get("title", "")[:200])
        # Sets, so a headline that repeats a name still counts once.
        # Sorted, so that ties are always broken the same way.
        entities.update(sorted({e.text for e in doc.ents if e.label_ in ENTITY_TYPES}))
        noun_chunks.update(sorted({c.text.strip() for c in doc.noun_chunks if len(c.text.strip()) > 3}))

    if entities:
        top = entities.most_common(2)
        # A second name tells apart stories that share the first one.
        if len(top) == 2 and top[1][1] >= len(articles) / 2:
            return f"{top[0][0]} / {top[1][0]}"
        return top[0][0]
    if noun_chunks:
        return noun_chunks.most_common(1)[0][0]
    return "Miscellaneous"


def run_clustering() -> int:
    print("Starting clustering...")
    since = db.utcnow() - timedelta(hours=ARTICLE_WINDOW_HOURS)
    articles = list(db.articles().find({
        "fetched_at": {"$gte": since},
        "title": {"$exists": True, "$ne": ""},
    }))

    if len(articles) < 5:
        print(f"Not enough articles to cluster: {len(articles)}")
        return 0

    embeddings = embed_articles(articles)
    groups: dict[int, list[int]] = {}
    for index, group_id in enumerate(cluster_embeddings(embeddings)):
        groups.setdefault(group_id, []).append(index)

    now = db.utcnow()
    clusters = []
    article_updates = []
    for members in groups.values():
        cluster_id = None
        if len(members) >= MIN_CLUSTER_SIZE:
            cluster_id = str(uuid.uuid4())
            group = [articles[i] for i in members]
            clusters.append({
                "cluster_id": cluster_id,
                "label": generate_cluster_label(group),
                "headline": group[most_central(embeddings[members])]["title"],
                "article_ids": [str(a["_id"]) for a in group],
                "article_count": len(group),
                "divergence_score": None,
                "outlet_scores": {},
                "created_at": now,
            })
        article_updates += [
            UpdateOne({"_id": articles[i]["_id"]}, {"$set": {"cluster_id": cluster_id}})
            for i in members
        ]

    if clusters:
        db.clusters().insert_many(clusters)
    db.articles().bulk_write(article_updates, ordered=False)
    # Every run regroups the whole window, so clusters from earlier runs are stale.
    db.clusters().delete_many({"cluster_id": {"$nin": [c["cluster_id"] for c in clusters]}})

    print(f"Clustering complete: {len(clusters)} stories from {len(articles)} articles")
    return len(clusters)
