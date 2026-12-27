"""Collects today's headlines and picks 200 pairs to label by hand.

    python -m evaluation.sample_pairs

Two random headlines are almost never about the same event, so the pairs are
spread evenly over five similarity ranges instead of drawn at random. That gives
a useful mix of easy and hard cases. The similarity isn't written to the file,
so it can't influence the labels.
"""
import csv
import json
import random
import sys
from pathlib import Path

from backend.clustering import embed_articles
from backend.ingestion import fetch_from_rss

DATA = Path(__file__).parent / "data"
ARTICLES = DATA / "articles.json"
PAIRS = DATA / "pairs.csv"
SIMILARITY_RANGES = [(0.8, 1.01), (0.65, 0.8), (0.5, 0.65), (0.35, 0.5), (0.2, 0.35)]


def sample_pairs(articles: list[dict], embeddings, count: int, seed: int = 0) -> list[tuple[int, int]]:
    """Pick pairs of articles from different outlets, spread over the ranges."""
    similarity = embeddings @ embeddings.T
    rng = random.Random(seed)
    buckets: list[list[tuple[int, int]]] = [[] for _ in SIMILARITY_RANGES]
    for a in range(len(articles)):
        for b in range(a + 1, len(articles)):
            if articles[a]["source"] == articles[b]["source"]:
                continue
            for bucket, (low, high) in zip(buckets, SIMILARITY_RANGES):
                if low <= similarity[a, b] < high:
                    bucket.append((a, b))
    for bucket in buckets:
        rng.shuffle(bucket)

    chosen: list[tuple[int, int]] = []
    while len(chosen) < count and any(buckets):
        for bucket in buckets:
            if bucket and len(chosen) < count:
                chosen.append(bucket.pop())
    rng.shuffle(chosen)
    return chosen


def main(count: int = 200):
    if PAIRS.exists():
        sys.exit(f"{PAIRS} already exists. Delete it first to start over.")

    articles = [
        {key: a[key] for key in ("source", "title", "url")}
        for a in fetch_from_rss().values()
        if a["title"]
    ]
    embeddings = embed_articles(articles)
    pairs = sample_pairs(articles, embeddings, count)

    DATA.mkdir(exist_ok=True)
    ARTICLES.write_text(json.dumps(articles, indent=1, ensure_ascii=False))
    with PAIRS.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id_a", "id_b", "headline_a", "headline_b", "same_event"])
        for a, b in pairs:
            writer.writerow([a, b, articles[a]["title"], articles[b]["title"], ""])
    print(f"Saved {len(articles)} articles and {len(pairs)} pairs. "
          "Next: python -m evaluation.label_pairs")


if __name__ == "__main__":
    main()
