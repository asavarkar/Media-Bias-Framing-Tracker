"""Compares clustering methods on the public UCI News Aggregator dataset.

    python -m evaluation.benchmark

The dataset has 422,937 headlines from 2014, grouped by story. This keeps major
national outlets and splits them into 28-hour windows, the same amount of news
that one pipeline run clusters. The distance threshold is chosen on the earlier
half of the windows and scored on the later half.

Source: https://archive.ics.uci.edu/dataset/359/news+aggregator
"""
import io
import urllib.request
import zipfile
from collections import defaultdict
from pathlib import Path

import numpy as np

from backend.clustering import cluster_embeddings, get_embed_model
from backend.config import ARTICLE_WINDOW_HOURS, CLUSTER_DISTANCE_THRESHOLD
from evaluation.baseline import kmeans_clusters
from evaluation.metrics import PairScore, from_counts

URL = "https://archive.ics.uci.edu/static/public/359/news+aggregator.zip"
CORPUS = Path(__file__).parent / "data" / "newsCorpora.csv"
OUTLETS = {
    "www.foxnews.com", "www.npr.org", "www.politico.com", "www.theguardian.com",
    "abcnews.go.com", "www.bbc.co.uk", "www.bbc.com", "www.reuters.com",
    "www.cbsnews.com", "www.usatoday.com", "www.washingtonpost.com",
    "www.latimes.com", "www.bloomberg.com",
}
MIN_WINDOW_SIZE = 60
THRESHOLDS = [0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.65, 0.7, 0.75]

# One window: the embeddings of its headlines, and the story each belongs to
Window = tuple[np.ndarray, np.ndarray]


def load_headlines() -> list[list[tuple[str, str]]]:
    """(title, story) pairs for each window, oldest window first."""
    if not CORPUS.exists():
        print("Downloading the dataset (29 MB)...")
        CORPUS.parent.mkdir(exist_ok=True)
        with urllib.request.urlopen(URL) as response:
            archive = zipfile.ZipFile(io.BytesIO(response.read()))
        archive.extract(CORPUS.name, CORPUS.parent)

    rows = []
    with CORPUS.open(encoding="utf-8") as f:
        for line in f:
            _, title, _, _, _, story, host, timestamp = line.rstrip("\n").split("\t")
            if host in OUTLETS:
                rows.append((int(timestamp), title, story))

    start = min(rows)[0]
    windows: dict[int, dict[str, str]] = defaultdict(dict)
    for timestamp, title, story in rows:
        hours = (timestamp - start) / 3_600_000
        windows[int(hours // ARTICLE_WINDOW_HOURS)][title] = story
    return [list(w.items()) for _, w in sorted(windows.items()) if len(w) >= MIN_WINDOW_SIZE]


def embed(windows: list[list[tuple[str, str]]]) -> list[Window]:
    titles = [title for window in windows for title, _ in window]
    vectors = get_embed_model().encode(titles, batch_size=64, show_progress_bar=True)
    result, start = [], 0
    for window in windows:
        stories = np.unique([story for _, story in window], return_inverse=True)[1]
        result.append((vectors[start:start + len(window)], stories))
        start += len(window)
    return result


def score(method, windows: list[Window]) -> PairScore:
    """Precision and recall over every pair of headlines within each window."""
    correct = predicted = actual = 0
    for vectors, stories in windows:
        clusters = np.array(method(vectors))
        pairs = np.triu_indices(len(stories), 1)
        together = (clusters[:, None] == clusters)[pairs]
        same_story = (stories[:, None] == stories)[pairs]
        correct += int((together & same_story).sum())
        predicted += int(together.sum())
        actual += int(same_story.sum())
    return from_counts(correct, predicted, actual)


def main():
    windows = embed(load_headlines())
    middle = len(windows) // 2
    tuning, test = windows[:middle], windows[middle:]
    print(f"\nTuning: {len(tuning)} windows, {sum(len(s) for _, s in tuning)} headlines")
    print(f"Test:   {len(test)} windows, {sum(len(s) for _, s in test)} headlines\n")

    scores = {
        t: score(lambda v, t=t: cluster_embeddings(v, distance_threshold=t), tuning)
        for t in THRESHOLDS
    }
    for threshold, result in scores.items():
        print(f"tuning, threshold {threshold:.2f}:  {result}")
    best = max(scores, key=lambda t: scores[t].f1)
    print(f"\nBest threshold: {best} (config.py uses {CLUSTER_DISTANCE_THRESHOLD})\n")

    print("test, K-means:       ", score(kmeans_clusters, test))
    print("test, agglomerative: ",
          score(lambda v: cluster_embeddings(v, distance_threshold=best), test))


if __name__ == "__main__":
    main()
