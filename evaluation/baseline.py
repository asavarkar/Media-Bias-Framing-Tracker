import numpy as np
from sklearn.cluster import KMeans
from sklearn.preprocessing import normalize


def kmeans_clusters(embeddings: np.ndarray) -> list[int]:
    """The original MediaLens method: K-means with one cluster per 15 articles."""
    n_clusters = max(5, len(embeddings) // 15)
    model = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
    return model.fit_predict(normalize(embeddings)).tolist()
