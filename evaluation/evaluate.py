"""Precision and recall of both clustering methods on the hand-labeled pairs.

    python -m evaluation.evaluate
"""
import json

from backend.clustering import cluster_embeddings, embed_articles
from evaluation.baseline import kmeans_clusters
from evaluation.label_pairs import read_pairs
from evaluation.metrics import score_pairs
from evaluation.sample_pairs import ARTICLES


def main():
    embeddings = embed_articles(json.loads(ARTICLES.read_text()))
    pairs = [
        (int(row["id_a"]), int(row["id_b"]), row["same_event"] == "y")
        for row in read_pairs()
        if row["same_event"]
    ]
    if not pairs:
        raise SystemExit("No labels yet. Run python -m evaluation.label_pairs first.")

    print(f"{len(embeddings)} articles, {len(pairs)} labeled pairs, "
          f"{sum(p[2] for p in pairs)} about the same event")
    print("K-means (before):     ", score_pairs(kmeans_clusters(embeddings), pairs))
    print("Agglomerative (after):", score_pairs(cluster_embeddings(embeddings), pairs))


if __name__ == "__main__":
    main()
